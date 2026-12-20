"""Diagnostic task constructors for E0 hidden-rule and family generalization tests."""
from __future__ import annotations
from dataclasses import dataclass
import random
import warnings
from .e0 import E0Rule, generate_rule


@dataclass(frozen=True)
class ObservationEquivalentPair:
    rule_a: E0Rule
    rule_b: E0Rule
    initial_state: int
    passive_action: int
    intervention_value: int
    intervention_action: int
    distinguishing_action: int


def make_observation_equivalent_pair(seed: int, *, n_states: int = 8, n_actions: int = 3,
                                     n_observation_symbols: int = 4) -> ObservationEquivalentPair:
    """Create passive-equivalent rules separated by a controlled-variable assignment."""
    if n_states < 4 or n_actions < 2 or n_observation_symbols < 2:
        raise ValueError("requires >=4 states, >=2 actions, and >=2 observation symbols")
    base = generate_rule(seed, n_states=n_states, n_actions=n_actions,
                         n_observation_symbols=n_observation_symbols)
    transitions = [list(row) for row in base.transitions]
    for state in range(n_states):
        transitions[state][0] = state
        transitions[state][1] = (state + 1) % n_states
    a, b = [row[:] for row in transitions], [row[:] for row in transitions]
    a[1][1], b[1][1] = 2, 3
    observations = [0] * n_states
    observations[3] = 1
    intervention = [row[:] for row in transitions]
    intervention[0][0] = 1
    intervention_tables = (tuple(tuple(row) for row in intervention),)
    rule_a = E0Rule(tuple(tuple(row) for row in a), tuple(observations),
                    base.reward_states, base.probe_maps, intervention_tables,
                    base.n_observation_symbols, base.probe_output_cardinalities)
    rule_b = E0Rule(tuple(tuple(row) for row in b), tuple(observations),
                    base.reward_states, base.probe_maps, intervention_tables,
                    base.n_observation_symbols, base.probe_output_cardinalities)
    rule_a.validate()
    rule_b.validate()
    return ObservationEquivalentPair(rule_a, rule_b, 0, 0, 0, 1, 1)


@dataclass(frozen=True)
class E0FamilySplits:
    train: tuple[str, ...]
    validation: tuple[str, ...]
    hidden_test: tuple[str, ...]

    def validate(self) -> None:
        warnings.warn(
            "E0FamilySplits is deprecated; use E0DatasetPlan for all formal splits.",
            DeprecationWarning, stacklevel=2,
        )
        groups = {"train": self.train, "validation": self.validation,
                  "hidden_test": self.hidden_test}
        for name, ids in groups.items():
            if not ids or len(ids) != len(set(ids)):
                raise ValueError(f"{name} family IDs must be non-empty and unique")
        train, validation, hidden = map(set, (self.train, self.validation, self.hidden_test))
        if train & validation or train & hidden or validation & hidden:
            raise ValueError("rule-family splits must be pairwise disjoint")


def generate_rule_family(family_id: str, seed: int, *, n_states: int = 8, n_actions: int = 3,
                         n_observation_symbols: int = 4, n_probe_channels: int = 2) -> E0Rule:
    """Generate one of three explicitly different transition-rule families."""
    base = generate_rule(seed, n_states=n_states, n_actions=n_actions,
                         n_observation_symbols=n_observation_symbols,
                         n_probe_channels=n_probe_channels)
    if family_id == "dense_random":
        return base
    if family_id not in {"permuted_cycle", "two_partition_bridge"}:
        raise ValueError(f"unknown rule family: {family_id}")
    if n_actions < 2:
        raise ValueError("structured rule families require at least two actions")
    rng = random.Random(seed ^ 0x5A17)
    rows = [list(row) for row in base.transitions]
    if family_id == "permuted_cycle":
        order = list(range(n_states))
        rng.shuffle(order)
        for i, state in enumerate(order):
            rows[state][0] = order[(i + 1) % n_states]
    else:
        if n_states < 4:
            raise ValueError("two_partition_bridge requires at least four states")
        order = list(range(n_states))
        rng.shuffle(order)
        midpoint = n_states // 2
        groups = (order[:midpoint], order[midpoint:])
        for group in groups:
            for i, state in enumerate(group):
                rows[state][0] = group[(i + 1) % len(group)]
        for i, state in enumerate(groups[0]):
            rows[state][1] = groups[1][i % len(groups[1])]
        for i, state in enumerate(groups[1]):
            rows[state][1] = groups[0][i % len(groups[0])]
    rule = E0Rule(tuple(tuple(row) for row in rows), base.observation_map,
                  base.reward_states, base.probe_maps, base.intervention_transitions,
                  base.n_observation_symbols, base.probe_output_cardinalities)
    rule.validate()
    return rule


def validate_family_splits(splits: E0FamilySplits,
                           seeds_per_family: dict[str, tuple[int, ...]]) -> None:
    """Check family isolation and require seeds for every declared family."""
    splits.validate()
    declared = set(splits.train + splits.validation + splits.hidden_test)
    if set(seeds_per_family) != declared:
        raise ValueError("seeds_per_family keys must exactly match declared family IDs")
    if any(not seeds for seeds in seeds_per_family.values()):
        raise ValueError("every rule family must have at least one seed")
