"""Pure moderation decision engine shared by the API and optional S3 Lambda."""

from dataclasses import dataclass
from typing import Any, Literal

ModerationStatus = Literal["approved", "pending", "rejected"]

REJECT_THRESHOLD = 90.0
MANUAL_REVIEW_MIN = 70.0


@dataclass(frozen=True)
class ModerationLabel:
    name: str
    parent: str
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "parent": self.parent,
            "confidence": round(float(self.confidence), 2),
        }


@dataclass(frozen=True)
class ModerationDecision:
    status: ModerationStatus
    max_confidence: float
    decision_reason: str
    explanation: str
    labels: list[ModerationLabel]


def normalize_rekognition_labels(raw_labels: list[dict[str, Any]]) -> list[ModerationLabel]:
    """Convert Rekognition ModerationLabels payload into normalized domain objects."""
    normalized: list[ModerationLabel] = []
    for item in raw_labels:
        name = str(item.get("Name") or item.get("name") or "").strip()
        if not name:
            continue
        parent = str(item.get("ParentName") or item.get("parent") or "").strip()
        confidence = float(item.get("Confidence") or item.get("confidence") or 0.0)
        normalized.append(
            ModerationLabel(
                name=name,
                parent=parent,
                confidence=round(confidence, 2),
            )
        )
    normalized.sort(key=lambda lbl: lbl.confidence, reverse=True)
    return normalized


def evaluate_moderation_labels(raw_labels: list[dict[str, Any]]) -> ModerationDecision:
    """
    Classify an image from Rekognition labels:
    - max_confidence > 90        -> rejected
    - 70 <= max_confidence <= 90 -> pending (manual review)
    - < 70 or no labels          -> approved
    """
    labels = normalize_rekognition_labels(raw_labels)
    if not labels:
        return ModerationDecision(
            status="approved",
            max_confidence=0.0,
            decision_reason="No moderation labels detected",
            explanation=(
                "Amazon Rekognition detected no unsafe content labels above the "
                "configured confidence threshold, so this image was automatically approved."
            ),
            labels=[],
        )

    max_conf = round(max(lbl.confidence for lbl in labels), 2)
    top_summary = ", ".join(f"{lbl.name} ({lbl.confidence:.2f}%)" for lbl in labels[:3])

    if max_conf > REJECT_THRESHOLD:
        return ModerationDecision(
            status="rejected",
            max_confidence=max_conf,
            decision_reason=f"High-confidence unsafe content ({max_conf:.2f}% > 90%)",
            explanation=(
                f"Automatically rejected because peak moderation confidence "
                f"({max_conf:.2f}%) exceeded the 90% rejection threshold. "
                f"Top signals: {top_summary}."
            ),
            labels=labels,
        )

    if max_conf >= MANUAL_REVIEW_MIN:
        return ModerationDecision(
            status="pending",
            max_confidence=max_conf,
            decision_reason=f"Moderate-confidence content requires manual review ({max_conf:.2f}%)",
            explanation=(
                f"Queued for human moderation because peak confidence ({max_conf:.2f}%) "
                f"fell within the 70%-90% manual review band. Top signals: {top_summary}."
            ),
            labels=labels,
        )

    return ModerationDecision(
        status="approved",
        max_confidence=max_conf,
        decision_reason=f"Low-confidence signals below review threshold ({max_conf:.2f}% < 70%)",
        explanation=(
            f"Automatically approved because all detected signals remained below the "
            f"70% manual review threshold (peak {max_conf:.2f}%). Top signals: {top_summary}."
        ),
        labels=labels,
    )


def moderation_unavailable_decision(error_detail: str = "") -> ModerationDecision:
    """Fail safe on Rekognition outages/throttling: never auto-approve on error."""
    suffix = f" ({error_detail})" if error_detail else ""
    return ModerationDecision(
        status="pending",
        max_confidence=0.0,
        decision_reason="moderation service unavailable",
        explanation=(
            "Automated moderation could not complete because the moderation service was "
            f"unavailable{suffix}. Held in Manual Review for moderator inspection."
        ),
        labels=[],
    )
