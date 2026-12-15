"""Image search filtering and manual moderation review workflow helpers."""

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request, status


def matches_image_filters(
    item: dict[str, Any],
    *,
    q: str | None,
    status_filter: str | None,
    user_filter: str | None,
    label_filter: str | None,
    date_from: str | None,
    date_to: str | None,
) -> bool:
    if status_filter and item.get("status") != status_filter:
        return False
    if user_filter:
        uf = user_filter.strip().lower()
        if item.get("user_id", "").lower() != uf and uf not in item.get("username", "").lower():
            return False
    if label_filter:
        lf = label_filter.strip().lower()
        if not any(lf in str(lbl.get("name", "")).lower() for lbl in item.get("labels", [])):
            return False
    uploaded_date = str(item.get("uploaded_at", ""))[:10]
    if date_from and uploaded_date < date_from:
        return False
    if date_to and uploaded_date > date_to:
        return False
    if q:
        needle = q.strip().lower()
        haystacks = [
            str(item.get("filename", "")),
            str(item.get("username", "")),
            str(item.get("status", "")),
            str(item.get("uploaded_at", "")),
            " ".join(str(t) for t in item.get("tags", [])),
            " ".join(str(lbl.get("name", "")) for lbl in item.get("labels", [])),
        ]
        if not any(needle in h.lower() for h in haystacks):
            return False
    return True


async def apply_review_decision(
    *,
    request: Request,
    image_id: str,
    new_status: str,
    reason: str | None,
    reviewer: dict[str, Any],
) -> dict[str, Any]:
    item = request.app.state.images_repo.get_by_id(image_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    now = datetime.now(UTC).isoformat()
    verb = "approved" if new_status == "approved" else "rejected"
    audit_event = "approval" if new_status == "approved" else "rejection"
    decision_reason = reason.strip() if reason and reason.strip() else f"Manually {verb} by staff"
    explanation = (
        f"Manually {verb} by {reviewer.get('username', reviewer['email'])}. "
        f"Notes: {decision_reason}."
    )

    history = list(item.get("history", []))
    history.append(
        {
            "action": verb,
            "actor_id": reviewer["user_id"],
            "actor_email": reviewer["email"],
            "timestamp": now,
            "details": decision_reason,
        }
    )

    updated = request.app.state.images_repo.update_moderation(
        image_id,
        status=new_status,
        decision_reason=decision_reason,
        explanation=explanation,
        reviewed_by=reviewer["email"],
        history=history,
        updated_at=now,
    )
    assert updated is not None

    request.app.state.audit_repo.log_event(
        event=audit_event,
        actor_id=reviewer["user_id"],
        actor_email=reviewer["email"],
        target_id=image_id,
        details={"filename": item["filename"], "reason": decision_reason},
    )

    owner_id = item["user_id"]
    notif_title = "Approved" if new_status == "approved" else "Rejected"
    notif = request.app.state.notifications_repo.create(
        user_id=owner_id,
        kind=verb,
        title=notif_title,
        message=f"Your image '{item['filename']}' was {verb}: {decision_reason}",
        image_id=image_id,
    )

    owner = request.app.state.users_repo.get_by_id(owner_id)
    if owner:
        request.app.state.email_service.send_moderation_notice(
            recipient_email=owner["email"],
            filename=item["filename"],
            status=new_status,
            reason=decision_reason,
            email_enabled_for_user=bool(owner.get("email_notifications", True)),
        )

    await request.app.state.ws_manager.push_notification(owner_id, notif)
    await request.app.state.ws_manager.broadcast_refresh(owner_id, reason=verb)
    return updated
