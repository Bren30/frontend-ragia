import json
import os
from typing import Any, Dict, List

import boto3

STATE_MACHINE_ARN = os.environ.get("STATE_MACHINE_ARN", "")
sfn = boto3.client("stepfunctions")


def build_execution_name(records: List[Dict[str, Any]]) -> str:
    """
    Build a descriptive, deterministic-ish execution name using the first messageId
    and its SentTimestamp to avoid collisions, without random UUIDs.
    """
    if not records:
        return "ingest-empty"
    first = records[0]
    msg_id = (first.get("messageId") or "msg").replace(":", "-")
    sent_ts = first.get("attributes", {}).get("SentTimestamp", "ts")
    return f"ingest-{msg_id}-{sent_ts}"


def lambda_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """
    Consume SQS batch and start the processing state machine with a documents list.
    Each SQS message becomes an item in $.documents.
    """
    records: List[Dict[str, Any]] = event.get("Records", [])
    documents: List[Dict[str, Any]] = []
    for record in records:
        # S3 -> SQS notifications carry the S3 event JSON in body
        body_raw = record.get("body")
        body = json.loads(body_raw) if body_raw else {}
        s3_records = body.get("Records", [])
        for s3_rec in s3_records:
            s3_info = s3_rec.get("s3", {})
            bucket = s3_info.get("bucket", {}).get("name")
            key = s3_info.get("object", {}).get("key")
            if not bucket or not key:
                continue
            # Derive workspace_id from key prefix: workspace/{workspace_id}/filename
            parts = key.split("/")
            workspace_id = parts[1] if len(parts) > 1 else "default"
            documents.append(
                {
                    "messageId": record.get("messageId"),
                    "bucket": bucket,
                    "key": key,
                    "workspace_id": workspace_id,
                }
            )

    if not documents or not STATE_MACHINE_ARN:
        return {"skipped": True, "count": len(documents)}

    exec_name = build_execution_name(records)
    sfn.start_execution(
        stateMachineArn=STATE_MACHINE_ARN,
        name=exec_name,
        input=json.dumps({"documents": documents}),
    )

    return {"started": True, "count": len(documents), "execution": exec_name}
