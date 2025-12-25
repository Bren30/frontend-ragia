import csv
import io
import json
import os
import logging
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DOC_TABLE = os.environ.get("DOCUMENTS_TABLE_NAME", "")
WS_TABLE = os.environ.get("WORKSPACES_TABLE_NAME", "")
INGEST_BUCKET = os.environ.get("INGEST_BUCKET_NAME", "")
EMBEDDING_MODEL_ID = os.environ.get("EMBEDDING_MODEL_ID", "")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
OS_ENDPOINT = os.environ.get("OPENSEARCH_ENDPOINT", "")
OS_REGION = os.environ.get("OPENSEARCH_REGION", BEDROCK_REGION)
OS_INDEX_NAME = os.environ.get("OPENSEARCH_INDEX_NAME", "documents")
OS_HOST = (
    OS_ENDPOINT.replace("https://", "")
    .replace("http://", "")
    .rstrip("/")
)

dynamodb = boto3.resource("dynamodb")
doc_table = dynamodb.Table(DOC_TABLE) if DOC_TABLE else None
ws_table = dynamodb.Table(WS_TABLE) if WS_TABLE else None
s3 = boto3.client("s3")
bedrock = boto3.client("bedrock-runtime", region_name=BEDROCK_REGION)
_os_client: Optional[OpenSearch] = None


def parse_bedrock_json(response: Dict[str, Any]) -> Dict[str, Any]:
    body = response.get("body")
    if body is None:
        return {}

    try:
        # Bedrock invoke_model returns StreamingBody → always read()
        if hasattr(body, "read"):
            raw = body.read()
        elif isinstance(body, (bytes, bytearray)):
            raw = bytes(body)
        elif isinstance(body, str):
            raw = body.encode("utf-8")
        else:
            return {}

        if not raw:
            return {}

        return json.loads(raw.decode("utf-8"))

    except Exception:
        return {}


def extract_text_from_pdf(data: bytes) -> str:
    try:
        import PyPDF2  # type: ignore
    except ImportError:
        return ""
    with io.BytesIO(data) as stream:
        reader = PyPDF2.PdfReader(stream)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)


def extract_text_from_csv(data: bytes) -> str:
    with io.StringIO(data.decode("utf-8", errors="ignore")) as f:
        rows = list(csv.reader(f))
        return "\n".join([",".join(r) for r in rows])


def extract_text_from_json(data: bytes) -> str:
    try:
        obj = json.loads(data.decode("utf-8", errors="ignore"))
        return json.dumps(obj, indent=2)
    except Exception:
        return ""


def extract_content(bucket: str, key: str) -> str:
    try:
        obj = s3.get_object(Bucket=bucket, Key=key)
        raw = obj["Body"].read()
    except ClientError:
        return ""

    lower = key.lower()
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(raw)
    if lower.endswith(".csv"):
        return extract_text_from_csv(raw)
    if lower.endswith(".json"):
        return extract_text_from_json(raw)
    return raw.decode("utf-8", errors="ignore")


def chunk_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    if chunk_size <= 0:
        return [text]
    chunks: List[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        chunks.append(text[start:end])
        start = max(start + chunk_size - overlap, end)
    return chunks


def embed(texts: List[str]) -> List[List[float]]:
    vectors: List[List[float]] = []

    for i, t in enumerate(texts):
        if not t:
            continue

        response = bedrock.invoke_model(
            modelId=EMBEDDING_MODEL_ID,
            body=json.dumps({"inputText": t}),
            contentType="application/json",
            accept="application/json",
        )

        payload = parse_bedrock_json(response)

        vector = (
            payload.get("embedding")
            or (payload.get("embeddings", [{}])[0].get("embedding"))
            or []
        )

        if isinstance(vector, list) and vector:
            vectors.append(vector)
        else:
            logger.error({
                "stage": "embedding_extract_failed",
                "chunk_index": i,
                "payload_keys": list(payload.keys()),
            })

    return vectors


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
        timeout=60,          # 👈 clave
        max_retries=3,
        retry_on_timeout=True,
    )
    return _os_client


