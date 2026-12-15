"""Image upload, search, moderation review, tagging, deletion, and PDF report endpoints."""

import math
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response

from app.schemas import (
    BulkReviewRequest,
    ImageListResponse,
    ImageOut,
    ReviewActionRequest,
    TagsUpdateRequest,
    UploadResponse,
)
from app.security import get_current_user, require_roles
from app.services.pdf_service import generate_image_report_pdf
from app.services.review_service import apply_review_decision, matches_image_filters
from app.services.upload_service import process_upload_batch, serialize_image

router = APIRouter(tags=["images"])


def _is_staff(user: dict[str, Any]) -> bool:
    return user.get("role") in {"moderator", "admin"}


def _get_image_or_404(request: Request, image_id: str, user: dict[str, Any]) -> dict[str, Any]:
    item = request.app.state.images_repo.get_by_id(image_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
    # Return 404 (not 403) when non-staff tries to access another user's image
    if not _is_staff(user) and item.get("user_id") != user["user_id"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
    return item


@router.post("/upload", response_model=UploadResponse)
async def upload_images(
    request: Request,
    files: list[UploadFile] = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UploadResponse:
    settings = request.app.state.settings
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided.")
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {settings.max_files_per_upload} files allowed per upload request.",
        )

    results = await process_upload_batch(
        files=files,
        user=current_user,
        settings=settings,
        storage=request.app.state.storage_service,
        moderation=request.app.state.moderation_service,
        images_repo=request.app.state.images_repo,
        audit_repo=request.app.state.audit_repo,
        notifications_repo=request.app.state.notifications_repo,
        email_service=request.app.state.email_service,
        ws_manager=request.app.state.ws_manager,
    )
    succeeded = sum(1 for r in results if r.ok)
    failed = len(results) - succeeded
    if len(results) == 1 and failed == 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=results[0].error or "Invalid upload.",
        )
    return UploadResponse(total=len(results), succeeded=succeeded, failed=failed, results=results)


@router.get("/images", response_model=ImageListResponse)
def list_images(
    request: Request,
    q: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    user: str | None = None,
    label: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ImageListResponse:
    repo = request.app.state.images_repo
    if not _is_staff(current_user):
        raw_items = repo.list_by_user(current_user["user_id"])
    elif status_filter and not user:
        raw_items = repo.list_by_status(status_filter)
    else:
        raw_items = repo.list_all()

    filtered = [
        item
        for item in raw_items
        if matches_image_filters(
            item,
            q=q,
            status_filter=status_filter,
            user_filter=user,
            label_filter=label,
            date_from=date_from,
            date_to=date_to,
        )
    ]

    total = len(filtered)
    total_pages = max(1, math.ceil(total / page_size)) if total else 1
    start = (page - 1) * page_size
    page_items = filtered[start : start + page_size]
    storage = request.app.state.storage_service
    return ImageListResponse(
        items=[serialize_image(i, storage) for i in page_items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/image/{image_id}", response_model=ImageOut)
def get_image(
    image_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ImageOut:
    item = _get_image_or_404(request, image_id, current_user)
    return serialize_image(item, request.app.state.storage_service)


@router.put("/approve/{image_id}", response_model=ImageOut)
async def approve_image(
    image_id: str,
    request: Request,
    payload: ReviewActionRequest | None = None,
    reviewer: dict[str, Any] = Depends(require_roles("moderator", "admin")),
) -> ImageOut:
    updated = await apply_review_decision(
        request=request,
        image_id=image_id,
        new_status="approved",
        reason=payload.reason if payload else None,
        reviewer=reviewer,
    )
    return serialize_image(updated, request.app.state.storage_service)


@router.put("/reject/{image_id}", response_model=ImageOut)
async def reject_image(
    image_id: str,
    request: Request,
    payload: ReviewActionRequest | None = None,
    reviewer: dict[str, Any] = Depends(require_roles("moderator", "admin")),
) -> ImageOut:
    updated = await apply_review_decision(
        request=request,
        image_id=image_id,
        new_status="rejected",
        reason=payload.reason if payload else None,
        reviewer=reviewer,
    )
    return serialize_image(updated, request.app.state.storage_service)


@router.put("/bulk")
async def bulk_review(
    payload: BulkReviewRequest,
    request: Request,
    reviewer: dict[str, Any] = Depends(require_roles("moderator", "admin")),
) -> dict[str, Any]:
    target_status = "approved" if payload.action == "approve" else "rejected"
    updated_ids: list[str] = []
    missing_ids: list[str] = []

    for img_id in payload.image_ids:
        if not request.app.state.images_repo.get_by_id(img_id):
            missing_ids.append(img_id)
            continue
        await apply_review_decision(
            request=request,
            image_id=img_id,
            new_status=target_status,
            reason=payload.reason,
            reviewer=reviewer,
        )
        updated_ids.append(img_id)

    return {"updated": len(updated_ids), "updated_ids": updated_ids, "missing_ids": missing_ids}


@router.delete("/image/{image_id}")
async def delete_image(
    image_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    item = request.app.state.images_repo.get_by_id(image_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    is_owner = item.get("user_id") == current_user["user_id"]
    role = current_user.get("role")
    if not is_owner:
        if role == "user":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
        if role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only admins or the image owner can delete images.",
            )

    request.app.state.storage_service.delete_image(item["s3_key"])
    request.app.state.images_repo.delete(image_id)
    request.app.state.audit_repo.log_event(
        event="delete",
        actor_id=current_user["user_id"],
        actor_email=current_user["email"],
        target_id=image_id,
        details={"filename": item["filename"]},
    )
    await request.app.state.ws_manager.broadcast_refresh(item["user_id"], reason="delete")
    return {"deleted": image_id}


@router.put("/image/{image_id}/tags", response_model=ImageOut)
def update_tags(
    image_id: str,
    payload: TagsUpdateRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> ImageOut:
    item = _get_image_or_404(request, image_id, current_user)
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in payload.tags:
        tag = raw.strip()[:32]
        key = tag.lower()
        if tag and key not in seen:
            seen.add(key)
            cleaned.append(tag)

    now = datetime.now(UTC).isoformat()
    history = list(item.get("history", []))
    history.append(
        {
            "action": "tags_updated",
            "actor_id": current_user["user_id"],
            "actor_email": current_user["email"],
            "timestamp": now,
            "details": f"Tags set to: {', '.join(cleaned) or 'none'}",
        }
    )
    updated = request.app.state.images_repo.update_tags(
        image_id, tags=cleaned, history=history, updated_at=now
    )
    return serialize_image(updated or item, request.app.state.storage_service)


@router.get("/image/{image_id}/report")
def download_image_report(
    image_id: str,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    item = _get_image_or_404(request, image_id, current_user)
    pdf_bytes = generate_image_report_pdf(item)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="moderation-report-{image_id}.pdf"'},
    )
