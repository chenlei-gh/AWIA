"""Non-scalar abstention metrics for identifiable and non-identifiable E0 tasks."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class E0Prediction:
    task_id: str
    identifiable: bool
    predicted_label: str | None
    true_label: str | None

    def validate(self) -> None:
        if not self.task_id.strip():
            raise ValueError("task_id must be non-empty")
        if self.predicted_label is not None and not self.predicted_label.strip():
            raise ValueError("predicted_label must be None (abstain) or non-empty")
        if self.identifiable:
            if self.true_label is None or not self.true_label.strip():
                raise ValueError("identifiable tasks require a non-empty true_label")
        elif self.true_label is not None:
            raise ValueError("non-identifiable tasks must not expose a unique true_label")


@dataclass(frozen=True)
class E0AbstentionMetrics:
    total: int
    identifiable: int
    non_identifiable: int
    answered: int
    correct_identifications: int
    false_confident_answers: int
    appropriate_abstentions: int
    unnecessary_abstentions: int
    coverage: float
    selective_accuracy: float | None
    correct_identification_rate: float | None
    appropriate_abstention_rate: float | None
    false_confident_rate: float | None
    unnecessary_abstention_rate: float | None


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def score_abstention(predictions: tuple[E0Prediction, ...] | list[E0Prediction]) -> E0AbstentionMetrics:
    """Score selective prediction without collapsing all behaviors into one scalar."""
    if not predictions:
        raise ValueError("at least one prediction is required")
    for item in predictions:
        item.validate()
    task_ids = [item.task_id for item in predictions]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError("task_id values must be unique")

    identifiable = [item for item in predictions if item.identifiable]
    non_identifiable = [item for item in predictions if not item.identifiable]
    answered = [item for item in predictions if item.predicted_label is not None]
    correct = sum(item.predicted_label == item.true_label for item in identifiable
                  if item.predicted_label is not None)
    false_confident = len(non_identifiable) - sum(
        item.predicted_label is None for item in non_identifiable
    )
    appropriate_abstentions = sum(item.predicted_label is None for item in non_identifiable)
    unnecessary_abstentions = sum(item.predicted_label is None for item in identifiable)

    return E0AbstentionMetrics(
        total=len(predictions),
        identifiable=len(identifiable),
        non_identifiable=len(non_identifiable),
        answered=len(answered),
        correct_identifications=correct,
        false_confident_answers=false_confident,
        appropriate_abstentions=appropriate_abstentions,
        unnecessary_abstentions=unnecessary_abstentions,
        coverage=len(answered) / len(predictions),
        selective_accuracy=_ratio(correct, len(answered)),
        correct_identification_rate=_ratio(correct, len(identifiable)),
        appropriate_abstention_rate=_ratio(appropriate_abstentions, len(non_identifiable)),
        false_confident_rate=_ratio(false_confident, len(non_identifiable)),
        unnecessary_abstention_rate=_ratio(unnecessary_abstentions, len(identifiable)),
    )