def index_chunks(
    workspace_id: str,
    document_id: str,
    chunks: List[str],
    embeddings: List[List[float]],
) -> None:
    logger.info({
        "stage": "index_start",
        "workspace_id": workspace_id,
        "document_id": document_id,
        "chunks": len(chunks),
        "embeddings": len(embeddings),
        "index": OS_INDEX_NAME,
    })
    if not OS_ENDPOINT or not chunks or not embeddings:
        return
    if len(embeddings) != len(chunks):
        return

    client = get_opensearch_client()

    for idx, chunk in enumerate(chunks):
        doc_id = f"{workspace_id}:{document_id}:{idx}"
        body = {
            "workspace_id": workspace_id,
            "document_id": document_id,
            "chunk_id": f"{document_id}#{idx}",
            "content": chunk,
            "embedding": embeddings[idx],
            "metadata": {}
        }

        try:
            response = client.index(index=OS_INDEX_NAME, body=body)
            result = response.get("result")
            if result not in ("created", "updated"):
                logger.error({
                    "stage": "index_error",
                    "document_id": document_id,
                    "chunk_index": idx,
                    "result": result,
                    "response": response,
                })
                raise RuntimeError("indexing_failed")
            logger.info({
                "stage": "index_response",
                "document_id": document_id,
                "chunk_index": idx,
                "result": response.get("result"),
                "_id": response.get("_id"),
            })
        except Exception as exc:
            logger.error({
                "stage": "index_error",
                "document_id": document_id,
                "chunk_index": idx,
                "error": str(exc),
            })
            raise


def process_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    logger.info({
        "stage": "start_processing",
        "workspace_id": doc.get("workspace_id"),
        "bucket": doc.get("bucket") or INGEST_BUCKET,
        "key": doc.get("key"),
        "messageId": doc.get("messageId"),
    })
    workspace_id = doc.get("workspace_id", "default")
    key = doc.get("key")
    bucket = doc.get("bucket") or INGEST_BUCKET
    document_id = doc.get("messageId") or key
    if not (bucket and key and doc_table):
        return {"status": "skipped"}

    content = extract_content(bucket, key)
    if not content:
        return {"status": "error", "message": "failed_to_extract_content"}

    logger.info({
        "stage": "content_extracted",
        "content_length": len(content),
        "file_type": key.split(".")[-1].lower(),
    })

    chunk_size = int(doc.get("chunk_size", 512)) if doc.get("chunk_size") else 512
    chunk_overlap = int(doc.get("chunk_overlap", 50)) if doc.get("chunk_overlap") else 50
    hybrid = bool(doc.get("hybrid", False))
    vector_store_kind = doc.get("vector_store", "opensearch")
    if ws_table:
        ws_item = ws_table.get_item(
            Key={"workspace_id": workspace_id, "object_type": "workspace"}
        ).get("Item")
        if ws_item:
            chunk_size = int(ws_item.get("chunk_size", chunk_size))
            chunk_overlap = int(ws_item.get("chunk_overlap", chunk_overlap))
            hybrid = bool(ws_item.get("hybrid", hybrid))
            vector_store_kind = ws_item.get("vector_store", vector_store_kind)

    chunks = chunk_text(content, chunk_size, chunk_overlap)
    embeddings: List[List[float]] = []
    if vector_store_kind == "opensearch":
        logger.info({
            "stage": "embedding_start",
            "chunks_to_embed": len(chunks),
            "model_id": EMBEDDING_MODEL_ID,
        })
        embeddings = embed(chunks)
        logger.info({
            "stage": "embedding_completed",
            "embeddings_generated": len(embeddings),
        })

    doc_table.update_item(
        Key={"workspace_id": workspace_id, "document_id": document_id},
        UpdateExpression="SET #s = :s, #idx = :idx",
        ExpressionAttributeNames={"#s": "status", "#idx": "chunk_count"},
        ExpressionAttributeValues={":s": "processed", ":idx": len(chunks)},
    )

    if vector_store_kind == "opensearch":
        index_chunks(workspace_id, document_id, chunks, embeddings)

    logger.info({
        "stage": "processing_completed",
        "workspace_id": workspace_id,
        "document_id": document_id,
        "chunks": len(chunks),
        "vector_store": vector_store_kind,
    })

    return {
        "status": "processed",
        "document_id": document_id,
        "chunked": len(chunks),
        "hybrid": hybrid,
        "vector_store": vector_store_kind,
    }


def lambda_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    return process_document(event)
