"""Moto-based unit test for the optional S3-triggered Lambda moderation handler."""

import importlib.util
from pathlib import Path

import boto3
from moto import mock_aws

LAMBDA_PATH = Path(__file__).resolve().parents[2] / "aws" / "lambda" / "moderation_handler.py"
SPEC = importlib.util.spec_from_file_location("moderation_handler", LAMBDA_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_lambda_decision_logic_boundaries() -> None:
    assert MOD.evaluate_moderation_labels([])["status"] == "approved"
    assert (
        MOD.evaluate_moderation_labels([{"Name": "Swimwear", "Confidence": 69.99}])["status"]
        == "approved"
    )
    assert (
        MOD.evaluate_moderation_labels([{"Name": "Suggestive", "Confidence": 70.0}])["status"]
        == "pending"
    )
    assert (
        MOD.evaluate_moderation_labels([{"Name": "Suggestive", "Confidence": 90.0}])["status"]
        == "pending"
    )
    assert (
        MOD.evaluate_moderation_labels([{"Name": "Explicit", "Confidence": 90.01}])["status"]
        == "rejected"
    )


@mock_aws
def test_lambda_handler_writes_item_on_s3_event(monkeypatch) -> None:
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("DYNAMODB_TABLE_PREFIX", "lmb_")

    ddb = boto3.client("dynamodb", region_name="us-east-1")
    ddb.create_table(
        TableName="lmb_images",
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "image_id", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "image_id", "KeyType": "HASH"}],
    )

    # Simulate S3 event; Rekognition call inside moto may error or return empty -> fail-safe or ok
    event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": "demo-bucket"},
                    "object": {"key": "uploads/user-1/img-99.jpg", "size": 1234},
                }
            }
        ]
    }
    res = MOD.lambda_handler(event, None)
    assert res == {"processed": 1}

    table = boto3.resource("dynamodb", region_name="us-east-1").Table("lmb_images")
    item = table.get_item(Key={"image_id": "img-99"}).get("Item")
    assert item is not None
    assert item["user_id"] == "user-1"
    assert item["status"] in {"approved", "pending", "rejected"}
