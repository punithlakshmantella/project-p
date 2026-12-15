"""
Optional AWS Lambda handler triggered by S3 ObjectCreated events.
Shares the exact moderation decision thresholds as backend/app/core/decision.py
and writes the same item shape to DynamoDB.
"""

import os
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import unquote_plus

import boto3

REJECT_THRESHOLD = 90.0
MANUAL_REVIEW_MIN = 70.0


def evaluate_moderation_labels(raw_labels: list[dict[str, Any]]) -> dict[str, Any]:
    labels = sorted(
        [
            {
                "name": str(lbl.get("Name", "")).strip(),
                "parent": str(lbl.get("ParentName", "")).strip(),
                "confidence": round(float(lbl.get("Confidence", 0.0)), 2),
            }
            for lbl in raw_labels
            if lbl.get("Name")
        ],
        key=lambda x: x["confidence"],
        reverse=True,
    )
    if not labels:
        return {
            "status": "approved",
            "max_confidence": 0.0,
            "decision_reason": "No moderation labels detected",
            "explanation": "Auto-approved by Lambda moderation trigger.",
            "labels": [],
        }

    max_conf = round(max(lbl["confidence"] for lbl in labels), 2)
    if max_conf > REJECT_THRESHOLD:
        status = "rejected"
        reason = f"High-confidence unsafe content ({max_conf:.2f}% > 90%)"
    elif max_conf >= MANUAL_REVIEW_MIN:
        status = "pending"
        reason = f"Moderate-confidence content requires manual review ({max_conf:.2f}%)"
    else:
        status = "approved"
        reason = f"Low-confidence signals below review threshold ({max_conf:.2f}% < 70%)"

    return {
        "status": status,
        "max_confidence": max_conf,
        "decision_reason": reason,
        "explanation": f"Lambda pipeline decision: {reason}.",
        "labels": labels,
    }


def _to_dynamo(value: Any) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    region = os.environ.get("AWS_REGION", "us-east-1")
    prefix = os.environ.get("DYNAMODB_TABLE_PREFIX", "imgmod_")
    min_conf = float(os.environ.get("REKOGNITION_MIN_CONFIDENCE", "50"))

    rekognition = boto3.client("rekognition", region_name=region)
    dynamodb = boto3.resource("dynamodb", region_name=region)
    images_table = dynamodb.Table(f"{prefix}images")

    processed = 0
    for rec in event.get("Records", []):
        bucket = rec["s3"]["bucket"]["name"]
        key = unquote_plus(rec["s3"]["object"]["key"])
        size_bytes = int(rec["s3"]["object"].get("size", 0))

        # Expected key shape: uploads/{user_id}/{image_id}.{ext}
        parts = key.split("/")
        if len(parts) != 3 or parts[0] != "uploads":
            continue
        user_id = parts[1]
        filename = parts[2]
        image_id = filename.rsplit(".", 1)[0]

        try:
            resp = rekognition.detect_moderation_labels(
                Image={"S3Object": {"Bucket": bucket, "Name": key}},
                MinConfidence=min_conf,
            )
            decision = evaluate_moderation_labels(resp.get("ModerationLabels", []))
        except Exception:
            decision = {
                "status": "pending",
                "max_confidence": 0.0,
                "decision_reason": "moderation service unavailable",
                "explanation": "Rekognition error in Lambda; held safely for manual review.",
                "labels": [],
            }

        now = datetime.now(UTC).isoformat()
        item = {
            "image_id": image_id,
            "user_id": user_id,
            "username": user_id,
            "filename": filename,
            "s3_key": key,
            "content_type": "image/jpeg",
            "size_bytes": size_bytes,
            "width": 0,
            "height": 0,
            "labels": decision["labels"],
            "max_confidence": decision["max_confidence"],
            "status": decision["status"],
            "decision_reason": decision["decision_reason"],
            "explanation": decision["explanation"],
            "tags": [],
            "history": [
                {
                    "action": f"auto_{decision['status']}",
                    "actor_id": "lambda",
                    "actor_email": "lambda@system",
                    "timestamp": now,
                    "details": decision["decision_reason"],
                }
            ],
            "uploaded_at": now,
            "updated_at": now,
            "reviewed_by": None,
        }
        images_table.put_item(Item=_to_dynamo(item))
        processed += 1

    return {"processed": processed}
