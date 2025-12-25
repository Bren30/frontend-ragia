import os
import json
import logging
from datetime import datetime
from typing import Any, Dict, List

import boto3
from boto3.dynamodb.conditions import Attr, Key

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

WS_TABLE = os.environ.get("WORKSPACES_TABLE_NAME", "")
DOC_TABLE = os.environ.get("DOCUMENTS_TABLE_NAME", "")
INGEST_BUCKET = os.environ.get("INGEST_BUCKET_NAME", "")
STATE_MACHINE_ARN = os.environ.get("STATE_MACHINE_ARN", "")

dynamodb = boto3.resource("dynamodb")
ws_table = dynamodb.Table(WS_TABLE) if WS_TABLE else None
doc_table = dynamodb.Table(DOC_TABLE) if DOC_TABLE else None
s3 = boto3.client("s3")
sfn = boto3.client("stepfunctions")


def list_workspaces() -> List[Dict[str, Any]]:
    if not ws_table:
        raise RuntimeError("workspace table not configured")
    # Prefer items tagged as workspaces
    logger.info("Listing workspaces")
    resp = ws_table.scan(
        FilterExpression=Attr("object_type").eq("workspace"),
    )
    return resp.get("Items", [])


def list_documents(args: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not doc_table:
        raise RuntimeError("documents table not configured")
    workspace_id = args.get("workspace_id")
    if not workspace_id:
        raise ValueError("workspace_id required")
    resp = doc_table.query(
        KeyConditionExpression=Key("workspace_id").eq(workspace_id),
    )
    items = resp.get("Items", [])
    return items


def get_workspace(args: Dict[str, Any]) -> Dict[str, Any] | None:
    if not ws_table:
        raise RuntimeError("workspace table not configured")
    workspace_id = args.get("workspace_id")
    if not workspace_id:
        raise ValueError("workspace_id required")
    logger.info("Getting workspace %s", workspace_id)
    resp = ws_table.get_item(
        Key={"workspace_id": workspace_id, "object_type": "workspace"}
    )
    return resp.get("Item")


def create_workspace(args: Dict[str, Any]) -> Dict[str, Any]:
    if not ws_table:
        raise RuntimeError("workspace table not configured")
    input_arg = args.get("input", {}) if args else {}
    workspace_id = input_arg.get("workspace_id")
    if not workspace_id:
        raise ValueError("workspace_id required")
    logger.info("Creating workspace %s", workspace_id)

    vector_store = (input_arg.get("vector_store") or "opensearch").lower()

    item = {
        "workspace_id": workspace_id,
        "object_type": "workspace",
        "name": input_arg.get("name", workspace_id),
        "language": input_arg.get("language", "es"),
        "metric": input_arg.get("metric", "cosine"),
        "hybrid": input_arg.get("hybrid", False),
        "chunk_size": input_arg.get("chunk_size", 512),
        "chunk_overlap": input_arg.get("chunk_overlap", 50),
        "vector_store": vector_store,
        "created_at": datetime.utcnow().isoformat(),
    }
    ws_table.put_item(Item=item)
    return item


def delete_document(args: Dict[str, Any]) -> bool:
    if not doc_table:
        raise RuntimeError("documents table not configured")
    workspace_id = args.get("workspace_id")
    document_id = args.get("document_id")
    if not workspace_id or not document_id:
        raise ValueError("workspace_id and document_id are required")
    logger.info("Deleting document %s in workspace %s", document_id, workspace_id)
    doc_table.delete_item(Key={"workspace_id": workspace_id, "document_id": document_id})
    return True


def delete_workspace(args: Dict[str, Any]) -> bool:
    if not ws_table:
        raise RuntimeError("workspace table not configured")
    workspace_id = args.get("workspace_id")
    if not workspace_id:
        raise ValueError("workspace_id required")
    logger.info("Deleting workspace %s", workspace_id)
    ws_table.delete_item(
        Key={"workspace_id": workspace_id, "object_type": "workspace"}
    )
    return True


def presign_upload(args: Dict[str, Any]) -> Dict[str, Any]:
    input_arg = args.get("input", {}) if args else {}
    workspace_id = input_arg.get("workspace_id")
    filename = input_arg.get("filename")
    if not (workspace_id and filename and INGEST_BUCKET):
        raise ValueError("workspace_id, filename, and ingest bucket are required")
    logger.info("Presign upload for workspace %s file %s", workspace_id, filename)

    key = f"workspace/{workspace_id}/{filename}"
    url = s3.generate_presigned_url(
        ClientMethod="put_object",
        Params={"Bucket": INGEST_BUCKET, "Key": key},
        ExpiresIn=3600,
    )
    return {"uploadUrl": url, "bucket": INGEST_BUCKET, "key": key}


def start_reindex(args: Dict[str, Any]) -> Dict[str, Any]:
    if not STATE_MACHINE_ARN:
        raise RuntimeError("state machine not configured")
    input_arg = args.get("input", {}) if args else {}
    workspace_id = input_arg.get("workspace_id", "default")
    documents = input_arg.get("documents") or []
    exec_suffix = datetime.utcnow().strftime("%Y%m%dT%H%M%S%f")
    logger.info("Start reindex for workspace %s docs=%s", workspace_id, len(documents))
    sfn.start_execution(
        stateMachineArn=STATE_MACHINE_ARN,
        name=f"reindex-{workspace_id}-{exec_suffix}",
        input=json.dumps({"documents": documents}),
    )
    return {"started": True, "workspace_id": workspace_id}


def handler(event: Dict[str, Any], _context: Any) -> Any:
    field = event.get("info", {}).get("fieldName")
    args = event.get("arguments") or {}

    if field == "listWorkspaces":
        return list_workspaces()
    if field == "getWorkspace":
        return get_workspace(args)
    if field == "listDocuments":
        return list_documents(args)
    if field == "createWorkspace":
        return create_workspace(args)
    if field == "presignUpload":
        return presign_upload(args)
    if field == "startReindex":
        return start_reindex(args)
    if field == "deleteWorkspace":
        return delete_workspace(args)
    if field == "deleteDocument":
        return delete_document(args)

    raise ValueError(f"Unsupported field: {field}")


def lambda_handler(event: Dict[str, Any], context: Any) -> Any:
    return handler(event, context)
