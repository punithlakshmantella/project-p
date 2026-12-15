"""DynamoDB repository for per-user notifications."""

import uuid
from datetime import UTC, datetime
from typing import Any

from boto3.dynamodb.conditions import Key

from app.db.dynamo import from_dynamo, to_dynamo


class NotificationsRepository:
    def __init__(self, dynamodb_resource: Any, table_name: str) -> None:
        self._table = dynamodb_resource.Table(table_name)

    def create(
        self,
        *,
        user_id: str,
        kind: str,
        title: str,
        message: str,
        image_id: str | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        notif_id = str(uuid.uuid4())
        sk = f"{now}#{notif_id}"
        item = {
            "user_id": user_id,
            "sk": sk,
            "notification_id": notif_id,
            "kind": kind,
            "title": title,
            "message": message,
            "image_id": image_id or "",
            "read": False,
            "created_at": now,
        }
        self._table.put_item(Item=to_dynamo(item))
        return item

    def list_for_user(self, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
        resp = self._table.query(
            KeyConditionExpression=Key("user_id").eq(user_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [from_dynamo(i) for i in resp.get("Items", [])]

    def mark_read(self, user_id: str, notification_ids: list[str] | None = None) -> int:
        items = self.list_for_user(user_id, limit=200)
        id_filter = set(notification_ids) if notification_ids else None
        updated = 0
        for item in items:
            if item.get("read"):
                continue
            if id_filter is not None and item.get("notification_id") not in id_filter:
                continue
            self._table.update_item(
                Key={"user_id": user_id, "sk": item["sk"]},
                UpdateExpression="SET #read = :read",
                ExpressionAttributeNames={"#read": "read"},
                ExpressionAttributeValues={":read": True},
            )
            updated += 1
        return updated
