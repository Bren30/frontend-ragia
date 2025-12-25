import json
import os
import logging
import requests
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

import boto3
import urllib3
from boto3.dynamodb.conditions import Key
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth

from chat_prompts import build_prompt_body

WS_TABLE = os.environ.get("WORKSPACES_TABLE_NAME", "")
DOC_TABLE = os.environ.get("DOCUMENTS_TABLE_NAME", "")
SESSIONS_TABLE = os.environ.get("SESSIONS_TABLE_NAME", "")
OS_ENDPOINT = os.environ.get("OPENSEARCH_ENDPOINT", "")
OS_REGION = os.environ.get("OPENSEARCH_REGION", "")
OS_INDEX_NAME = os.environ.get("OPENSEARCH_INDEX_NAME", "documents")
EMBEDDING_MODEL_ID = os.environ.get("EMBEDDING_MODEL_ID", "")
GENERATION_MODEL_ID = os.environ.get("GENERATION_MODEL_ID", "")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "")
CROSS_ENCODER_ENDPOINT = os.environ.get("CROSS_ENCODER_ENDPOINT", "")
CROSS_ENCODER_INVOCATION_MODE = os.environ.get("CROSS_ENCODER_INVOCATION_MODE", "serverless")  # serverless|realtime
CHAT_HISTORY_LIMIT = int(os.environ.get("CHAT_HISTORY_LIMIT", "20"))
APP_SYNC_API_URL = os.environ.get("APP_SYNC_API_URL", "")
AWS_REGION = os.environ.get("AWS_REGION", "")
OS_HOST = (
    OS_ENDPOINT.replace("https://", "")
    .replace("http://", "")
    .rstrip("/")
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

dynamodb = boto3.resource("dynamodb")
ws_table = dynamodb.Table(WS_TABLE) if WS_TABLE else None
sessions_table = dynamodb.Table(SESSIONS_TABLE) if SESSIONS_TABLE else None
s3 = boto3.client("s3")
bedrock = boto3.client("bedrock-runtime", region_name=BEDROCK_REGION) if BEDROCK_REGION else boto3.client("bedrock-runtime")
sagemaker_runtime = boto3.client("sagemaker-runtime")
http = urllib3.PoolManager()
_os_client: Optional[OpenSearch] = None


def parse_bedrock_json(response: Dict[str, Any]) -> Dict[str, Any]:
    """
    Bedrock returns a StreamingBody (even without streaming). Normalize to a dict so we
    can support both standard and streaming responses when enabled later.
    """
    body = response.get("body")
    raw: bytes | None = None
    if body is None:
        return {}
    # StreamingBody has .read(); InvokeModelWithResponseStream exposes .iter_chunks()
    if hasattr(body, "iter_chunks"):
        chunks: list[bytes] = []
        for chunk in body.iter_chunks():
            payload = chunk.get("chunk") if isinstance(chunk, dict) else None
            data = payload.get("bytes") if payload else None  # type: ignore[arg-type]
            if data:
                chunks.append(data)
        raw = b"".join(chunks) if chunks else None
    elif hasattr(body, "read"):
        raw = body.read()
    elif isinstance(body, (bytes, bytearray)):
        raw = bytes(body)
    elif isinstance(body, str):
        raw = body.encode("utf-8")
    if not raw:
        return {}
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return {}


def embed(text: str) -> List[float]:
    if not text:
        return []

    resp = bedrock.invoke_model(
        modelId=EMBEDDING_MODEL_ID,
        body=json.dumps({"inputText": text}),
    )

    body = resp.get("body")
    if not body:
        return []

    raw = body.read().decode("utf-8")
    parsed = json.loads(raw)

    embedding = parsed.get("embedding")
    if isinstance(embedding, list):
        return embedding

    return []


def get_opensearch_client() -> OpenSearch:
    global _os_client
    if _os_client is not None:
        return _os_client
    if not OS_HOST or not OS_REGION:
        raise RuntimeError("OpenSearch not configured")

    session = boto3.session.Session()
    credentials = session.get_credentials()
    if credentials is None:
        raise RuntimeError("AWS credentials not available")

    frozen = credentials.get_frozen_credentials()
    auth = AWS4Auth(
        frozen.access_key,
        frozen.secret_key,
        OS_REGION,
        "aoss",
        session_token=frozen.token,
    )
    _os_client = OpenSearch(
        hosts=[{"host": OS_HOST, "port": 443}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
    )
    return _os_client


def knn_search(
    client: OpenSearch,
    index_name: str,
    vector: List[float],
    top_k: int,
    workspace_id: str,
) -> List[Dict[str, Any]]:
    if not (vector and workspace_id):
        return []
    body = {
        "size": top_k,
        "query": {
            "bool": {
                "filter": [
                    {"term": {"workspace_id": workspace_id}}
                ],
                "must": [
                    {
                        "knn": {
                            "embedding": {
                                "vector": vector,
                                "k": top_k
                            }
                        }
                    }
                ]
            }
        }
    }
    resp = client.search(index=index_name, body=body)
    return resp.get("hits", {}).get("hits", [])


def llm_answer(question: str, context: str, history: List[Dict[str, str]]) -> str:
    payload = build_prompt_body(question, context, history)

    resp = bedrock.invoke_model( modelId=GENERATION_MODEL_ID, body=json.dumps(payload),)

    body = resp.get("body")
    if not body:
        return ""

    raw = body.read().decode("utf-8")
    parsed = json.loads(raw)

    # Nova-style response
    output = parsed.get("output", {})
    message = output.get("message", {})
    content = message.get("content", [])
    if isinstance(content, list):
        return "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict)
        )

    return ""


def get_recent_messages(session_id: str, limit: int = CHAT_HISTORY_LIMIT) -> List[Dict[str, str]]:
    if not (session_id and sessions_table):
        return []
    resp = sessions_table.query(
        KeyConditionExpression=Key("session_id").eq(session_id) & Key("item_id").begins_with("message#"),
        ScanIndexForward=False,
        Limit=max(limit, 1),
    )
    items = resp.get("Items", [])
    items.sort(key=lambda m: m.get("created_at", ""))
    messages: List[Dict[str, str]] = []
    for item in items:
        role = item.get("role")
        content = item.get("content")
        if not (role and content):
            continue
        if role == "assistant" and item.get("done") is False:
            continue
        messages.append({"role": role, "content": content})
    return messages

def extract_stream_text(chunk_bytes: bytes) -> str:
    try:
        payload = json.loads(chunk_bytes.decode("utf-8"))
    except Exception:
        return ""

    # Nova streaming format
    cbd = payload.get("contentBlockDelta")
    if isinstance(cbd, dict):
        delta = cbd.get("delta", {})
        if isinstance(delta, dict):
            return delta.get("text", "") or ""

    content = payload.get("content")
    if isinstance(content, list):
        texts = []
        for part in content:
            if isinstance(part, dict) and part.get("text"):
                texts.append(part["text"])
        return "".join(texts)

    return ""


def stream_llm_answer(question: str, context: str, history: List[Dict[str, str]],) -> Iterable[str]:
    payload = build_prompt_body(question, context, history)

    resp = bedrock.invoke_model_with_response_stream(
        modelId=GENERATION_MODEL_ID,
        body=json.dumps(payload),
    )
    logger.info("Bedrock stream invoked")
    body = resp.get("body")
    if not body:
        logger.error("No body in Bedrock response")
        return

    for event in body:
        logger.debug("Raw stream event: %s", event)

        chunk = event.get("chunk")
        if not chunk:
            logger.debug("Stream event without chunk")
            continue
        data = chunk.get("bytes")
        if not data:
            logger.debug("Chunk without bytes")
            continue
        text = extract_stream_text(data)
        logger.debug("Extracted stream text: '%s'", text)
        if not text:
            continue
        yield text
    logger.warning("Exited Bedrock stream loop without events")


def get_region_fallback(session: boto3.session.Session) -> str:
    return AWS_REGION or session.region_name or OS_REGION or BEDROCK_REGION or "us-east-1"


def invoke_appsync_publish_message(input_payload: Dict[str, Any]) -> Dict[str, Any]:
    if not APP_SYNC_API_URL:
        raise RuntimeError("APP_SYNC_API_URL not configured")

    session = boto3.session.Session()
    credentials = session.get_credentials()
    if credentials is None:
        raise RuntimeError("AWS credentials not available")

    frozen = credentials.get_frozen_credentials()
    region = session.region_name or os.environ.get("AWS_REGION", "us-east-1")

    auth = AWS4Auth(
        frozen.access_key,
        frozen.secret_key,
        region,
        "appsync",
        session_token=frozen.token,
    )

    payload = {
        "query": """
        mutation PublishMessage($input: PublishMessageInput!) {
          publishMessage(input: $input) {
            session_id
            role
            content
            created_at
            chunk_id
            done
          }
        }
        """,
        "variables": {"input": input_payload},
    }

    response = requests.post(
        APP_SYNC_API_URL,
        json=payload,
        auth=auth,
        headers={"Content-Type": "application/json"},
        timeout=5,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"appsync_publish_failed: {response.status_code} {response.text}"
        )

    body = response.json()
    if "errors" in body:
        raise RuntimeError(f"appsync_publish_error: {body['errors']}")

    return body.get("data", {}).get("publishMessage", {})


def normalize_chat_payload(args: Dict[str, Any]) -> Dict[str, Any]:
    input_arg = args.get("input") if args else None
    if isinstance(input_arg, dict):
        return input_arg
    return args or {}


def parse_chat_params(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "question": payload.get("question") or "",
        "workspace_id": payload.get("workspace_id"),
        "top_k": int(payload.get("topK") or 5),
        "use_rerank": bool(payload.get("rerank")),
        "session_id": payload.get("session_id"),
        "streaming": bool(payload.get("streaming") or payload.get("stream")),
    }


def build_contexts_from_hits(hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    contexts: List[Dict[str, Any]] = []
    for h in hits:
        source = h.get("_source", {})
        contexts.append(
            {
                "content": source.get("content", ""),
                "document_id": source.get("document_id"),
                "chunk_id": source.get("chunk_id"),
                "score": h.get("_score"),
            }
        )
    return contexts


def rerank_contexts(question: str, contexts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not (CROSS_ENCODER_ENDPOINT and contexts):
        return contexts
    passages = [c["content"] for c in contexts if c.get("content")]
    payload = {"query": question, "passages": passages}
    invoke_kwargs = {
        "EndpointName": CROSS_ENCODER_ENDPOINT,
        "ContentType": "application/json",
        "Body": json.dumps(payload),
    }
    if CROSS_ENCODER_INVOCATION_MODE == "realtime":
        invoke_kwargs["TargetVariant"] = "AllTraffic"
    resp = sagemaker_runtime.invoke_endpoint(**invoke_kwargs)
    result = json.loads(resp["Body"].read().decode("utf-8"))
    scores = result.get("scores", [])
    if scores and len(scores) == len(contexts):
        for idx, score in enumerate(scores):
            contexts[idx]["rerank_score"] = score
        contexts.sort(key=lambda c: c.get("rerank_score", c.get("score", 0)), reverse=True)
    return contexts


def build_context_text(contexts: List[Dict[str, Any]]) -> str:
    return "\n\n".join([c["content"] for c in contexts if c.get("content")])


def publish_assistant_message(session_id: str, content: str, done: bool) -> None:
    if not session_id:
        return
    input_payload = {
        "session_id": session_id,
        "content": content,
        "role": "assistant",
        "done": done,
        "created_at": datetime.utcnow().isoformat(),
    }
    logger.info({"stage": "publish_message_start", "session_id": session_id, "done": done, "content_length": len(content)})
    result = invoke_appsync_publish_message(input_payload)
    logger.info({"stage": "publish_message_done", "session_id": session_id, "done": done, "message_created_at": result.get("created_at")})


def stream_answer_and_publish(session_id: str, question: str, context: str, history: List[Dict[str, str]],) -> str:
    answer_parts: List[str] = []

    for part in stream_llm_answer(question, context, history):
        logger.info("Streaming part received: '%s'", part)
        answer_parts.append(part)
        publish_assistant_message(session_id, part, False)

    answer = "".join(answer_parts)
    if answer:
        publish_assistant_message(session_id, answer, True)

    return answer


def answer_and_publish(
    session_id: Optional[str],
    question: str,
    context: str,
    history: List[Dict[str, str]],
    streaming: bool,
) -> str:
    if streaming and session_id:
        return stream_answer_and_publish(
            session_id,
            question,
            context,
            history,
        )

    answer = llm_answer(question, context, history)

    if session_id:
        publish_assistant_message(session_id, answer, True)

    return answer


def handle_non_rag_chat(
    question: str,
    history: List[Dict[str, str]],
    session_id: Optional[str],
    streaming: bool,
) -> Dict[str, Any]:
    answer_and_publish(
        session_id=session_id,
        question=question,
        context="",          # ← NON-RAG
        history=history,
        streaming=streaming,
    )
    return {"status": "answered"}


def retrieve_rag_contexts(
    question: str,
    workspace_id: str,
    vector: List[float],
    top_k: int,
    use_rerank: bool,
) -> List[Dict[str, Any]]:
    client = get_opensearch_client()
    hits = knn_search(client, OS_INDEX_NAME, vector, top_k, workspace_id)
    contexts = build_contexts_from_hits(hits)
    if use_rerank:
        contexts = rerank_contexts(question, contexts)
    return contexts


def handle_chat(args: Dict[str, Any]) -> Dict[str, Any]:
    payload = normalize_chat_payload(args)
    params = parse_chat_params(payload)
    question = params["question"]
    workspace_id = params["workspace_id"]
    top_k = params["top_k"]
    use_rerank = params["use_rerank"]
    session_id = params["session_id"]
    streaming = params["streaming"]
    if not question:
        return {"status": "error", "message": "question required"}

    history = get_recent_messages(session_id)

    if not workspace_id:
        return handle_non_rag_chat(question, history, session_id, streaming)

    try:
        vector = embed(question)
    except Exception as e:
        return {"status": "error", "message": f"embedding_failed: {e}"}

    try:
        contexts = retrieve_rag_contexts(question, workspace_id, vector, top_k, use_rerank)
    except Exception as e:
        answer_and_publish(
            session_id=session_id,
            question=question,
            context="",
            history=[],
            streaming=streaming,
        )
        return {"status": "answered", "warning": f"retrieval_failed: {e}"}

    context_text = build_context_text(contexts)
    answer_and_publish(
        session_id=session_id,
        question=question,
        context=context_text,
        history=history,
        streaming=streaming,
    )
    return {"status": "answered"}


def lambda_handler(event: Dict[str, Any], _context: Any) -> Any:
    field = event.get("info", {}).get("fieldName")
    args = event.get("arguments") or {}
    if field == "runChat":
        return handle_chat(args)
    raise ValueError(f"Unsupported field: {field}")
