"""Online comparison of parent-set and function-family hypotheses.

The learner searches only the explicitly supplied observed parents and
function families. Consensus fields summarize the near-optimal predictive
candidate set; they are not causal identification claims.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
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


CoverageStatus = Literal["misspecified", "not_detected", "inconclusive"]


@dataclass(frozen=True)
class FunctionCoverageAudit:
    """Held-out test of whether an omitted higher-order function improves prediction."""

    parent: Parent
    baseline_degree: int
    probe_degree: int
    train_size: int
    validation_size: int
    baseline_validation_mse: float
    probe_validation_mse: float
    relative_improvement: float
    relative_improvement_ci_low: float
    relative_improvement_ci_high: float
    status: CoverageStatus


def _fit_standardized_polynomial(
    samples: Sequence[Sample], parent: Parent, degree: int
) -> tuple[float, float, tuple[float, ...]] | None:
    xs = [float(getattr(sample, parent.lower())) for sample in samples]
    ys = [float(sample.c) for sample in samples]
    mean_x = sum(xs) / len(xs)
    scale_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs) / len(xs))
    if scale_x < 1e-10:
        return None
    design = [
        [((x - mean_x) / scale_x) ** power for power in range(degree + 1)]
        for x in xs
    ]
    size = degree + 1
    xtx = [
        [sum(row[i] * row[j] for row in design) for j in range(size)]
        for i in range(size)
    ]
    xty = [sum(row[i] * y for row, y in zip(design, ys)) for i in range(size)]
    coefficients = _solve(xtx, xty)
    if coefficients is None:
        return None
    return mean_x, scale_x, tuple(coefficients)


def _predict_standardized_polynomial(
    sample: Sample, parent: Parent, fit: tuple[float, float, tuple[float, ...]]
) -> float:
    mean_x, scale_x, coefficients = fit
    x = (float(getattr(sample, parent.lower())) - mean_x) / scale_x
    return sum(coef * x**power for power, coef in enumerate(coefficients))


def audit_polynomial_candidate_coverage(
    samples: Sequence[Sample],
    parent: Parent,
    *,
    baseline_degree: int = 2,
    probe_degree: int = 3,
    train_fraction: float = 0.7,
    minimum_relative_improvement: float = 0.10,
    bootstrap_samples: int = 500,
    seed: int = 0,
) -> FunctionCoverageAudit:
    """Compare declared and diagnostic polynomial families on held-out samples.

    The chronological prefix fits both models. The suffix is reserved for
    paired loss comparison. A bootstrap lower confidence bound above the
    practical-improvement threshold flags the declared family as misspecified
    for this probe. A negative result only says this probe was not detected.
    """
    if parent not in {"A", "B"}:
        raise ValueError("parent must be A or B")
    if baseline_degree < 1 or probe_degree <= baseline_degree:
        raise ValueError("probe_degree must be greater than baseline_degree >= 1")
    if not 0.5 <= train_fraction <= 0.9:
        raise ValueError("train_fraction must be between 0.5 and 0.9")
    if not 0.0 <= minimum_relative_improvement < 1.0:
        raise ValueError("minimum_relative_improvement must be in [0, 1)")
    if bootstrap_samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")

    data = list(samples)
    train_size = int(len(data) * train_fraction)
    validation_size = len(data) - train_size
    required_train = max(4 * (probe_degree + 1), 20)
    if train_size < required_train or validation_size < 12:
        raise ValueError(
            f"need at least {required_train} training and 12 validation samples"
        )
    train, validation = data[:train_size], data[train_size:]
    baseline_fit = _fit_standardized_polynomial(train, parent, baseline_degree)
    probe_fit = _fit_standardized_polynomial(train, parent, probe_degree)
    if baseline_fit is None or probe_fit is None:
        raise ValueError("polynomial design matrix is singular")

    baseline_losses: list[float] = []
    probe_losses: list[float] = []
    for sample in validation:
        base_error = sample.c - _predict_standardized_polynomial(sample, parent, baseline_fit)
        probe_error = sample.c - _predict_standardized_polynomial(sample, parent, probe_fit)
        baseline_losses.append(base_error * base_error)
        probe_losses.append(probe_error * probe_error)

    baseline_mse = sum(baseline_losses) / validation_size
    probe_mse = sum(probe_losses) / validation_size
    relative_improvement = (
        baseline_mse - probe_mse
    ) / max(baseline_mse, 1e-12)
    paired_improvements = [
        base - probe for base, probe in zip(baseline_losses, probe_losses)
    ]

    rng = random.Random(seed)
    bootstrap_relative: list[float] = []
    for _ in range(bootstrap_samples):
        indices = [rng.randrange(validation_size) for _ in range(validation_size)]
        mean_base = sum(baseline_losses[i] for i in indices) / validation_size
        mean_gain = sum(paired_improvements[i] for i in indices) / validation_size
        bootstrap_relative.append(mean_gain / max(mean_base, 1e-12))
    bootstrap_relative.sort()
    ci_low = bootstrap_relative[max(0, int(0.025 * bootstrap_samples))]
    ci_high = bootstrap_relative[min(bootstrap_samples - 1, int(0.975 * bootstrap_samples))]

    if ci_low > minimum_relative_improvement:
        status: CoverageStatus = "misspecified"
    elif ci_high < minimum_relative_improvement:
        status = "not_detected"
    else:
        status = "inconclusive"

    return FunctionCoverageAudit(
        parent=parent,
        baseline_degree=baseline_degree,
        probe_degree=probe_degree,
        train_size=train_size,
        validation_size=validation_size,
        baseline_validation_mse=baseline_mse,
        probe_validation_mse=probe_mse,
        relative_improvement=relative_improvement,
        relative_improvement_ci_low=ci_low,
        relative_improvement_ci_high=ci_high,
        status=status,
    )
