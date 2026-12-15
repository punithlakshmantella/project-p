"""Authentication and user profile endpoints."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.schemas import AuthResponse, LoginRequest, ProfileUpdateRequest, RegisterRequest, UserOut
from app.security import (
    INVALID_CREDENTIALS_MSG,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(tags=["auth"])


def to_user_out(user: dict[str, Any]) -> UserOut:
    return UserOut(
        user_id=user["user_id"],
        email=user["email"],
        username=user["username"],
        role=user["role"],
        email_notifications=bool(user.get("email_notifications", True)),
        created_at=user["created_at"],
        updated_at=user.get("updated_at"),
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request) -> AuthResponse:
    users_repo = request.app.state.users_repo
    audit_repo = request.app.state.audit_repo
    settings = request.app.state.settings

    email = payload.email.strip().lower()
    if users_repo.get_by_email(email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(UTC).isoformat()
    user_record = {
        "user_id": str(uuid.uuid4()),
        "email": email,
        "username": payload.username.strip(),
        "password_hash": hash_password(payload.password),
        # Registration always assigns the least-privileged 'user' role
        "role": "user",
        "email_notifications": True,
        "created_at": now,
        "updated_at": now,
    }
    users_repo.create(user_record)

    audit_repo.log_event(
        event="register",
        actor_id=user_record["user_id"],
        actor_email=email,
        target_id=user_record["user_id"],
        details={"username": user_record["username"]},
    )

    token = create_access_token(
        user_id=user_record["user_id"],
        role=user_record["role"],
        settings=settings,
    )
    return AuthResponse(access_token=token, user=to_user_out(user_record))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request) -> AuthResponse:
    users_repo = request.app.state.users_repo
    audit_repo = request.app.state.audit_repo
    settings = request.app.state.settings

    email = payload.email.strip().lower()
    user = users_repo.get_by_email(email)
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        audit_repo.log_event(
            event="login_failed",
            actor_id=user["user_id"] if user else "anonymous",
            actor_email=email,
            details={"reason": "invalid_credentials"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS_MSG,
        )

    audit_repo.log_event(
        event="login",
        actor_id=user["user_id"],
        actor_email=email,
        target_id=user["user_id"],
    )
    token = create_access_token(user_id=user["user_id"], role=user["role"], settings=settings)
    return AuthResponse(access_token=token, user=to_user_out(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserOut:
    return to_user_out(current_user)


@router.put("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UserOut:
    updated = request.app.state.users_repo.update_profile(
        current_user["user_id"],
        username=payload.username.strip() if payload.username is not None else None,
        email_notifications=payload.email_notifications,
    )
    return to_user_out(updated or current_user)
