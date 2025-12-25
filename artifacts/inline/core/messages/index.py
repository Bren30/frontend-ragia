import logging
import os
from datetime import datetime
from typing import Any, Dict

import boto3

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SESSIONS_TABLE = os.environ.get("SESSIONS_TABLE_NAME", "")

dynamodb = boto3.resource("dynamodb")
sessions_table = dynamodb.Table(SESSIONS_TABLE) if SESSIONS_TABLE else None


def persist_message(input_arg: Dict[str, Any]) -> Dict[str, Any]:
    session_id = input_arg.get("session_id")
    content = input_arg.get("content")
    role = input_arg.get("role")
    chunk_id = input_arg.get("chunk_id")
    done = bool(input_arg.get("done", False))
    created_at = input_arg.get("created_at") or datetime.utcnow().isoformat()
    if not (session_id and content is not None):
        raise ValueError("session_id and content are required")

    message = {
        "session_id": session_id,
        "content": content,
        "role": role,
        "chunk_id": chunk_id,
        "done": done,
        "created_at": created_at,
    }

    if sessions_table and done:
        item_id = f"message#{created_at}"
        put_item = {k: v for k, v in message.items() if v is not None}
        put_item["item_id"] = item_id
        sessions_table.put_item(Item=put_item)
        logger.info(
            {
                "stage": "message_persisted",
                "session_id": session_id,
                "item_id": item_id,
                "done": done,
            }
        )
    else:
        logger.warning({"stage": "sessions_table_not_configured", "session_id": session_id})

    return message


def lambda_handler(event: Dict[str, Any], _context: Any) -> Any:
    field = event.get("info", {}).get("fieldName")
    args = event.get("arguments") or {}
    if field == "publishMessage":
        input_arg = args.get("input", {}) if args else {}
        return persist_message(input_arg)
    raise ValueError(f"Unsupported field: {field}")
