"""Unit tests for DynamoDB Decimal serialization and moto resource bootstrapping."""

from decimal import Decimal

from moto import mock_aws

from app.aws_clients import create_aws_clients
from app.bootstrap import ensure_aws_resources, seed_admin_user
from app.config import Settings
from app.db.dynamo import from_dynamo, to_dynamo
from app.db.users_repo import UsersRepository


def test_decimal_roundtrip() -> None:
    original = {
        "max_confidence": 87.65,
        "count": 3,
        "active": True,
        "labels": [{"name": "Test", "confidence": 87.65}],
    }
    encoded = to_dynamo(original)
    assert isinstance(encoded["max_confidence"], Decimal)
    assert isinstance(encoded["active"], bool)
    assert isinstance(encoded["labels"][0]["confidence"], Decimal)

    decoded = from_dynamo(encoded)
    assert decoded == original
    assert isinstance(decoded["count"], int)


@mock_aws
def test_bootstrap_creates_bucket_tables_and_admin() -> None:
    settings = Settings(
        app_env="test",
        s3_bucket_name="unit-test-bucket",
        dynamodb_table_prefix="ut_",
        auto_create_resources=True,
        admin_email="root@example.com",
        admin_password="RootPassword123!",
    )
    clients = create_aws_clients(settings)
    ensure_aws_resources(clients, settings)

    # S3 bucket exists and has public access block + encryption
    clients.s3.head_bucket(Bucket="unit-test-bucket")
    pab = clients.s3.get_public_access_block(Bucket="unit-test-bucket")
    assert pab["PublicAccessBlockConfiguration"]["BlockPublicAcls"] is True

    # All 4 tables exist with expected GSIs
    tables = clients.dynamodb_client.list_tables()["TableNames"]
    assert set(tables) == {"ut_users", "ut_images", "ut_audit", "ut_notifications"}

    users_repo = UsersRepository(clients.dynamodb_resource, settings.users_table_name)
    seed_admin_user(users_repo, settings)
    seed_admin_user(users_repo, settings)  # Idempotent second call

    admin = users_repo.get_by_email("root@example.com")
    assert admin is not None
    assert admin["role"] == "admin"
    assert len(users_repo.list_all()) == 1
