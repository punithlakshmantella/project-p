"""DynamoDB repository for moderated images and queries."""

from typing import Any

from boto3.dynamodb.conditions import Key

from app.db.dynamo import from_dynamo, to_dynamo


class ImagesRepository:
    def __init__(self, dynamodb_resource: Any, table_name: str) -> None:
        self._table = dynamodb_resource.Table(table_name)

    def create(self, item: dict[str, Any]) -> dict[str, Any]:
        self._table.put_item(Item=to_dynamo(item))
        return item

    def get_by_id(self, image_id: str) -> dict[str, Any] | None:
        resp = self._table.get_item(Key={"image_id": image_id})
        item = resp.get("Item")
        return from_dynamo(item) if item else None

    def list_by_user(self, user_id: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "IndexName": "user-index",
            "KeyConditionExpression": Key("user_id").eq(user_id),
            "ScanIndexForward": False,
        }
        while True:
            resp = self._table.query(**kwargs)
            items.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return [from_dynamo(i) for i in items]

    def list_by_status(self, status: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "IndexName": "status-index",
            "KeyConditionExpression": Key("status").eq(status),
            "ScanIndexForward": False,
        }
        while True:
            resp = self._table.query(**kwargs)
            items.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return [from_dynamo(i) for i in items]

    def list_all(self) -> list[dict[str, Any]]:
        # Known scaling trade-off documented in database/SCHEMA.md:
        # Staff multi-filter gallery scans the images table.
        items: list[dict[str, Any]] = []
        resp = self._table.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = self._table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        result = [from_dynamo(i) for i in items]
        result.sort(key=lambda x: str(x.get("uploaded_at", "")), reverse=True)
        return result

    def update_moderation(
        self,
        image_id: str,
        *,
        status: str,
        decision_reason: str,
        explanation: str,
        reviewed_by: str,
        history: list[dict[str, Any]],
        updated_at: str,
    ) -> dict[str, Any] | None:
        resp = self._table.update_item(
            Key={"image_id": image_id},
            UpdateExpression=(
                "SET #status = :status, decision_reason = :reason, "
                "explanation = :explanation, reviewed_by = :reviewed_by, "
                "history = :history, updated_at = :updated_at"
            ),
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues=to_dynamo(
                {
                    ":status": status,
                    ":reason": decision_reason,
                    ":explanation": explanation,
                    ":reviewed_by": reviewed_by,
                    ":history": history,
                    ":updated_at": updated_at,
                }
            ),
            ReturnValues="ALL_NEW",
        )
        attrs = resp.get("Attributes")
        return from_dynamo(attrs) if attrs else None

    def update_tags(
        self,
        image_id: str,
        tags: list[str],
        history: list[dict[str, Any]],
        updated_at: str,
    ) -> dict[str, Any] | None:
        resp = self._table.update_item(
            Key={"image_id": image_id},
            UpdateExpression="SET tags = :tags, history = :history, updated_at = :updated_at",
            ExpressionAttributeValues=to_dynamo(
                {":tags": tags, ":history": history, ":updated_at": updated_at}
            ),
            ReturnValues="ALL_NEW",
        )
        attrs = resp.get("Attributes")
        return from_dynamo(attrs) if attrs else None

    def delete(self, image_id: str) -> None:
        self._table.delete_item(Key={"image_id": image_id})
