"""Deterministic E0 seed splits; split metadata is harness-only."""
from __future__ import annotations
from dataclasses import dataclass
import warnings
from .e0 import E0Rule, generate_rule


@dataclass(frozen=True)
class E0SeedSplits:
    train: tuple[int, ...]
    validation: tuple[int, ...]
    hidden_test: tuple[int, ...]

    def validate(self) -> None:
        warnings.warn(
            "E0SeedSplits is deprecated; use E0DatasetPlan for all formal splits.",
            DeprecationWarning, stacklevel=2,
        )
        groups = {"train": self.train, "validation": self.validation, "hidden_test": self.hidden_test}
        for name, seeds in groups.items():
            if not seeds:
                raise ValueError(f"{name} split must not be empty")
            if len(seeds) != len(set(seeds)):
                raise ValueError(f"duplicate seeds in {name} split")
        a, b, c = map(set, (self.train, self.validation, self.hidden_test))
        if a & b or a & c or b & c:
            raise ValueError("seed splits must be pairwise disjoint")


def generate_split_rules(splits: E0SeedSplits, *, n_states: int = 8, n_actions: int = 3,
                         n_observation_symbols: int = 4) -> dict[str, tuple[E0Rule, ...]]:
    """Build rules for the trusted harness; never pass split keys to a policy."""
    splits.validate()
    return {
        name: tuple(generate_rule(seed, n_states=n_states, n_actions=n_actions,
                                  n_observation_symbols=n_observation_symbols)
                    for seed in seeds)
        for name, seeds in (("train", splits.train), ("validation", splits.validation),
                            ("hidden_test", splits.hidden_test))
    }
