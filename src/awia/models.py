"""Transparent linear baselines for the first mechanism-revision benchmark."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from .synthetic import Sample


@dataclass(frozen=True)
class Fit:
    parent: str
    intercept: float
    slope: float
    rss: float
    bic: float
    n: int

    def predict(self, sample: Sample) -> float:
        value = getattr(sample, self.parent.lower())
        return self.intercept + self.slope * value


def fit_single_parent(samples: Iterable[Sample], parent: str) -> Fit:
    """Fit C = intercept + slope * parent by ordinary least squares."""
    data = list(samples)
    if parent not in {"A", "B"}:
        raise ValueError("parent must be 'A' or 'B'")
    if len(data) < 3:
        raise ValueError("At least three samples are required")

    xs = [getattr(s, parent.lower()) for s in data]
    ys = [s.c for s in data]
    x_bar = sum(xs) / len(xs)
    y_bar = sum(ys) / len(ys)
    denom = sum((x - x_bar) ** 2 for x in xs)

    if denom <= 1e-12:
        slope = 0.0
    else:
        slope = sum((x - x_bar) * (y - y_bar) for x, y in zip(xs, ys)) / denom
    intercept = y_bar - slope * x_bar
    rss = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
    rss = max(rss, 1e-12)
    n = len(data)
    # Two regression parameters plus one residual-variance parameter.
    bic = n * math.log(rss / n) + 3 * math.log(n)
    return Fit(parent, intercept, slope, rss, bic, n)


class ParameterOnlyModel:
    """Can adapt coefficients but is restricted to the original parent B."""

    def __init__(self, window: int = 100) -> None:
        self.window = window
        self.history: list[Sample] = []
        self.fit: Fit | None = None

    def update(self, sample: Sample) -> None:
        self.history.append(sample)
        self.history = self.history[-self.window :]
        if len(self.history) >= 3:
            self.fit = fit_single_parent(self.history, "B")

    def predict(self, sample: Sample) -> float:
        if self.fit is None:
            return 0.0
        return self.fit.predict(sample)


class MechanismRevisionModel:
    """Selects between two explicit candidate parent structures using BIC.

    This is intentionally a tiny, known-variable candidate set. It does not
    discover latent variables, arbitrary graph structures, or new functions.
    """

    def __init__(self, window: int = 100) -> None:
        self.window = window
        self.history: list[Sample] = []
        self.fit: Fit | None = None
        self.revision_count = 0
        self.selected_parent: str | None = None

    def update(self, sample: Sample) -> None:
        self.history.append(sample)
        self.history = self.history[-self.window :]
        if len(self.history) < 6:
            return

        candidates = [
            fit_single_parent(self.history, "A"),
            fit_single_parent(self.history, "B"),
        ]
        selected = min(candidates, key=lambda fit: fit.bic)

        if selected.parent != self.selected_parent:
            if self.selected_parent is not None:
                self.revision_count += 1
            self.selected_parent = selected.parent
        self.fit = selected

    def predict(self, sample: Sample) -> float:
        if self.fit is None:
            return 0.0
        return self.fit.predict(sample)


def mean_squared_error(predictions: list[float], targets: list[float]) -> float:
    if len(predictions) != len(targets) or not targets:
        raise ValueError("predictions and targets must have equal non-zero length")
    return sum((p - y) ** 2 for p, y in zip(predictions, targets)) / len(targets)
