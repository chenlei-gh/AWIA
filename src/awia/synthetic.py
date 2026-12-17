"""Small synthetic environment with a known causal mechanism switch.

The environment is deliberately low-dimensional so that ground-truth
mechanisms and intervention semantics are inspectable.
"""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Literal


Regime = Literal["B_to_C", "A_to_C", "B_to_C_scaled", "B_to_C_nonlinear", "B_to_C_cubic", "B_to_C_interaction", "B_to_C_heteroscedastic", "B_and_A_to_C"]
NoiseDistribution = Literal["gaussian", "laplace", "student_t3", "skewed_exponential", "contaminated_gaussian"]


@dataclass(frozen=True)
class ConfoundedObservation:
    """Only the measured A/B/C values available to a learner."""

    a: float
    b: float
    c: float


@dataclass(frozen=True)
class HiddenConfoundingRecord:
    """Evaluation record; latent truth must never be passed to the learner."""

    observation: ConfoundedObservation
    latent_u: float
    c_true: float
    a_intervened: bool


@dataclass(frozen=True)
class Sample:
    a: float
    b: float
    c: float
    c_true: float
    b_intervened: bool
    regime: Regime
    b_assigned: bool = False


class SwitchingCausalWorld:
    """A -> B is stable; the direct parent of C changes at a known boundary.

    Regime B_to_C:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 3 B + noise_c.

    Regime A_to_C:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 4 A + noise_c.

    Regime B_to_C_scaled:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 2 B + noise_c. This is a parameter-only change control.

    Regime B_to_C_nonlinear:
        B = 2 A + noise_b, unless B is intervened upon.
        C = B + 2 * (B^2 - 2.5) + noise_c. The direct parent stays B,
        but the mechanism function changes from linear to nonlinear.

    Regime B_to_C_cubic:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 0.35 B^3 + 0.5 B + noise_c. The direct parent remains B,
        but the function lies outside the current linear/quadratic candidate grid.

    Regime B_to_C_interaction:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 1.5 B + 0.8 A B + noise_c. The mechanism requires an interaction.

    Regime B_to_C_heteroscedastic:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 3 B + epsilon, where std(epsilon) grows with |B|.

    Regime B_and_A_to_C:
        B = 2 A + noise_b, unless B is intervened upon.
        C = 3 B + 0.8 A + noise_c. Both observed variables are direct parents.

    A randomized intervention on B breaks the observational correlation
    between A and B for that sample. This is necessary because, without
    interventions or suitable noise/variation, the two candidate causes
    can be difficult or impossible to distinguish.
    """

    def __init__(
        self,
        seed: int = 0,
        noise_std: float = 0.05,
        intervention_probability: float = 0.5,
        b_noise_std: float | None = None,
        intervention_compliance: float = 1.0,
        intervention_target_mean: float = 0.0,
        noise_distribution: NoiseDistribution = "gaussian",
        noise_ar1: float = 0.0,
    ) -> None:
        if noise_std < 0 or (b_noise_std is not None and b_noise_std < 0):
            raise ValueError("noise standard deviations must be non-negative")
        if not 0.0 <= intervention_probability <= 1.0:
            raise ValueError("intervention_probability must be in [0, 1]")
        if not 0.0 <= intervention_compliance <= 1.0:
            raise ValueError("intervention_compliance must be in [0, 1]")
        self._rng = random.Random(seed)
        # Keep sensor noise on an independent stream so changing observation
        # noise never perturbs the latent world trajectory for the same seed.
        self._measurement_rng = random.Random(seed + 0x9E3779B9)
        self.noise_std = noise_std
        self.b_noise_std = noise_std if b_noise_std is None else b_noise_std
        self.intervention_probability = intervention_probability
        self.intervention_compliance = intervention_compliance
        self.intervention_target_mean = intervention_target_mean
        if noise_distribution not in {
            "gaussian", "laplace", "student_t3", "skewed_exponential",
            "contaminated_gaussian",
        }:
            raise ValueError(
                "noise_distribution must be gaussian, laplace, student_t3, "
                "skewed_exponential, or contaminated_gaussian"
            )
        self.noise_distribution = noise_distribution
        if not -0.95 <= noise_ar1 <= 0.95:
            raise ValueError("noise_ar1 must be in [-0.95, 0.95]")
        self.noise_ar1 = noise_ar1
        self._previous_mechanism_noise = 0.0

    def _draw_noise(self, std_dev: float) -> float:
        """Draw zero-mean noise with the requested standard deviation.

        student_t3 has three degrees of freedom and is scaled to unit variance;
        its fourth moment is infinite, making it a useful heavy-tail stress test.
        """
        if std_dev < 0:
            raise ValueError("noise standard deviation must be non-negative")
        if self.noise_distribution == "gaussian":
            innovation = self._rng.gauss(0.0, std_dev)
        elif self.noise_distribution == "laplace":
            unit_variance_draw = (
                self._rng.expovariate(1.0) - self._rng.expovariate(1.0)
            ) / (2.0**0.5)
            innovation = std_dev * unit_variance_draw
        elif self.noise_distribution == "skewed_exponential":
            # Exp(1)-1 has mean zero, variance one, and positive skew.
            innovation = std_dev * (self._rng.expovariate(1.0) - 1.0)
        elif self.noise_distribution == "contaminated_gaussian":
            # 95% N(0, 0.5^2), 5% N(0, 15.25); mixture variance is one.
            component_std = (
                0.5 if self._rng.random() < 0.95 else 15.25**0.5
            )
            innovation = self._rng.gauss(0.0, std_dev * component_std)
        else:
            # Standardized Student-t(3): divide by sqrt(ChiSquare(3)/3)
            # then multiply by sqrt((3-2)/3) to obtain unit variance.
            gaussian = self._rng.gauss(0.0, 1.0)
            chi_square = self._rng.gammavariate(1.5, 2.0)
            standardized = gaussian / (chi_square / 3.0) ** 0.5 / (3.0**0.5)
            innovation = std_dev * standardized

        # AR(1) correlation applies to the mechanism error only. For a
        # homoskedastic innovation stream this preserves the stationary
        # marginal variance; under a time-varying scale it intentionally
        # introduces dependence on prior mechanism errors.
        if self.noise_ar1 == 0.0:
            correlated = innovation
        else:
            correlated = (
                self.noise_ar1 * self._previous_mechanism_noise
                + (1.0 - self.noise_ar1**2) ** 0.5 * innovation
            )
        self._previous_mechanism_noise = correlated
        return correlated

    def _noise(self) -> float:
        return self._draw_noise(self.noise_std)

    def sample(
        self,
        regime: Regime,
        measurement_noise_std: float = 0.0,
        a_mean: float = 0.0,
    ) -> Sample:
        if measurement_noise_std < 0:
            raise ValueError('measurement noise standard deviation must be non-negative')
        a = self._rng.gauss(a_mean, 1.0)
        assigned = self._rng.random() < self.intervention_probability
        if assigned:
            # Assignment is not the same as treatment received when compliance < 1.
            complied = (
                True
                if self.intervention_compliance >= 1.0
                else self._rng.random() < self.intervention_compliance
            )
        else:
            complied = False

        if complied:
            b = self._rng.gauss(self.intervention_target_mean, 1.0)
        else:
            b = 2.0 * a + self._rng.gauss(0.0, self.b_noise_std)

        if regime == "B_to_C":
            c_true = 3.0 * b + self._noise()
        elif regime == "A_to_C":
            c_true = 4.0 * a + self._noise()
        elif regime == "B_to_C_scaled":
            c_true = 2.0 * b + self._noise()
        elif regime == "B_to_C_nonlinear":
            c_true = b + 2.0 * (b * b - 2.5) + self._noise()
        elif regime == "B_to_C_cubic":
            c_true = 0.35 * (b ** 3) + 0.5 * b + self._noise()
        elif regime == "B_to_C_interaction":
            c_true = 1.5 * b + 0.8 * a * b + self._noise()
        elif regime == "B_to_C_heteroscedastic":
            hetero_noise = self._draw_noise(
                self.noise_std * (0.25 + 0.6 * abs(b))
            )
            c_true = 3.0 * b + hetero_noise
        elif regime == "B_and_A_to_C":
            c_true = 3.0 * b + 0.8 * a + self._noise()
        else:
            raise ValueError(f"Unknown regime: {regime}")

        # Measurement noise belongs to the observation channel, not the world mechanism.
        measurement_error = (
            self._measurement_rng.gauss(0.0, measurement_noise_std)
            if measurement_noise_std > 0.0
            else 0.0
        )
        c = c_true + measurement_error
        return Sample(
            a=a,
            b=b,
            c=c,
            c_true=c_true,
            b_intervened=complied,
            regime=regime,
            b_assigned=assigned,
        )


