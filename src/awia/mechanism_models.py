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




def _bootstrap_sample_indices(
    rng: random.Random, sample_count: int, block_size: int = 1
) -> list[int]:
    """Resample validation indices using IID or non-circular moving blocks."""
    if block_size < 1 or block_size > sample_count:
        raise ValueError(
            "bootstrap_block_size must be between 1 and validation sample count"
        )
    if block_size == 1:
        return [rng.randrange(sample_count) for _ in range(sample_count)]
    indices: list[int] = []
    maximum_start = sample_count - block_size
    while len(indices) < sample_count:
        start = rng.randrange(maximum_start + 1)
        indices.extend(range(start, start + block_size))
    return indices[:sample_count]


def audit_polynomial_candidate_coverage(
    samples: Sequence[Sample],
    parent: Parent,
    *,
    baseline_degree: int = 2,
    probe_degree: int = 3,
    train_fraction: float = 0.7,
    minimum_relative_improvement: float = 0.10,
    bootstrap_samples: int = 500,
    confidence_level: float = 0.95,
    seed: int = 0,
    bootstrap_block_size: int = 1,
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
    if not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must be between 0.5 and 1")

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
        indices = _bootstrap_sample_indices(rng, validation_size, bootstrap_block_size)
        mean_base = sum(baseline_losses[i] for i in indices) / validation_size
        mean_gain = sum(paired_improvements[i] for i in indices) / validation_size
        bootstrap_relative.append(mean_gain / max(mean_base, 1e-12))
    bootstrap_relative.sort()
    tail = (1.0 - confidence_level) / 2.0
    ci_low = bootstrap_relative[max(0, int(tail * bootstrap_samples))]
    ci_high = bootstrap_relative[min(bootstrap_samples - 1, int((1.0 - tail) * bootstrap_samples))]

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


@dataclass(frozen=True)
class InteractionCoverageAudit:
    train_size: int
    validation_size: int
    baseline_validation_mse: float
    probe_validation_mse: float
    relative_improvement: float
    relative_improvement_ci_low: float
    relative_improvement_ci_high: float
    status: CoverageStatus


def _fit_matrix(rows: Sequence[Sequence[float]], targets: Sequence[float]) -> tuple[float, ...] | None:
    if not rows or len(rows) != len(targets):
        return None
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ValueError("design rows must have consistent widths")
    xtx = [
        [sum(row[i] * row[j] for row in rows) for j in range(width)]
        for i in range(width)
    ]
    xty = [sum(row[i] * y for row, y in zip(rows, targets)) for i in range(width)]
    solved = _solve(xtx, xty)
    return tuple(solved) if solved is not None else None


def audit_interaction_coverage(
    samples: Sequence[Sample],
    *,
    train_fraction: float = 0.7,
    minimum_relative_improvement: float = 0.10,
    bootstrap_samples: int = 500,
    confidence_level: float = 0.95,
    seed: int = 0,
    bootstrap_block_size: int = 1,
) -> InteractionCoverageAudit:
    """Test whether A*B improves a held-out additive two-variable model.

    The baseline includes quadratic main effects for A and B; the probe adds
    the standardized A*B term. This diagnostic targets interaction omission,
    not general multi-parent causal discovery.
    """
    if not 0.5 <= train_fraction <= 0.9:
        raise ValueError("train_fraction must be between 0.5 and 0.9")
    if not 0.0 <= minimum_relative_improvement < 1.0:
        raise ValueError("minimum_relative_improvement must be in [0, 1)")
    if bootstrap_samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")
    if not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must be between 0.5 and 1")

    data = list(samples)
    train_size = int(len(data) * train_fraction)
    validation_size = len(data) - train_size
    if train_size < 30 or validation_size < 12:
        raise ValueError("need at least 30 training and 12 validation samples")
    train, validation = data[:train_size], data[train_size:]

    mean_a = sum(s.a for s in train) / train_size
    mean_b = sum(s.b for s in train) / train_size
    scale_a = math.sqrt(sum((s.a - mean_a) ** 2 for s in train) / train_size)
    scale_b = math.sqrt(sum((s.b - mean_b) ** 2 for s in train) / train_size)
    if scale_a < 1e-10 or scale_b < 1e-10:
        raise ValueError("interaction design has constant input")

    def row(sample: Sample, include_interaction: bool) -> list[float]:
        a = (sample.a - mean_a) / scale_a
        b = (sample.b - mean_b) / scale_b
        features = [1.0, a, a * a, b, b * b]
        if include_interaction:
            features.append(a * b)
        return features

    targets = [s.c for s in train]
    base_rows = [row(s, False) for s in train]
    probe_rows = [row(s, True) for s in train]
    base_fit = _fit_matrix(base_rows, targets)
    probe_fit = _fit_matrix(probe_rows, targets)
    if base_fit is None or probe_fit is None:
        raise ValueError("interaction design matrix is singular")

    base_losses, probe_losses = [], []
    for sample in validation:
        base_prediction = sum(c * x for c, x in zip(base_fit, row(sample, False)))
        probe_prediction = sum(c * x for c, x in zip(probe_fit, row(sample, True)))
        base_losses.append((sample.c - base_prediction) ** 2)
        probe_losses.append((sample.c - probe_prediction) ** 2)

    base_mse = sum(base_losses) / validation_size
    probe_mse = sum(probe_losses) / validation_size
    relative = (base_mse - probe_mse) / max(base_mse, 1e-12)
    differences = [a - b for a, b in zip(base_losses, probe_losses)]
    rng = random.Random(seed)
    bootstrap = []
    for _ in range(bootstrap_samples):
        indices = _bootstrap_sample_indices(rng, validation_size, bootstrap_block_size)
        base = sum(base_losses[i] for i in indices) / validation_size
        gain = sum(differences[i] for i in indices) / validation_size
        bootstrap.append(gain / max(base, 1e-12))
    bootstrap.sort()
    tail = (1.0 - confidence_level) / 2.0
    low = bootstrap[max(0, int(tail * bootstrap_samples))]
    high = bootstrap[min(bootstrap_samples - 1, int((1.0 - tail) * bootstrap_samples))]
    if low > minimum_relative_improvement:
        status: CoverageStatus = "misspecified"
    elif high < minimum_relative_improvement:
        status = "not_detected"
    else:
        status = "inconclusive"
    return InteractionCoverageAudit(
        train_size, validation_size, base_mse, probe_mse, relative, low, high, status
    )


@dataclass(frozen=True)
class NoiseVarianceAudit:
    train_size: int
    validation_size: int
    constant_variance_validation_nll: float
    varying_variance_validation_nll: float
    nll_improvement: float
    nll_improvement_ci_low: float
    nll_improvement_ci_high: float
    status: CoverageStatus


def audit_heteroscedastic_noise(
    samples: Sequence[Sample],
    parent: Parent,
    *,
    mean_degree: int = 2,
    train_fraction: float = 0.7,
    minimum_nll_improvement: float = 0.02,
    bootstrap_samples: int = 500,
    confidence_level: float = 0.95,
    seed: int = 0,
    bootstrap_block_size: int = 1,
) -> NoiseVarianceAudit:
    """Test constant versus |parent|-dependent Gaussian residual variance.

    The mean function is fitted first on the training prefix. A quadratic
    variance probe in standardized |parent| is fitted to training residuals
    only. Gaussian validation negative log-likelihoods are compared using a
    paired bootstrap. This is a noise-model diagnostic, not a mean-causal test.
    """
    if parent not in {"A", "B"}:
        raise ValueError("parent must be A or B")
    if mean_degree < 1:
        raise ValueError("mean_degree must be positive")
    if not 0.5 <= train_fraction <= 0.9:
        raise ValueError("train_fraction must be between 0.5 and 0.9")
    if minimum_nll_improvement < 0:
        raise ValueError("minimum_nll_improvement must be non-negative")
    if bootstrap_samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")
    if not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must be between 0.5 and 1")

    data = list(samples)
    train_size = int(len(data) * train_fraction)
    validation_size = len(data) - train_size
    if train_size < max(4 * (mean_degree + 1), 20) or validation_size < 12:
        raise ValueError("insufficient training or validation samples")
    train, validation = data[:train_size], data[train_size:]
    mean_fit = _fit_standardized_polynomial(train, parent, mean_degree)
    if mean_fit is None:
        raise ValueError("mean design matrix is singular")

    _, scale_x, _ = mean_fit
    xs_train = [abs((getattr(s, parent.lower()) - mean_fit[0]) / scale_x) for s in train]
    mean_resid = [
        s.c - _predict_standardized_polynomial(s, parent, mean_fit) for s in train
    ]
    squared_resid = [r * r for r in mean_resid]
    constant_variance = max(sum(squared_resid) / train_size, 1e-8)

    # Squared residuals are extremely noisy as a regression target. Under
    # Gaussian errors, E[log(epsilon^2)] = log(sigma^2) - 1.27036.
    # Regress log residual squares, then apply the known Gaussian correction
    # to recover a positive variance estimate. This is more stable than an
    # unconstrained OLS fit directly to squared residuals.
    log_floor = max(constant_variance * 1e-6, 1e-12)
    log_squared_resid = [math.log(value + log_floor) for value in squared_resid]
    variance_rows = [[1.0, x, x * x] for x in xs_train]
    log_variance_fit = _fit_matrix(variance_rows, log_squared_resid)
    if log_variance_fit is None:
        raise ValueError("log-variance design matrix is singular")

    base_nll, probe_nll = [], []
    lower_variance = 0.05 * constant_variance
    upper_variance = 20.0 * constant_variance
    lower_log_variance = math.log(lower_variance)
    upper_log_variance = math.log(upper_variance)
    for sample in validation:
        residual = sample.c - _predict_standardized_polynomial(sample, parent, mean_fit)
        x = abs((getattr(sample, parent.lower()) - mean_fit[0]) / scale_x)
        log_predicted_variance = (
            log_variance_fit[0]
            + log_variance_fit[1] * x
            + log_variance_fit[2] * x * x
            + 1.270362845
        )
        predicted_variance = math.exp(
            min(upper_log_variance, max(lower_log_variance, log_predicted_variance))
        )
        base_nll.append(0.5 * (math.log(2.0 * math.pi * constant_variance) + residual * residual / constant_variance))
        probe_nll.append(0.5 * (math.log(2.0 * math.pi * predicted_variance) + residual * residual / predicted_variance))

    base_mean = sum(base_nll) / validation_size
    probe_mean = sum(probe_nll) / validation_size
    differences = [a - b for a, b in zip(base_nll, probe_nll)]
    improvement = base_mean - probe_mean
    rng = random.Random(seed)
    bootstrap = []
    for _ in range(bootstrap_samples):
        indices = _bootstrap_sample_indices(rng, validation_size, bootstrap_block_size)
        bootstrap.append(sum(differences[i] for i in indices) / validation_size)
    bootstrap.sort()
    tail = (1.0 - confidence_level) / 2.0
    low = bootstrap[max(0, int(tail * bootstrap_samples))]
    high = bootstrap[min(bootstrap_samples - 1, int((1.0 - tail) * bootstrap_samples))]
    if low > minimum_nll_improvement:
        status: CoverageStatus = "misspecified"
    elif high < minimum_nll_improvement:
        status = "not_detected"
    else:
        status = "inconclusive"
    return NoiseVarianceAudit(
        train_size, validation_size, base_mean, probe_mean, improvement, low, high, status
    )


@dataclass(frozen=True)
class AdditionalParentAudit:
    selected_parent: Parent
    added_parent: Parent
    train_size: int
    validation_size: int
    baseline_validation_mse: float
    probe_validation_mse: float
    relative_improvement: float
    relative_improvement_ci_low: float
    relative_improvement_ci_high: float
    status: CoverageStatus


def audit_additional_parent_coverage(
    samples: Sequence[Sample],
    selected_parent: Parent,
    *,
    baseline_degree: int = 2,
    train_fraction: float = 0.7,
    minimum_relative_improvement: float = 0.10,
    bootstrap_samples: int = 500,
    confidence_level: float = 0.95,
    seed: int = 0,
    bootstrap_block_size: int = 1,
) -> AdditionalParentAudit:
    """Test whether the unselected observed variable adds held-out mean signal.

    Baseline: polynomial function of the model-selected single parent.
    Probe: the same baseline plus a linear term for the other observed parent.
    This targets an omitted direct parent effect, not latent-confounder
    discovery and not a complete multi-parent search.
    """
    if selected_parent not in {"A", "B"}:
        raise ValueError("selected_parent must be A or B")
    if baseline_degree < 1:
        raise ValueError("baseline_degree must be positive")
    if not 0.5 <= train_fraction <= 0.9:
        raise ValueError("train_fraction must be between 0.5 and 0.9")
    if not 0.0 <= minimum_relative_improvement < 1.0:
        raise ValueError("minimum_relative_improvement must be in [0, 1)")
    if bootstrap_samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")
    if not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must be between 0.5 and 1")

    added_parent: Parent = "B" if selected_parent == "A" else "A"
    data = list(samples)
    train_size = int(len(data) * train_fraction)
    validation_size = len(data) - train_size
    if train_size < max(4 * (baseline_degree + 1), 20) or validation_size < 12:
        raise ValueError("insufficient training or validation samples")
    train, validation = data[:train_size], data[train_size:]

    selected_train = [float(getattr(s, selected_parent.lower())) for s in train]
    added_train = [float(getattr(s, added_parent.lower())) for s in train]
    mean_selected = sum(selected_train) / train_size
    scale_selected = math.sqrt(
        sum((x - mean_selected) ** 2 for x in selected_train) / train_size
    )
    mean_added = sum(added_train) / train_size
    scale_added = math.sqrt(
        sum((x - mean_added) ** 2 for x in added_train) / train_size
    )
    if scale_selected < 1e-10 or scale_added < 1e-10:
        raise ValueError("parent-coverage design has a constant input")

    def design_row(sample: Sample, include_added: bool) -> list[float]:
        selected = (
            float(getattr(sample, selected_parent.lower())) - mean_selected
        ) / scale_selected
        features = [selected**power for power in range(baseline_degree + 1)]
        if include_added:
            added = (
                float(getattr(sample, added_parent.lower())) - mean_added
            ) / scale_added
            features.append(added)
        return features

    baseline_fit = _fit_matrix(
        [design_row(s, False) for s in train],
        [float(s.c) for s in train],
    )
    probe_fit = _fit_matrix(
        [design_row(s, True) for s in train],
        [float(s.c) for s in train],
    )
    if baseline_fit is None or probe_fit is None:
        raise ValueError("parent-coverage design matrix is singular")

    baseline_losses, probe_losses = [], []
    for sample in validation:
        base_prediction = sum(
            coef * feature
            for coef, feature in zip(baseline_fit, design_row(sample, False))
        )
        probe_prediction = sum(
            coef * feature
            for coef, feature in zip(probe_fit, design_row(sample, True))
        )
        baseline_losses.append((sample.c - base_prediction) ** 2)
        probe_losses.append((sample.c - probe_prediction) ** 2)

    baseline_mse = sum(baseline_losses) / validation_size
    probe_mse = sum(probe_losses) / validation_size
    relative = (baseline_mse - probe_mse) / max(baseline_mse, 1e-12)
    differences = [
        base - probe for base, probe in zip(baseline_losses, probe_losses)
    ]
    rng = random.Random(seed)
    bootstrap = []
    for _ in range(bootstrap_samples):
        indices = _bootstrap_sample_indices(rng, validation_size, bootstrap_block_size)
        base = sum(baseline_losses[i] for i in indices) / validation_size
        gain = sum(differences[i] for i in indices) / validation_size
        bootstrap.append(gain / max(base, 1e-12))
    bootstrap.sort()
    tail = (1.0 - confidence_level) / 2.0
    low = bootstrap[max(0, int(tail * bootstrap_samples))]
    high = bootstrap[
        min(bootstrap_samples - 1, int((1.0 - tail) * bootstrap_samples))
    ]
    if low > minimum_relative_improvement:
        status: CoverageStatus = "misspecified"
    elif high < minimum_relative_improvement:
        status = "not_detected"
    else:
        status = "inconclusive"

    return AdditionalParentAudit(
        selected_parent=selected_parent,
        added_parent=added_parent,
        train_size=train_size,
        validation_size=validation_size,
        baseline_validation_mse=baseline_mse,
        probe_validation_mse=probe_mse,
        relative_improvement=relative,
        relative_improvement_ci_low=low,
        relative_improvement_ci_high=high,
        status=status,
    )


@dataclass(frozen=True)
class RobustNoiseScaleAudit:
    train_size: int
    validation_size: int
    constant_scale_validation_loss: float
    varying_scale_validation_loss: float
    loss_improvement: float
    loss_improvement_ci_low: float
    loss_improvement_ci_high: float
    status: CoverageStatus


def audit_heteroscedastic_noise_robust(
    samples: Sequence[Sample],
    parent: Parent,
    *,
    mean_degree: int = 2,
    train_fraction: float = 0.7,
    minimum_loss_improvement: float = 0.02,
    bootstrap_samples: int = 500,
    confidence_level: float = 0.95,
    seed: int = 0,
    bootstrap_block_size: int = 1,
) -> RobustNoiseScaleAudit:
    """Distribution-robust scale-shape probe using log-|residual| and Laplace loss.

    The scale-shape model is fitted to log absolute residuals. Its multiplicative
    shape is normalized on the training prefix so that the mean predicted
    absolute scale matches the training mean absolute residual. Validation uses
    Laplace absolute-residual loss, avoiding the unbounded squared-error term
    whose variance does not exist for Student-t(3) residuals.

    This is a robust diagnostic candidate, not a distribution-free test: it
    assumes a roughly symmetric scale family and independent validation rows.
    """
    if parent not in {"A", "B"}:
        raise ValueError("parent must be A or B")
    if mean_degree < 1:
        raise ValueError("mean_degree must be positive")
    if not 0.5 <= train_fraction <= 0.9:
        raise ValueError("train_fraction must be between 0.5 and 0.9")
    if minimum_loss_improvement < 0:
        raise ValueError("minimum_loss_improvement must be non-negative")
    if bootstrap_samples < 100:
        raise ValueError("bootstrap_samples must be at least 100")
    if not 0.5 < confidence_level < 1.0:
        raise ValueError("confidence_level must be between 0.5 and 1")

    data = list(samples)
    train_size = int(len(data) * train_fraction)
    validation_size = len(data) - train_size
    if train_size < max(4 * (mean_degree + 1), 20) or validation_size < 12:
        raise ValueError("insufficient training or validation samples")
    train, validation = data[:train_size], data[train_size:]
    mean_fit = _fit_standardized_polynomial(train, parent, mean_degree)
    if mean_fit is None:
        raise ValueError("mean design matrix is singular")

    _, scale_x, _ = mean_fit
    x_train = [
        abs((getattr(sample, parent.lower()) - mean_fit[0]) / scale_x)
        for sample in train
    ]
    train_residuals = [
        sample.c - _predict_standardized_polynomial(sample, parent, mean_fit)
        for sample in train
    ]
    validation_residuals = [
        sample.c - _predict_standardized_polynomial(sample, parent, mean_fit)
        for sample in validation
    ]
    base_scale = sum(abs(value) for value in train_residuals) / train_size
    if base_scale < 1e-12:
        raise ValueError("residual scale is numerically zero")

    log_floor = max(base_scale * 1e-6, 1e-12)
    log_abs_residuals = [
        math.log(max(abs(value), log_floor)) for value in train_residuals
    ]
    scale_rows = [[1.0, x, x * x] for x in x_train]
    scale_fit = _fit_matrix(scale_rows, log_abs_residuals)
    if scale_fit is None:
        raise ValueError("log-absolute-scale design matrix is singular")

    def raw_shape(x: float) -> float:
        log_shape = scale_fit[1] * x + scale_fit[2] * x * x
        return math.exp(min(math.log(20.0), max(math.log(0.05), log_shape)))

    training_shapes = [raw_shape(x) for x in x_train]
    mean_training_shape = sum(training_shapes) / train_size
    if mean_training_shape <= 1e-12:
        raise ValueError("estimated scale shape is numerically zero")

    base_losses, probe_losses = [], []
    for sample, residual in zip(validation, validation_residuals):
        x = abs((getattr(sample, parent.lower()) - mean_fit[0]) / scale_x)
        predicted_scale = max(
            base_scale * 0.05,
            min(base_scale * 20.0, base_scale * raw_shape(x) / mean_training_shape),
        )
        base_loss = math.log(2.0 * base_scale) + abs(residual) / base_scale
        probe_loss = math.log(2.0 * predicted_scale) + abs(residual) / predicted_scale
        base_losses.append(base_loss)
        probe_losses.append(probe_loss)

    base_mean = sum(base_losses) / validation_size
    probe_mean = sum(probe_losses) / validation_size
    differences = [base - probe for base, probe in zip(base_losses, probe_losses)]
    improvement = base_mean - probe_mean
    rng = random.Random(seed)
    bootstrap = []
    for _ in range(bootstrap_samples):
        indices = _bootstrap_sample_indices(rng, validation_size, bootstrap_block_size)
        bootstrap.append(sum(differences[i] for i in indices) / validation_size)
    bootstrap.sort()
    tail = (1.0 - confidence_level) / 2.0
    low = bootstrap[max(0, int(tail * bootstrap_samples))]
    high = bootstrap[
        min(bootstrap_samples - 1, int((1.0 - tail) * bootstrap_samples))
    ]
    if low > minimum_loss_improvement:
        status: CoverageStatus = "misspecified"
    elif high < minimum_loss_improvement:
        status = "not_detected"
    else:
        status = "inconclusive"

    return RobustNoiseScaleAudit(
        train_size, validation_size, base_mean, probe_mean, improvement,
        low, high, status,
    )
