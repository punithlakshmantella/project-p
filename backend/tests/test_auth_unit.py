"""Unit tests for password policy, bcrypt hashing, PyJWT tokens, and prod config guards."""

from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.config import DEFAULT_JWT_SECRET, Settings
from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    validate_password_policy,
    verify_password,
)


def test_password_policy_boundaries() -> None:
    validate_password_policy("12345678")
    validate_password_policy("a" * 72)

    with pytest.raises(ValueError, match="between 8 and 72"):
        validate_password_policy("1234567")

    with pytest.raises(ValueError, match="between 8 and 72"):
        validate_password_policy("a" * 73)


def test_bcrypt_hash_and_verify() -> None:
    pw_hash = hash_password("StrongPass123!")
    assert pw_hash.startswith("$2")
    assert verify_password("StrongPass123!", pw_hash) is True
    assert verify_password("WrongPass123!", pw_hash) is False
    assert verify_password("a" * 80, pw_hash) is False


def test_jwt_create_and_decode() -> None:
    settings = Settings(jwt_secret_key="test-secret-key-at-least-32-chars-long")
    token = create_access_token(user_id="u-123", role="moderator", settings=settings)
    payload = decode_access_token(token, settings)
    assert payload["sub"] == "u-123"
    assert payload["role"] == "moderator"


def test_jwt_rejects_expired_and_tampered() -> None:
    settings = Settings(jwt_secret_key="test-secret-key-at-least-32-chars-long")
    expired = create_access_token(
        user_id="u-1",
        role="user",
        settings=settings,
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(HTTPException) as exc:
        decode_access_token(expired, settings)
    assert exc.value.status_code == 401

    other = Settings(jwt_secret_key="different-secret-key-at-least-32-chars")
    valid = create_access_token(user_id="u-1", role="user", settings=settings)
    with pytest.raises(HTTPException) as exc2:
        decode_access_token(valid, other)
    assert exc2.value.status_code == 401


def test_production_refuses_default_jwt_secret() -> None:
    bad = Settings(app_env="production", jwt_secret_key=DEFAULT_JWT_SECRET)
    with pytest.raises(RuntimeError, match="Refusing to start in production"):
        bad.validate_production_guards()

    good = Settings(
        app_env="production",
        jwt_secret_key="super-strong-production-secret-key-32plus",
    )
    good.validate_production_guards()


def test_vercel_origins_included_in_cors() -> None:
    s = Settings(
        vercel_url="project-p-preview.vercel.app",
        vercel_project_production_url="project-p.vercel.app",
    )
    assert "https://project-p-preview.vercel.app" in s.cors_origins_list
    assert "https://project-p.vercel.app" in s.cors_origins_list
