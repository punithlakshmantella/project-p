"""Unit tests for the pure moderation decision engine and boundary values."""

import pytest

from app.core.decision import evaluate_moderation_labels, moderation_unavailable_decision


@pytest.mark.parametrize(
    ("confidence", "expected_status"),
    [
        (0.0, "approved"),
        (50.0, "approved"),
        (69.99, "approved"),
        (70.0, "pending"),
        (80.5, "pending"),
        (90.0, "pending"),
        (90.01, "rejected"),
        (100.0, "rejected"),
    ],
)
def test_decision_boundaries(confidence: float, expected_status: str) -> None:
    raw = [{"Name": "Suggestive", "ParentName": "Explicit", "Confidence": confidence}]
    decision = evaluate_moderation_labels(raw)
    assert decision.status == expected_status
    assert decision.max_confidence == round(confidence, 2)
    assert len(decision.labels) == 1
    assert decision.labels[0].name == "Suggestive"
    assert decision.labels[0].parent == "Explicit"
    assert decision.explanation


def test_decision_empty_labels_approved() -> None:
    decision = evaluate_moderation_labels([])
    assert decision.status == "approved"
    assert decision.max_confidence == 0.0
    assert decision.labels == []
    assert "approved" in decision.explanation.lower()


def test_decision_uses_highest_confidence_across_labels() -> None:
    raw = [
        {"Name": "Mild Signal", "ParentName": "", "Confidence": 55.0},
        {"Name": "Violence", "ParentName": "Graphic", "Confidence": 91.5},
        {"Name": "Weapon", "ParentName": "Violence", "Confidence": 75.0},
    ]
    decision = evaluate_moderation_labels(raw)
    assert decision.status == "rejected"
    assert decision.max_confidence == 91.5
    assert [lbl.name for lbl in decision.labels] == ["Violence", "Weapon", "Mild Signal"]


def test_decision_fail_safe_on_service_unavailable() -> None:
    decision = moderation_unavailable_decision("ThrottlingException")
    assert decision.status == "pending"
    assert decision.decision_reason == "moderation service unavailable"
    assert decision.max_confidence == 0.0
    assert "ThrottlingException" in decision.explanation
