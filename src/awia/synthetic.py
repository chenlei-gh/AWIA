"""Small synthetic environment with a known causal mechanism switch.

The environment is deliberately low-dimensional so that ground-truth
mechanisms and intervention semantics are inspectable.
"""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Literal


Regime = Literal["B_to_C", "A_to_C", "B_to_C_scaled"]


@dataclass(frozen=True)
class Sample:
    a: float
    b: float
    c: float
    c_true: float
    b_intervened: bool
    regime: Regime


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
    ) -> None:
        if noise_std < 0 or (b_noise_std is not None and b_noise_std < 0):
            raise ValueError("noise standard deviations must be non-negative")
        if not 0.0 <= intervention_probability <= 1.0:
            raise ValueError("intervention_probability must be in [0, 1]")
        self._rng = random.Random(seed)
        self.noise_std = noise_std
        self.b_noise_std = noise_std if b_noise_std is None else b_noise_std
        self.intervention_probability = intervention_probability

    def _noise(self) -> float:
        return self._rng.gauss(0.0, self.noise_std)

    def sample(self, regime: Regime, measurement_noise_std: float = 0.0) -> Sample:
        if measurement_noise_std < 0:
            raise ValueError('measurement noise standard deviation must be non-negative')
        a = self._rng.gauss(0.0, 1.0)
        intervened = self._rng.random() < self.intervention_probability

        if intervened:
            # Implements a randomized assignment do(B := sampled value).
            b = self._rng.gauss(0.0, 1.0)
        else:
            b = 2.0 * a + self._rng.gauss(0.0, self.b_noise_std)

        if regime == "B_to_C":
            c_true = 3.0 * b + self._noise()
        elif regime == "A_to_C":
            c_true = 4.0 * a + self._noise()
        elif regime == "B_to_C_scaled":
            c_true = 2.0 * b + self._noise()
        else:
            raise ValueError(f"Unknown regime: {regime}")

        # Measurement noise belongs to the observation channel, not the world mechanism.
        c = c_true + self._rng.gauss(0.0, measurement_noise_std)
        return Sample(a=a, b=b, c=c, c_true=c_true, b_intervened=intervened, regime=regime)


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
) -> list[Sample]:
    """Generate a stream with one hidden mechanism-change point."""
    if before_change < 1 or after_change < 1:
        raise ValueError("Both phases must contain at least one sample")

    world = SwitchingCausalWorld(
        seed=seed,
        noise_std=noise_std,
        intervention_probability=intervention_probability,
        b_noise_std=b_noise_std,
    )
    if measurement_noise_before < 0 or measurement_noise_after < 0:
        raise ValueError("measurement noise standard deviations must be non-negative")
    stream = [
        world.sample("B_to_C", measurement_noise_before)
        for _ in range(before_change)
    ]
    stream.extend(
        world.sample(post_change_regime, measurement_noise_after)
        for _ in range(after_change)
    )
    return stream