def generate_stream(
    *,
    seed: int,
    before_change: int,
    after_change: int,
    noise_std: float = 0.05,
    intervention_probability: float = 0.5,
    b_noise_std: float | None = None,
    post_change_regime: Regime = "A_to_C",
    measurement_noise_before: float = 0.0,
    measurement_noise_after: float = 0.0,
    a_mean_before: float = 0.0,
    a_mean_after: float = 0.0,
    intervention_compliance: float = 1.0,
    intervention_target_mean: float = 0.0,
    noise_distribution: NoiseDistribution = "gaussian",
    noise_ar1: float = 0.0,
) -> list[Sample]:
    """Generate a stream with one hidden mechanism-change point."""
    if before_change < 1 or after_change < 1:
        raise ValueError("Both phases must contain at least one sample")

    world = SwitchingCausalWorld(
        seed=seed,
        noise_std=noise_std,
        intervention_probability=intervention_probability,
        b_noise_std=b_noise_std,
        intervention_compliance=intervention_compliance,
        intervention_target_mean=intervention_target_mean,
        noise_distribution=noise_distribution,
        noise_ar1=noise_ar1,
    )
    if measurement_noise_before < 0 or measurement_noise_after < 0:
        raise ValueError("measurement noise standard deviations must be non-negative")
    stream = [
        world.sample("B_to_C", measurement_noise_before, a_mean_before)
        for _ in range(before_change)
    ]
    stream.extend(
        world.sample(post_change_regime, measurement_noise_after, a_mean_after)
        for _ in range(after_change)
    )
    return stream



