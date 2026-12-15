"""DynamoDB repository for user accounts."""

from datetime import UTC, datetime
from typing import Any

from boto3.dynamodb.conditions import Key

from app.db.dynamo import from_dynamo, to_dynamo


class UsersRepository:
    def __init__(self, dynamodb_resource: Any, table_name: str) -> None:
        self._table = dynamodb_resource.Table(table_name)

    def get_by_id(self, user_id: str) -> dict[str, Any] | None:
        resp = self._table.get_item(Key={"user_id": user_id})
        item = resp.get("Item")
        return from_dynamo(item) if item else None

    def get_by_email(self, email: str) -> dict[str, Any] | None:
        normalized = email.strip().lower()
        resp = self._table.query(
            IndexName="email-index",
            KeyConditionExpression=Key("email").eq(normalized),
            Limit=1,
        )
        items = resp.get("Items", [])
        return from_dynamo(items[0]) if items else None

    def create(self, user: dict[str, Any]) -> dict[str, Any]:
        self._table.put_item(Item=to_dynamo(user))
        return user

    def update_profile(
        self,
        user_id: str,
        username: str | None = None,
        email_notifications: bool | None = None,
    ) -> dict[str, Any] | None:
        expr_parts: list[str] = ["#updated_at = :updated_at"]
        names: dict[str, str] = {"#updated_at": "updated_at"}
        values: dict[str, Any] = {":updated_at": datetime.now(UTC).isoformat()}

        if username is not None:
            expr_parts.append("#username = :username")
            names["#username"] = "username"
            values[":username"] = username
        if email_notifications is not None:
            expr_parts.append("#email_notifications = :email_notifications")
            names["#email_notifications"] = "email_notifications"
            values[":email_notifications"] = email_notifications

        resp = self._table.update_item(
            Key={"user_id": user_id},
            UpdateExpression="SET " + ", ".join(expr_parts),
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=to_dynamo(values),
            ReturnValues="ALL_NEW",
        )
        attrs = resp.get("Attributes")
        return from_dynamo(attrs) if attrs else None

    def update_role(self, user_id: str, role: str) -> dict[str, Any] | None:
        resp = self._table.update_item(
            Key={"user_id": user_id},
            UpdateExpression="SET #role = :role, #updated_at = :updated_at",
            ExpressionAttributeNames={"#role": "role", "#updated_at": "updated_at"},
            ExpressionAttributeValues={
                ":role": role,
                ":updated_at": datetime.now(UTC).isoformat(),
            },
            ReturnValues="ALL_NEW",
        )
        attrs = resp.get("Attributes")
        return from_dynamo(attrs) if attrs else None

    def list_all(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        resp = self._table.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = self._table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        return [from_dynamo(i) for i in items]
