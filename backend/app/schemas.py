"""Pydantic v2 request and response schemas."""

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["user", "moderator", "admin"]
StatusType = Literal["approved", "pending", "rejected"]


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class ProfileUpdateRequest(BaseModel):
    username: str | None = Field(default=None, min_length=2, max_length=50)
    email_notifications: bool | None = None


class RoleUpdateRequest(BaseModel):
    role: RoleType


class UserOut(BaseModel):
    user_id: str
    email: str
    username: str
    role: RoleType
    email_notifications: bool = True
    created_at: str
    updated_at: str | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ModerationLabelOut(BaseModel):
    name: str
    parent: str = ""
    confidence: float


class HistoryEntryOut(BaseModel):
    action: str
    actor_id: str
    actor_email: str
    timestamp: str
    details: str = ""


class ImageOut(BaseModel):
    image_id: str
    user_id: str
    username: str
    filename: str
    image_url: str
    content_type: str
    size_bytes: int
    width: int
    height: int
    labels: list[ModerationLabelOut]
    max_confidence: float
    status: StatusType
    decision_reason: str
    explanation: str
    tags: list[str]
    history: list[HistoryEntryOut]
    uploaded_at: str
    updated_at: str
    reviewed_by: str | None = None


class UploadFileResult(BaseModel):
    filename: str
    ok: bool
    error: str | None = None
    image: ImageOut | None = None


class UploadResponse(BaseModel):
    total: int
    succeeded: int
    failed: int
    results: list[UploadFileResult]


class ImageListResponse(BaseModel):
    items: list[ImageOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class ReviewActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class BulkReviewRequest(BaseModel):
    image_ids: list[str] = Field(min_length=1, max_length=100)
    action: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=500)


class TagsUpdateRequest(BaseModel):
    tags: list[str] = Field(default_factory=list, max_length=20)


class MarkNotificationsReadRequest(BaseModel):
    notification_ids: list[str] | None = None


class DashboardStatsResponse(BaseModel):
    total: int
    approved: int
    rejected: int
    pending: int
    confidence_avg: float
    confidence_min: float
    confidence_max: float
    seven_day_trend: list[dict[str, Any]]
    recent_images: list[ImageOut]


class AnalyticsResponse(BaseModel):
    daily_uploads: list[dict[str, Any]]
    status_breakdown: dict[str, int]
    top_labels: list[dict[str, Any]]
    confidence_histogram: list[dict[str, Any]]
