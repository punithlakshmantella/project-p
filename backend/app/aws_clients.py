"""Factory for Boto3 AWS service clients and DynamoDB resource."""

from dataclasses import dataclass
from typing import Any

import boto3
from botocore.config import Config

from app.config import Settings


@dataclass
class AWSClients:
    s3: Any
    rekognition: Any
    dynamodb_resource: Any
    dynamodb_client: Any
    ses: Any


def _boto_kwargs(settings: Settings) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "region_name": settings.aws_region,
        "config": Config(retries={"max_attempts": 3, "mode": "standard"}),
    }
    if settings.aws_access_key_id and settings.aws_secret_access_key:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    elif settings.aws_endpoint_url:
        # LocalStack / moto-server endpoints still require non-empty dummy keys in botocore
        kwargs["aws_access_key_id"] = "local"
        kwargs["aws_secret_access_key"] = "local"

    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
    return kwargs


def create_aws_clients(settings: Settings) -> AWSClients:
    """Create Boto3 clients using IAM instance role by default or explicit config."""
    kwargs = _boto_kwargs(settings)
    return AWSClients(
        s3=boto3.client("s3", **kwargs),
        rekognition=boto3.client("rekognition", **kwargs),
        dynamodb_resource=boto3.resource("dynamodb", **kwargs),
        dynamodb_client=boto3.client("dynamodb", **kwargs),
        ses=boto3.client("ses", **kwargs),
    )
