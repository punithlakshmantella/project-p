"""Auto-provision S3 bucket and DynamoDB tables, and seed initial admin user."""

import json
import logging
import uuid
from datetime import UTC, datetime

import bcrypt
from botocore.exceptions import ClientError

from app.aws_clients import AWSClients
from app.config import Settings
from app.db.users_repo import UsersRepository

logger = logging.getLogger("app.bootstrap")


def _ensure_s3_bucket(clients: AWSClients, settings: Settings) -> None:
    bucket = settings.s3_bucket_name
    try:
        clients.s3.head_bucket(Bucket=bucket)
    except ClientError:
        create_kwargs: dict[str, object] = {"Bucket": bucket}
        if settings.aws_region != "us-east-1":
            create_kwargs["CreateBucketConfiguration"] = {
                "LocationConstraint": settings.aws_region
            }
        clients.s3.create_bucket(**create_kwargs)
        logger.info("Created S3 bucket", extra={"fields": {"bucket": bucket}})

    # Enforce private bucket, AES-256 encryption, and frontend CORS allow-list
    clients.s3.put_public_access_block(
        Bucket=bucket,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )
    clients.s3.put_bucket_encryption(
        Bucket=bucket,
        ServerSideEncryptionConfiguration={
            "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
        },
    )
    clients.s3.put_bucket_cors(
        Bucket=bucket,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedHeaders": ["*"],
                    "AllowedMethods": ["GET", "PUT", "POST"],
                    "AllowedOrigins": settings.cors_origins_list,
                    "ExposeHeaders": ["ETag"],
                    "MaxAgeSeconds": 3000,
                }
            ]
        },
    )


def _create_table_if_missing(clients: AWSClients, params: dict) -> None:
    name = params["TableName"]
    try:
        clients.dynamodb_client.describe_table(TableName=name)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code != "ResourceNotFoundException":
            raise
        clients.dynamodb_client.create_table(**params)
        waiter = clients.dynamodb_client.get_waiter("table_exists")
        waiter.wait(TableName=name)
        logger.info("Created DynamoDB table", extra={"fields": {"table": name}})


def ensure_aws_resources(clients: AWSClients, settings: Settings) -> None:
    """Provision S3 bucket and all 4 DynamoDB tables when AUTO_CREATE_RESOURCES=true."""
    if not settings.auto_create_resources:
        return

    _ensure_s3_bucket(clients, settings)

    _create_table_if_missing(
        clients,
        {
            "TableName": settings.users_table_name,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "email", "AttributeType": "S"},
            ],
            "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "email-index",
                    "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
    )

    _create_table_if_missing(
        clients,
        {
            "TableName": settings.images_table_name,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "image_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "status", "AttributeType": "S"},
                {"AttributeName": "uploaded_at", "AttributeType": "S"},
            ],
            "KeySchema": [{"AttributeName": "image_id", "KeyType": "HASH"}],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "user-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "uploaded_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "status-index",
                    "KeySchema": [
                        {"AttributeName": "status", "KeyType": "HASH"},
                        {"AttributeName": "uploaded_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
    )

    _create_table_if_missing(
        clients,
        {
            "TableName": settings.audit_table_name,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
        },
    )

    _create_table_if_missing(
        clients,
        {
            "TableName": settings.notifications_table_name,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "user_id", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
        },
    )


def seed_admin_user(users_repo: UsersRepository, settings: Settings) -> None:
    """Create the initial admin account from env vars if it does not yet exist."""
    email = settings.admin_email.strip().lower()
    if not email or not settings.admin_password:
        return
    if users_repo.get_by_email(email):
        return

    pw_bytes = settings.admin_password.encode("utf-8")[:72]
    pw_hash = bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")
    now = datetime.now(UTC).isoformat()
    users_repo.create(
        {
            "user_id": str(uuid.uuid4()),
            "email": email,
            "username": settings.admin_username,
            "password_hash": pw_hash,
            "role": "admin",
            "email_notifications": True,
            "created_at": now,
            "updated_at": now,
        }
    )
    logger.info("Seeded initial admin user", extra={"fields": {"email": json.dumps(email)}})
