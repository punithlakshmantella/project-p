"""Upload pipeline orchestrator and image DTO serializer."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import UploadFile

from app.config import Settings
from app.core.validation import UploadValidationError, read_limited_bytes, validate_image_bytes
from app.db.audit_repo import AuditRepository
from app.db.images_repo import ImagesRepository
from app.db.notifications_repo import NotificationsRepository
from app.schemas import ImageOut, UploadFileResult
from app.services.email_service import EmailService
from app.services.moderation_service import ModerationService
from app.services.storage_service import StorageService
from app.services.ws_manager import WebSocketManager


def serialize_image(item: dict[str, Any], storage: StorageService) -> ImageOut:
    """Convert DynamoDB item to public DTO, replacing raw s3_key with presigned URL."""
    url = storage.get_presigned_url(item["s3_key"])
    return ImageOut(
        image_id=item["image_id"],
        user_id=item["user_id"],
        username=item.get("username", ""),
        filename=item["filename"],
        image_url=url,
        content_type=item.get("content_type", "image/jpeg"),
        size_bytes=int(item.get("size_bytes", 0)),
        width=int(item.get("width", 0)),
        height=int(item.get("height", 0)),
        labels=item.get("labels", []),
        max_confidence=float(item.get("max_confidence", 0.0)),
        status=item["status"],
        decision_reason=item.get("decision_reason", ""),
        explanation=item.get("explanation", ""),
        tags=item.get("tags", []),
        history=item.get("history", []),
        uploaded_at=item["uploaded_at"],
        updated_at=item.get("updated_at", item["uploaded_at"]),
        reviewed_by=item.get("reviewed_by"),
    )


async def process_upload_batch(
    *,
    files: list[UploadFile],
    user: dict[str, Any],
    settings: Settings,
    storage: StorageService,
    moderation: ModerationService,
    images_repo: ImagesRepository,
    audit_repo: AuditRepository,
    notifications_repo: NotificationsRepository,
    email_service: EmailService,
    ws_manager: WebSocketManager,
) -> list[UploadFileResult]:
    results: list[UploadFileResult] = []
    any_succeeded = False

    for upload in files:
        raw_name = upload.filename or "upload"
        try:
            data = await read_limited_bytes(upload, settings.max_upload_bytes)
            validated = validate_image_bytes(
                raw_name,
                upload.content_type,
                data,
                settings.max_upload_bytes,
            )
        except UploadValidationError as exc:
            results.append(UploadFileResult(filename=raw_name, ok=False, error=str(exc)))
            continue

        image_id = str(uuid.uuid4())
        s3_key = storage.build_key(user["user_id"], image_id, validated.ext)
        storage.upload_image(s3_key, validated.data, validated.content_type)

        decision, width, height = moderation.moderate(
            image_bytes=validated.data,
            content_type=validated.content_type,
            filename=validated.sanitized_filename,
        )

        now = datetime.now(UTC).isoformat()
        auto_event = f"auto_{decision.status}"
        history = [
            {
                "action": "uploaded",
                "actor_id": user["user_id"],
                "actor_email": user["email"],
                "timestamp": now,
                "details": (
                    f"Uploaded {validated.sanitized_filename} ({validated.size_bytes} bytes)"
                ),
            },
            {
                "action": auto_event,
                "actor_id": "system",
                "actor_email": "rekognition@system",
                "timestamp": now,
                "details": decision.decision_reason,
            },
        ]

        record: dict[str, Any] = {
            "image_id": image_id,
            "user_id": user["user_id"],
            "username": user.get("username", user["email"]),
            "filename": validated.sanitized_filename,
            "s3_key": s3_key,
            "content_type": validated.content_type,
            "size_bytes": validated.size_bytes,
            "width": width,
            "height": height,
            "labels": [lbl.to_dict() for lbl in decision.labels],
            "max_confidence": decision.max_confidence,
            "status": decision.status,
            "decision_reason": decision.decision_reason,
            "explanation": decision.explanation,
            "tags": [],
            "history": history,
            "uploaded_at": now,
            "updated_at": now,
            "reviewed_by": None,
        }
        images_repo.create(record)

        audit_repo.log_event(
            event="upload",
            actor_id=user["user_id"],
            actor_email=user["email"],
            target_id=image_id,
            details={"filename": validated.sanitized_filename, "size_bytes": validated.size_bytes},
        )
        audit_repo.log_event(
            event=auto_event,
            actor_id="system",
            actor_email="rekognition@system",
            target_id=image_id,
            details={"status": decision.status, "max_confidence": decision.max_confidence},
        )

        n_upload = notifications_repo.create(
            user_id=user["user_id"],
            kind="upload_success",
            title="Upload Success",
            message=f"'{validated.sanitized_filename}' uploaded safely.",
            image_id=image_id,
        )
        n_mod = notifications_repo.create(
            user_id=user["user_id"],
            kind="moderation_complete",
            title="Moderation Complete",
            message=f"'{validated.sanitized_filename}' classified as {decision.status}.",
            image_id=image_id,
        )

        email_service.send_moderation_notice(
            recipient_email=user["email"],
            filename=validated.sanitized_filename,
            status=decision.status,
            reason=decision.decision_reason,
            email_enabled_for_user=bool(user.get("email_notifications", True)),
        )

        await ws_manager.push_notification(user["user_id"], n_upload)
        await ws_manager.push_notification(user["user_id"], n_mod)
        any_succeeded = True

        results.append(
            UploadFileResult(
                filename=validated.sanitized_filename,
                ok=True,
                image=serialize_image(record, storage),
            )
        )

    if any_succeeded:
        await ws_manager.broadcast_refresh(user["user_id"], reason="upload")

    return results
