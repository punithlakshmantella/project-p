"""Admin-only endpoints: audit logs, user listing, and role management."""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.routers.auth import to_user_out
from app.schemas import RoleUpdateRequest, UserOut
from app.security import require_roles

router = APIRouter(tags=["admin"])


@router.get("/audit")
def list_audit_logs(
    request: Request,
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    limit: int = Query(default=200, ge=1, le=500),
    _: dict[str, Any] = Depends(require_roles("admin")),
) -> dict[str, Any]:
    target_month = month or datetime.now(UTC).strftime("%Y-%m")
    items = request.app.state.audit_repo.list_by_month(month=target_month, limit=limit)
    return {"month": target_month, "items": items}


@router.get("/users", response_model=list[UserOut])
def list_users(
    request: Request,
    _: dict[str, Any] = Depends(require_roles("admin")),
) -> list[UserOut]:
    users = request.app.state.users_repo.list_all()
    users.sort(key=lambda u: str(u.get("created_at", "")), reverse=True)
    return [to_user_out(u) for u in users]


@router.put("/users/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    request: Request,
    admin_user: dict[str, Any] = Depends(require_roles("admin")),
) -> UserOut:
    users_repo = request.app.state.users_repo
    target = users_repo.get_by_id(user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    old_role = target.get("role")
    updated = users_repo.update_role(user_id, payload.role)
    request.app.state.audit_repo.log_event(
        event="role_change",
        actor_id=admin_user["user_id"],
        actor_email=admin_user["email"],
        target_id=user_id,
        details={"target_email": target["email"], "old_role": old_role, "new_role": payload.role},
    )
    return to_user_out(updated or target)
