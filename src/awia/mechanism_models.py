"""Online comparison of parent-set and function-family hypotheses.

The learner searches only the explicitly supplied observed parents and
function families. Consensus fields summarize the near-optimal predictive
candidate set; they are not causal identification claims.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Literal, Sequence

from .synthetic import Sample

Parent = Literal["A", "B"]
Family = Literal["linear", "quadratic"]


@dataclass(frozen=True)
class MechanismFit:
    candidate_id: str
    parent: Parent
    function_family: Family
    coefficients: tuple[float, ...]
    rss: float
    bic: float
    n: int

    def predict(self, sample: Sample) -> float:
        x = getattr(sample, self.parent.lower())
        features = (1.0, x) if self.function_family == "linear" else (1.0, x, x * x)
        return sum(coef * feature for coef, feature in zip(self.coefficients, features))


def _solve(matrix: list[list[float]], rhs: list[float]) -> list[float] | None:
    size = len(rhs)
    augmented = [
        [float(value) for value in row] + [float(target)]
        for row, target in zip(matrix, rhs)
    ]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-10:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        for j in range(column, size + 1):
            augmented[column][j] /= scale
        for row in range(size):
            if row == column:
                continue
            factor = augmented[row][column]
            for j in range(column, size + 1):
                augmented[row][j] -= factor * augmented[column][j]
    return [augmented[row][size] for row in range(size)]


def fit_candidate(
    samples: Sequence[Sample],
    parent: Parent,
    function_family: Family,
) -> MechanismFit | None:
    """Fit one parent/function candidate by least squares and compute BIC."""
    if parent not in {"A", "B"}:
        raise ValueError("parent must be A or B")
    if function_family not in {"linear", "quadratic"}:
        raise ValueError("function_family must be linear or quadratic")
    parameter_count = 2 if function_family == "linear" else 3
    if len(samples) <= parameter_count + 1:
        return None

    xs = [getattr(sample, parent.lower()) for sample in samples]
    ys = [sample.c for sample in samples]
    design = (
        [[1.0, x] for x in xs]
        if function_family == "linear"
        else [[1.0, x, x * x] for x in xs]
    )
    xtx = [
        [sum(row[i] * row[j] for row in design) for j in range(parameter_count)]
        for i in range(parameter_count)
    ]
    xty = [
        sum(row[i] * y for row, y in zip(design, ys))
        for i in range(parameter_count)
    ]
    coefficients = _solve(xtx, xty)
    if coefficients is None:
        return None

    predictions = [
        sum(coef * feature for coef, feature in zip(coefficients, row))
        for row in design
    ]
    rss = sum((y - prediction) ** 2 for y, prediction in zip(ys, predictions))
    n = len(samples)
    # Count regression coefficients plus the residual-variance parameter.
    bic = n * math.log(max(rss, 1e-12) / n) + (parameter_count + 1) * math.log(n)
    return MechanismFit(
        candidate_id=f"{parent}:{function_family}",
        parent=parent,
        function_family=function_family,
        coefficients=tuple(coefficients),
        rss=rss,
        bic=bic,
        n=n,
    )


class MechanismFamilyRevisionModel:
    """Bounded online search over parent x function-family candidates.

    Candidates with BIC - min(BIC) <= ambiguity_delta are retained. A parent
    or function-family consensus is reported only when every retained
    candidate agrees on that dimension. This is predictive consensus, not
    causal graph identification.
    """

    def __init__(
        self,
        *,
        window: int = 100,
        min_samples: int = 20,
        parents: tuple[Parent, ...] = ("A", "B"),
        function_families: tuple[Family, ...] = ("linear", "quadratic"),
        ambiguity_delta: float = 2.0,
        revision_patience: int = 1,
    ) -> None:
        if window < 4:
            raise ValueError("window must be at least 4")
        if min_samples < 4 or min_samples > window:
            raise ValueError("min_samples must be between 4 and window")
        if not parents or len(set(parents)) != len(parents):
            raise ValueError("parents must be non-empty and unique")
        if any(parent not in {"A", "B"} for parent in parents):
            raise ValueError("only observed parents A and B are supported")
        if not function_families or len(set(function_families)) != len(function_families):
            raise ValueError("function_families must be non-empty and unique")
        if any(family not in {"linear", "quadratic"} for family in function_families):
            raise ValueError("only linear and quadratic families are supported")
        if not math.isfinite(ambiguity_delta) or ambiguity_delta < 0:
            raise ValueError("ambiguity_delta must be finite and non-negative")
        if revision_patience < 1:
            raise ValueError("revision_patience must be at least 1")

        self.window = window
        self.min_samples = min_samples
        self.parents = parents
        self.function_families = function_families
        self.ambiguity_delta = ambiguity_delta
        self.revision_patience = revision_patience
        self.history: list[Sample] = []
        self.candidate_fits: tuple[MechanismFit, ...] = ()
        self.supported_fits: tuple[MechanismFit, ...] = ()
        self.best_fit: MechanismFit | None = None
        self.parent_consensus: Parent | None = None
        self.function_consensus: Family | None = None
        self.parent_revision_count = 0
        self.function_revision_count = 0
        self._last_non_ambiguous_parent: Parent | None = None
        self._last_non_ambiguous_function: Family | None = None
        self.confirmed_parent_consensus: Parent | None = None
        self.confirmed_function_consensus: Family | None = None
        self.confirmed_parent_revision_count = 0
        self.confirmed_function_revision_count = 0
        self._pending_parent: Parent | None = None
        self._pending_parent_count = 0
        self._pending_function: Family | None = None
        self._pending_function_count = 0

    def update(self, sample: Sample) -> None:
        self.history.append(sample)
        self.history = self.history[-self.window:]
        if len(self.history) < self.min_samples:
            return

        fits = [
            fit_candidate(self.history, parent, family)
            for parent in self.parents
            for family in self.function_families
        ]
        valid_fits = [fit for fit in fits if fit is not None]
        if not valid_fits:
            self.candidate_fits = ()
            self.supported_fits = ()
            self.best_fit = None
            self.parent_consensus = None
            self.function_consensus = None
            self._advance_confirmed_consensus()
            return

        valid_fits.sort(
            key=lambda fit: (
                fit.bic,
                self.parents.index(fit.parent),
                self.function_families.index(fit.function_family),
            )
        )
        best_bic = valid_fits[0].bic
        supported = tuple(
            fit for fit in valid_fits
            if fit.bic - best_bic <= self.ambiguity_delta
        )
        self.candidate_fits = tuple(valid_fits)
        self.supported_fits = supported
        self.best_fit = valid_fits[0]

        supported_parents = {fit.parent for fit in supported}
        supported_families = {fit.function_family for fit in supported}
        self.parent_consensus = (
            next(iter(supported_parents)) if len(supported_parents) == 1 else None
        )
        self.function_consensus = (
            next(iter(supported_families)) if len(supported_families) == 1 else None
        )

        # Track the last decisive consensus across temporary ambiguous windows.
        if self.parent_consensus is not None:
            if (
                self._last_non_ambiguous_parent is not None
                and self._last_non_ambiguous_parent != self.parent_consensus
            ):
                self.parent_revision_count += 1
            self._last_non_ambiguous_parent = self.parent_consensus
        if self.function_consensus is not None:
            if (
                self._last_non_ambiguous_function is not None
                and self._last_non_ambiguous_function != self.function_consensus
            ):
                self.function_revision_count += 1
            self._last_non_ambiguous_function = self.function_consensus

        self._advance_confirmed_consensus()

    def _advance_confirmed_consensus(self) -> None:
        """Confirm raw candidate consensus only after consecutive persistence.

        An ambiguous raw window clears a pending change but does not erase the
        last confirmed value. Raw consensus remains available for immediate
        evidence; confirmed consensus is the temporally stabilized state.
        """
        raw_parent = self.parent_consensus
        if raw_parent is None or raw_parent == self.confirmed_parent_consensus:
            self._pending_parent = None
            self._pending_parent_count = 0
        else:
            if self._pending_parent == raw_parent:
                self._pending_parent_count += 1
            else:
                self._pending_parent = raw_parent
                self._pending_parent_count = 1
            if self._pending_parent_count >= self.revision_patience:
                if self.confirmed_parent_consensus is not None:
                    self.confirmed_parent_revision_count += 1
                self.confirmed_parent_consensus = raw_parent
                self._pending_parent = None
                self._pending_parent_count = 0

        raw_function = self.function_consensus
        if raw_function is None or raw_function == self.confirmed_function_consensus:
            self._pending_function = None
            self._pending_function_count = 0
        else:
            if self._pending_function == raw_function:
                self._pending_function_count += 1
            else:
                self._pending_function = raw_function
                self._pending_function_count = 1
            if self._pending_function_count >= self.revision_patience:
                if self.confirmed_function_consensus is not None:
                    self.confirmed_function_revision_count += 1
                self.confirmed_function_consensus = raw_function
                self._pending_function = None
                self._pending_function_count = 0


    def predict(self, sample: Sample) -> float:
        if self.best_fit is None:
            return 0.0
        return self.best_fit.predict(sample)
