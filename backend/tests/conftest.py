"""Pytest fixtures providing isolated moto AWS backends and FastAPI TestClient."""

from collections.abc import Generator
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from moto import mock_aws
from PIL import Image

from app.config import Settings
from app.main import create_app


def make_test_image(
    fmt: str = "JPEG", size: tuple[int, int] = (80, 60), color: str = "blue"
) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        jwt_secret_key="integration-test-secret-key-32-chars-min",
        s3_bucket_name="test-moderation-bucket",
        dynamodb_table_prefix="test_",
        auto_create_resources=True,
        moderation_mock=True,
        admin_email="admin@example.com",
        admin_password="AdminPassword123!",
        admin_username="TestAdmin",
        max_upload_size_mb=1,
        rate_limit_auth_per_minute=5,
        rate_limit_default_per_minute=200,
    )


@pytest.fixture
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    with mock_aws():
        app = create_app(settings_override=test_settings)
        with TestClient(app) as tc:
            yield tc
