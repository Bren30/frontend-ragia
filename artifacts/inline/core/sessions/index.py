import os
import logging
from datetime import datetime
from typing import Any, Dict, List

import boto3
from boto3.dynamodb.conditions import Attr, Key

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SESSIONS_TABLE = os.environ.get("SESSIONS_TABLE_NAME", "")
INGEST_BUCKET = os.environ.get("INGEST_BUCKET_NAME", "")

dynamodb = boto3.resource("dynamodb")
sessions_table = dynamodb.Table(SESSIONS_TABLE) if SESSIONS_TABLE else None
s3 = boto3.client("s3")


def list_sessions() -> List[Dict[str, Any]]:
    if not sessions_table:
        raise RuntimeError("sessions table not configured")
    resp = sessions_table.scan(
        FilterExpression=Attr("item_id").eq("session"),
    )
    return resp.get("Items", [])


def get_session(args: Dict[str, Any]) -> Dict[str, Any] | None:
    if not sessions_table:
        raise RuntimeError("sessions table not configured")
    session_id = args.get("session_id") or args.get("id")
    if not session_id:
        raise ValueError("session_id required")
    meta = sessions_table.get_item(
        Key={"session_id": session_id, "item_id": "session"}
    ).get("Item")
    if not meta:
        return None
    messages_resp = sessions_table.query(
        KeyConditionExpression=Key("session_id").eq(session_id) & Key("item_id").begins_with("message#")
    )
    messages = messages_resp.get("Items", [])
    meta["messages"] = [
        {
            "role": m.get("role"),
            "content": m.get("content"),
            "created_at": m.get("created_at"),
            "chunk_id": m.get("chunk_id"),
            "done": m.get("done"),
        }
        for m in sorted(messages, key=lambda m: m.get("created_at", ""))
    ]
    return meta


def create_session(args: Dict[str, Any]) -> Dict[str, Any]:
    if not sessions_table:
        raise RuntimeError("sessions table not configured")
    input_arg = args.get("input", {}) if args else {}
    session_id = input_arg.get("session_id") or input_arg.get("id") or datetime.utcnow().strftime("%Y%m%dT%H%M%S%f")
    name = input_arg.get("name", session_id)
    now = datetime.utcnow().isoformat()
    item = {
        "session_id": session_id,
        "item_id": "session",
        "name": name,
        "created_at": now,
        "updated_at": now,
    }
    sessions_table.put_item(Item=item)
    return {
        "session_id": session_id,
        "name": name,
        "created_at": now,
        "updated_at": now,
        "messages": [],
    }


def delete_session(args: Dict[str, Any]) -> Dict[str, Any]:
    if not sessions_table:
        raise RuntimeError("sessions table not configured")
    session_id = args.get("session_id") or args.get("id")
    if not session_id:
        raise ValueError("session_id required")
    logger.info("Deleting session %s", session_id)
    resp = sessions_table.query(
        KeyConditionExpression=Key("session_id").eq(session_id),
    )
    items = resp.get("Items", [])
    with sessions_table.batch_writer() as batch:
        for item in items:
            batch.delete_item(Key={"session_id": item["session_id"], "item_id": item["item_id"]})
    return {"id": session_id, "deleted": True}


def delete_user_sessions() -> List[Dict[str, Any]]:
    if not sessions_table:
        raise RuntimeError("sessions table not configured")
    resp = sessions_table.scan()
    items = resp.get("Items", [])
    deleted_ids = set()
    with sessions_table.batch_writer() as batch:
        for item in items:
            deleted_ids.add(item.get("session_id"))
            batch.delete_item(Key={"session_id": item["session_id"], "item_id": item["item_id"]})
    return [{"id": sid, "deleted": True} for sid in deleted_ids if sid]


def get_upload_file_url(args: Dict[str, Any]) -> Dict[str, Any]:
    input_arg = args.get("input", {}) if args else {}
    file_name = input_arg.get("fileName") or input_arg.get("filename")
    if not (file_name and INGEST_BUCKET):
        raise ValueError("fileName and ingest bucket are required")
    key = f"attachments/{file_name}"
    url = s3.generate_presigned_url(
        ClientMethod="put_object",
        Params={"Bucket": INGEST_BUCKET, "Key": key},
        ExpiresIn=900,
    )
    return {"uploadUrl": url, "bucket": INGEST_BUCKET, "key": key}


def get_file_url(args: Dict[str, Any]) -> Dict[str, Any]:
    input_arg = args.get("input", {}) if args else {}
    file_name = input_arg.get("fileName") or input_arg.get("filename")
    if not (file_name and INGEST_BUCKET):
        raise ValueError("fileName and ingest bucket are required")
    key = f"attachments/{file_name}"
    url = s3.generate_presigned_url(
        ClientMethod="get_object",
        Params={"Bucket": INGEST_BUCKET, "Key": key},
        ExpiresIn=900,
    )
    return {"url": url, "bucket": INGEST_BUCKET, "key": key}


def handler(event: Dict[str, Any], _context: Any) -> Any:
    field = event.get("info", {}).get("fieldName")
    args = event.get("arguments") or {}

    if field == "listSessions":
        return list_sessions()
    if field == "getSession":
        return get_session(args)
    if field == "createSession":
        return create_session(args)
    if field == "deleteSession":
        return delete_session(args)
    if field == "deleteUserSessions":
        return delete_user_sessions()
    if field == "getUploadFileURL":
        return get_upload_file_url(args)
    if field == "getFileURL":
        return get_file_url(args)

    raise ValueError(f"Unsupported field: {field}")


def lambda_handler(event: Dict[str, Any], context: Any) -> Any:
    return handler(event, context)
