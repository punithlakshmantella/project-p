"""DynamoDB repository for monthly-partitioned audit logs."""

import uuid
from datetime import UTC, datetime
from typing import Any

from boto3.dynamodb.conditions import Key

from app.db.dynamo import from_dynamo, to_dynamo


class AuditRepository:
    def __init__(self, dynamodb_resource: Any, table_name: str) -> None:
        self._table = dynamodb_resource.Table(table_name)

    def log_event(
        self,
        *,
        event: str,
        actor_id: str,
        actor_email: str,
        target_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        month_key = f"AUDIT#{now.strftime('%Y-%m')}"
        event_id = str(uuid.uuid4())
        ts = now.isoformat()
        item = {
            "pk": month_key,
            "sk": f"{ts}#{event_id}",
            "audit_id": event_id,
            "event": event,
            "actor_id": actor_id,
            "actor_email": actor_email,
            "target_id": target_id or "",
            "details": details or {},
            "timestamp": ts,
        }
        self._table.put_item(Item=to_dynamo(item))
        return item

    def list_by_month(self, month: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        target_month = month or datetime.now(UTC).strftime("%Y-%m")
        pk = f"AUDIT#{target_month}"
        resp = self._table.query(
            KeyConditionExpression=Key("pk").eq(pk),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [from_dynamo(i) for i in resp.get("Items", [])]
