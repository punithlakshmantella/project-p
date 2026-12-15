"""User notification endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Request

from app.schemas import MarkNotificationsReadRequest
from app.security import get_current_user

router = APIRouter(tags=["notifications"])


@router.get("/notifications")
def list_notifications(
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    items = request.app.state.notifications_repo.list_for_user(current_user["user_id"])
    unread_count = sum(1 for i in items if not i.get("read"))
    return {"items": items, "unread_count": unread_count}


@router.put("/notifications/read")
def mark_notifications_read(
    request: Request,
    payload: MarkNotificationsReadRequest | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, int]:
    ids = payload.notification_ids if payload else None
    updated = request.app.state.notifications_repo.mark_read(current_user["user_id"], ids)
    return {"updated": updated}
