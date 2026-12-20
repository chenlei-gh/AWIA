"""Deterministic, evaluator-side E0 mechanism-shift schedules."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Literal

from .e0 import E0Rule

ShiftComponent = Literal["transition_structure", "observation_mapping", "reward_objective"]


def rule_digest(rule: E0Rule) -> str:
    """Return a stable digest of all mechanism components."""
    rule.validate()
    payload = {
        "transitions": rule.transitions,
        "observation_map": rule.observation_map,
        "reward_states": sorted(rule.reward_states),
        "probe_maps": rule.probe_maps,
        "intervention_transitions": rule.intervention_transitions,
        "n_observation_symbols": rule.n_observation_symbols,
        "probe_output_cardinalities": rule.probe_output_cardinalities,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class E0ShiftEvent:
    """Evaluator-only abrupt mechanism replacement at a zero-based step."""
    onset_step: int
    component: ShiftComponent
    before_rule: E0Rule
    after_rule: E0Rule

    def validate(self) -> None:
        if self.component not in ("transition_structure", "observation_mapping", "reward_objective"):
            raise ValueError("unsupported deterministic shift component")
        if not isinstance(self.before_rule, E0Rule) or not isinstance(self.after_rule, E0Rule):
            raise ValueError("shift rules must be E0Rule instances")
        if isinstance(self.onset_step, bool) or not isinstance(self.onset_step, int) or self.onset_step < 0:
            raise ValueError("onset_step must be a non-negative integer")
        self.before_rule.validate()
        self.after_rule.validate()
        before, after = self.before_rule, self.after_rule
        if (before.n_states, before.n_actions, len(before.probe_maps),
                before.n_intervention_values, before.n_observation_symbols,
                before.probe_output_cardinalities) != (
            after.n_states, after.n_actions, len(after.probe_maps),
            after.n_intervention_values, after.n_observation_symbols,
            after.probe_output_cardinalities
        ):
            raise ValueError("a shift cannot change state/action/probe/intervention dimensions")
        if before.probe_maps != after.probe_maps:
            raise ValueError("probe maps are held fixed in the first shift slice")
        if before.intervention_transitions != after.intervention_transitions:
            raise ValueError("intervention mechanisms are held fixed in the first shift slice")

        if self.component == "transition_structure":
            if before.observation_map != after.observation_map:
                raise ValueError("transition shift must preserve observation mapping")
            if before.reward_states != after.reward_states:
                raise ValueError("transition shift must preserve reward objective")
            if before.transitions == after.transitions:
                raise ValueError("transition structure shift must change transitions")
        elif self.component == "observation_mapping":
            if before.transitions != after.transitions:
                raise ValueError("observation shift must preserve transitions")
            if before.reward_states != after.reward_states:
                raise ValueError("observation shift must preserve reward objective")
            if before.observation_map == after.observation_map:
                raise ValueError("observation shift must change observation mapping")
        elif self.component == "reward_objective":
            if before.transitions != after.transitions:
                raise ValueError("reward shift must preserve transitions")
            if before.observation_map != after.observation_map:
                raise ValueError("reward shift must preserve observation mapping")
            if before.reward_states == after.reward_states:
                raise ValueError("reward shift must change reward states")
        else:
            raise ValueError(f"unsupported deterministic shift component: {self.component}")


@dataclass(frozen=True)
class E0ChangeLabel:
    """Trusted evaluator label; never add this object to AgentView."""
    onset_step: int
    component: ShiftComponent
    old_digest: str
    new_digest: str


@dataclass(frozen=True)
class E0RuleSchedule:
    """Piecewise-constant sequence of deterministic E0 rules."""
    initial_rule: E0Rule
    events: tuple[E0ShiftEvent, ...] = ()

    def __post_init__(self) -> None:
        # Frozen rules/events make this one-time validation stable for all lookups.
        self.validate()

    def validate(self) -> None:
        if not isinstance(self.initial_rule, E0Rule):
            raise ValueError("initial_rule must be an E0Rule")
        if (not isinstance(self.events, tuple)
                or any(not isinstance(event, E0ShiftEvent) for event in self.events)):
            raise ValueError("events must be a tuple of E0ShiftEvent instances")
        self.initial_rule.validate()
        steps = [event.onset_step for event in self.events]
        if steps != sorted(steps) or len(steps) != len(set(steps)):
            raise ValueError("shift events must have unique, increasing onset steps")
        current = self.initial_rule
        for event in self.events:
            event.validate()
            if event.before_rule != current:
                raise ValueError("each event before_rule must match the active preceding rule")
            current = event.after_rule

    def rule_at(self, step: int) -> E0Rule:
        """Return the rule active for a zero-based action step."""
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("step must be a non-negative integer")
        active = self.initial_rule
        for event in self.events:
            if step < event.onset_step:
                break
            active = event.after_rule
        return active

    def evaluator_labels(self) -> tuple[E0ChangeLabel, ...]:
        """Return ground-truth labels for the trusted evaluator only."""
        return tuple(
            E0ChangeLabel(
                onset_step=event.onset_step,
                component=event.component,
                old_digest=rule_digest(event.before_rule),
                new_digest=rule_digest(event.after_rule),
            )
            for event in self.events
        )
