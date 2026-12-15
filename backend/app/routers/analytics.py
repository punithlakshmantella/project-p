"""Dashboard summary and analytics chart endpoints."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request

from app.schemas import AnalyticsResponse, DashboardStatsResponse
from app.security import get_current_user
from app.services.upload_service import serialize_image

router = APIRouter(tags=["analytics"])


def _scoped_images(request: Request, user: dict[str, Any]) -> list[dict[str, Any]]:
    repo = request.app.state.images_repo
    if user.get("role") in {"moderator", "admin"}:
        return repo.list_all()
    return repo.list_by_user(user["user_id"])


@router.get("/dashboard", response_model=DashboardStatsResponse)
def get_dashboard(
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> DashboardStatsResponse:
    items = _scoped_images(request, current_user)
    total = len(items)
    approved = sum(1 for i in items if i.get("status") == "approved")
    rejected = sum(1 for i in items if i.get("status") == "rejected")
    pending = sum(1 for i in items if i.get("status") == "pending")

    confs = [float(i.get("max_confidence", 0.0)) for i in items]
    conf_avg = round(sum(confs) / len(confs), 2) if confs else 0.0
    conf_min = round(min(confs), 2) if confs else 0.0
    conf_max = round(max(confs), 2) if confs else 0.0

    today = datetime.now(UTC).date()
    day_map: dict[str, dict[str, Any]] = {}
    for offset in range(6, -1, -1):
        d_str = (today - timedelta(days=offset)).isoformat()
        day_map[d_str] = {"date": d_str, "total": 0, "approved": 0, "rejected": 0, "pending": 0}

    for item in items:
        day_key = str(item.get("uploaded_at", ""))[:10]
        if day_key in day_map:
            day_map[day_key]["total"] += 1
            st = item.get("status")
            if st in {"approved", "rejected", "pending"}:
                day_map[day_key][st] += 1

    storage = request.app.state.storage_service
    recent = [serialize_image(i, storage) for i in items[:5]]

    return DashboardStatsResponse(
        total=total,
        approved=approved,
        rejected=rejected,
        pending=pending,
        confidence_avg=conf_avg,
        confidence_min=conf_min,
        confidence_max=conf_max,
        seven_day_trend=list(day_map.values()),
        recent_images=recent,
    )


@router.get("/analytics", response_model=AnalyticsResponse)
def get_analytics(
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> AnalyticsResponse:
    items = _scoped_images(request, current_user)

    today = datetime.now(UTC).date()
    daily: dict[str, int] = {(today - timedelta(days=o)).isoformat(): 0 for o in range(13, -1, -1)}
    label_counts: Counter[str] = Counter()
    buckets = {"0-20": 0, "20-40": 0, "40-60": 0, "60-70": 0, "70-90": 0, "90-100": 0}
    status_breakdown = {"approved": 0, "rejected": 0, "pending": 0}

    for item in items:
        st = item.get("status", "pending")
        if st in status_breakdown:
            status_breakdown[st] += 1

        day_key = str(item.get("uploaded_at", ""))[:10]
        if day_key in daily:
            daily[day_key] += 1

        for lbl in item.get("labels", []):
            name = str(lbl.get("name", "")).strip()
            if name:
                label_counts[name] += 1

        conf = float(item.get("max_confidence", 0.0))
        if conf < 20:
            buckets["0-20"] += 1
        elif conf < 40:
            buckets["20-40"] += 1
        elif conf < 60:
            buckets["40-60"] += 1
        elif conf < 70:
            buckets["60-70"] += 1
        elif conf <= 90:
            buckets["70-90"] += 1
        else:
            buckets["90-100"] += 1

    return AnalyticsResponse(
        daily_uploads=[{"date": k, "count": v} for k, v in daily.items()],
        status_breakdown=status_breakdown,
        top_labels=[
            {"label": name, "count": count} for name, count in label_counts.most_common(10)
        ],
        confidence_histogram=[{"range": k, "count": v} for k, v in buckets.items()],
    )