def generate_hidden_confounding_records(
    *,
    seed: int,
    num_samples: int,
    intervene_a: bool = False,
    u_to_a: float = 1.0,
    u_to_c: float = 2.0,
    a_noise_std: float = 0.25,
    c_noise_std: float = 0.05,
) -> list[HiddenConfoundingRecord]:
    """Generate U -> A and U -> C, with no direct A -> C or B -> C edge.

    B is an independent observed variable. In the observational condition,
    A is a noisy proxy for the hidden common cause U. In the intervention
    condition, A is randomized independently of U (do(A)); C remains driven
    by U. The learner should receive only each record's observation.
    """
    if num_samples < 3:
        raise ValueError("num_samples must be at least 3")
    if a_noise_std < 0 or c_noise_std < 0:
        raise ValueError("noise standard deviations must be non-negative")

    rng = random.Random(seed)
    records: list[HiddenConfoundingRecord] = []
    for _ in range(num_samples):
        latent_u = rng.gauss(0.0, 1.0)
        if intervene_a:
            a = rng.gauss(0.0, 1.0)
        else:
            a = u_to_a * latent_u + rng.gauss(0.0, a_noise_std)
        b = rng.gauss(0.0, 1.0)
        c_true = u_to_c * latent_u
        c = c_true + rng.gauss(0.0, c_noise_std)
        records.append(
            HiddenConfoundingRecord(
                observation=ConfoundedObservation(a=a, b=b, c=c),
                latent_u=latent_u,
                c_true=c_true,
                a_intervened=intervene_a,
            )
        )
    return records
