"""Image moderation service orchestrating Amazon Rekognition and MODERATION_MOCK mode."""

import logging
from typing import Any

from app.config import Settings
from app.core.decision import (
    ModerationDecision,
    evaluate_moderation_labels,
    moderation_unavailable_decision,
)
from app.core.image_prep import prepare_for_rekognition

logger = logging.getLogger("app.moderation")


def _mock_rekognition_labels(filename: str) -> list[dict[str, Any]]:
    """
    Deterministic mock mode driven by filename keywords so local demos and tests
    can reliably exercise rejected / pending / approved / outage branches.
    """
    lower = filename.lower()
    if any(k in lower for k in ("error", "unavailable", "throttle")):
        raise RuntimeError("Simulated Rekognition outage")
    if any(k in lower for k in ("reject", "unsafe", "explicit", "nsfw", "violence", "weapon")):
        return [
            {"Name": "Explicit Content", "ParentName": "Explicit", "Confidence": 95.4},
            {"Name": "Suggestive", "ParentName": "Explicit", "Confidence": 82.1},
        ]
    if any(k in lower for k in ("pending", "review", "manual", "suggestive", "borderline")):
        return [
            {"Name": "Suggestive", "ParentName": "Revealing Clothes", "Confidence": 78.2},
        ]
    if "lowconf" in lower:
        return [
            {"Name": "Swimwear", "ParentName": "Suggestive", "Confidence": 54.0},
        ]
    return []


class ModerationService:
    def __init__(self, rekognition_client: Any, settings: Settings) -> None:
        self._rekognition = rekognition_client
        self._settings = settings

    def moderate(
        self, *, image_bytes: bytes, content_type: str, filename: str
    ) -> tuple[ModerationDecision, int, int]:
        """Prepare bytes, call Rekognition (or mock), and return (decision, width, height)."""
        rek_bytes, width, height = prepare_for_rekognition(image_bytes, content_type)
        try:
            if self._settings.moderation_mock:
                raw_labels = _mock_rekognition_labels(filename)
            else:
                response = self._rekognition.detect_moderation_labels(
                    Image={"Bytes": rek_bytes},
                    MinConfidence=float(self._settings.rekognition_min_confidence),
                )
                raw_labels = response.get("ModerationLabels", [])
            return evaluate_moderation_labels(raw_labels), width, height
        except Exception as exc:
            logger.warning(
                "Rekognition call failed; failing safe to manual review",
                extra={"fields": {"filename": filename, "error": str(exc)}},
            )
            return moderation_unavailable_decision(str(exc)), width, height
