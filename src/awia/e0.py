"""E0 finite-state partially observable environment prototype."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import random
from typing import TypeAlias


def _integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class E0Rule:
    """Evaluator-owned deterministic mechanism.

    intervention_transitions[value][state][action] defines the transition
    under one controlled-variable assignment. An empty tuple means that the
    rule has no intervention values.
    """
    transitions: tuple[tuple[int, ...], ...]
    observation_map: tuple[int, ...]
    reward_states: frozenset[int]
    probe_maps: tuple[tuple[int, ...], ...]
    intervention_transitions: tuple[tuple[tuple[int, ...], ...], ...] = ()
    n_observation_symbols: int = 0
    probe_output_cardinalities: tuple[int, ...] = ()

    def validate(self) -> None:
        # Frozen dataclasses do not freeze nested containers. Require immutable
        # structural types before relying on validation performed at construction.
        if (not isinstance(self.transitions, tuple)
                or any(not isinstance(row, tuple) for row in self.transitions)):
            raise ValueError("transitions must be a tuple of tuples")
        if not isinstance(self.observation_map, tuple):
            raise ValueError("observation_map must be a tuple")
        if not isinstance(self.reward_states, frozenset):
            raise ValueError("reward_states must be a frozenset")
        if (not isinstance(self.probe_maps, tuple)
                or any(not isinstance(mapping, tuple) for mapping in self.probe_maps)):
            raise ValueError("probe_maps must be a tuple of tuples")
        if (not isinstance(self.intervention_transitions, tuple)
                or any(not isinstance(table, tuple)
                       or any(not isinstance(row, tuple) for row in table)
                       for table in self.intervention_transitions)):
            raise ValueError("intervention_transitions must be a tuple of tuple tables")
        if not isinstance(self.probe_output_cardinalities, tuple):
            raise ValueError("probe_output_cardinalities must be a tuple")
        n = len(self.transitions)
        if n < 2 or not self.transitions[0]:
            raise ValueError("rule requires at least two states and one action")
        actions = len(self.transitions[0])
        if any(len(row) != actions for row in self.transitions):
            raise ValueError("transition table must be rectangular")
        if any(not _integer(x) or not 0 <= x < n
               for row in self.transitions for x in row):
            raise ValueError("transition target out of range")
        if len(self.observation_map) != n:
            raise ValueError("observation map must cover every state")
        if not _integer(self.n_observation_symbols) or self.n_observation_symbols < 1:
            raise ValueError("n_observation_symbols must be a positive integer")
        if any(not _integer(x) or not 0 <= x < self.n_observation_symbols
               for x in self.observation_map):
            raise ValueError("observation symbol out of declared range")
        if any(not _integer(x) or not 0 <= x < n for x in self.reward_states):
            raise ValueError("reward state out of range")
        if any(len(m) != n for m in self.probe_maps):
            raise ValueError("probe maps must cover every state")
        if len(self.probe_output_cardinalities) != len(self.probe_maps):
            raise ValueError("each probe channel requires an output cardinality")
        if any(not _integer(k) or k < 1 for k in self.probe_output_cardinalities):
            raise ValueError("probe output cardinalities must be positive integers")
        if any(not _integer(x) or not 0 <= x < self.probe_output_cardinalities[i]
               for i, mapping in enumerate(self.probe_maps) for x in mapping):
            raise ValueError("probe output outside declared channel domain")
        for table in self.intervention_transitions:
            if len(table) != n or any(len(row) != actions for row in table):
                raise ValueError("each intervention table must match state/action dimensions")
            if any(not _integer(x) or not 0 <= x < n for row in table for x in row):
                raise ValueError("intervention transition target out of range")

    @property
    def n_states(self) -> int:
        return len(self.transitions)

    @property
    def n_actions(self) -> int:
        return len(self.transitions[0])

    @property
    def n_intervention_values(self) -> int:
        return len(self.intervention_transitions)


def generate_rule(seed: int, *, n_states: int = 8, n_actions: int = 3,
                  n_observation_symbols: int = 4, n_probe_channels: int = 2) -> E0Rule:
    """Generate a deterministic, strongly connected finite-state rule."""
    if not _integer(seed):
        raise ValueError("seed must be an integer")
    if not _integer(n_states) or not _integer(n_actions) or n_states < 2 or n_actions < 1:
        raise ValueError("n_states >= 2 and n_actions >= 1 are required")
    if (not _integer(n_observation_symbols) or not _integer(n_probe_channels)
            or not 1 <= n_observation_symbols <= n_states or n_probe_channels < 0):
        raise ValueError("invalid observation-symbol or probe-channel count")
    rng = random.Random(seed)

    def strongly_connected(table: tuple[tuple[int, ...], ...]) -> bool:
        for start in range(n_states):
            reached, frontier = {start}, [start]
            while frontier:
                for nxt in table[frontier.pop()]:
                    if nxt not in reached:
                        reached.add(nxt)
                        frontier.append(nxt)
            if len(reached) != n_states:
                return False
        return True

    for _ in range(10_000):
        transitions = tuple(tuple(rng.randrange(n_states) for _ in range(n_actions))
                            for _ in range(n_states))
        if strongly_connected(transitions):
            break
    else:
        raise RuntimeError("could not sample a strongly connected transition rule")

    observations = tuple(rng.randrange(n_observation_symbols) for _ in range(n_states))
    reward_states = frozenset(rng.sample(range(n_states), max(1, n_states // 4)))
    probes = tuple(tuple(rng.randrange(max(2, n_states // 2)) for _ in range(n_states))
                   for _ in range(n_probe_channels))
    probe_cardinalities = tuple(max(2, n_states // 2) for _ in range(n_probe_channels))
    rule = E0Rule(transitions, observations, reward_states, probes, (),
                  n_observation_symbols, probe_cardinalities)
    rule.validate()
    return rule


@dataclass(frozen=True)
class E0Config:
    max_steps: int = 40
    interaction_budget: int = 40
    initial_state: int | None = None
    reward_delay_min: int = 0
    reward_delay_max: int = 0
    intervention_compliance: float = 1.0
    task_action_cost: int = 1
    probe_cost: int = 1
    intervention_cost: int = 1

    def validate(self) -> None:
        for name in ("max_steps", "interaction_budget", "reward_delay_min",
                     "reward_delay_max", "task_action_cost", "probe_cost",
                     "intervention_cost"):
            value = getattr(self, name)
            if not _integer(value):
                raise ValueError(f"{name} must be a non-negative integer")
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive")
        if self.interaction_budget < 0:
            raise ValueError("interaction_budget must be non-negative")
        if any(getattr(self, name) < 0 for name in
               ("task_action_cost", "probe_cost", "intervention_cost")):
            raise ValueError("action costs must be non-negative")
        if self.reward_delay_min < 0 or self.reward_delay_max < self.reward_delay_min:
            raise ValueError("invalid reward delay range")
        if (isinstance(self.intervention_compliance, bool)
                or not isinstance(self.intervention_compliance, (int, float))
                or not math.isfinite(self.intervention_compliance)
                or not 0 <= self.intervention_compliance <= 1):
            raise ValueError("intervention_compliance must be finite and in [0, 1]")
        if self.initial_state is not None and not _integer(self.initial_state):
            raise ValueError("initial_state must be an integer or None")


@dataclass(frozen=True)
class Feedback:
    action_id: int
    reward: float
    generated_at: int
    scheduled_due_at: int
    actual_delivered_at: int
    terminal_drain_delay: int = 0

    @property
    def delivered_at(self) -> int:
        """Compatibility alias for the actual logical delivery time."""
        return self.actual_delivered_at


@dataclass(frozen=True)
class AgentView:
    """Agent-visible fields; this value object is not a security boundary."""
    observation: int
    probe_result: int | None
    feedback: tuple[Feedback, ...]
    step: int
    remaining_steps: int
    remaining_interaction_budget: int


@dataclass(frozen=True)
class TaskAction:
    action: int


@dataclass(frozen=True)
class ProbeAction:
    channel: int


@dataclass(frozen=True)
class InterveneAction:
    action: int
    value: int


Action: TypeAlias = TaskAction | ProbeAction | InterveneAction


@dataclass(frozen=True)
class EvaluatorRecord:
    """Private audit row for the trusted harness."""
    step: int
    action_id: int
    action_type: str
    latent_state_before: int
    latent_state_after: int
    rule_fingerprint: str
    intervention_assigned: bool
    intervention_requested_value: int | None
    intervention_executed: bool | None
    intervention_actual_value: int | None
    action_cost: int
    remaining_budget_before: int
    remaining_budget_after: int
    reward_generated: float | None
    reward_due_at: int | None


class E0Environment:
    """Single-process prototype. It is not an agent/evaluator security boundary."""

    def __init__(self, rule: E0Rule, config: E0Config | None = None, *, seed: int = 0,
                 schedule: object | None = None):
        rule.validate()
        self.rule = rule
        self.config = config or E0Config()
        self.config.validate()
        self._schedule = schedule
        if schedule is not None:
            validator = getattr(schedule, "validate", None)
            if not callable(validator) or getattr(schedule, "initial_rule", None) != rule:
                raise ValueError("schedule must be a valid schedule starting from the supplied rule")
            validator()
        if self.config.initial_state is not None and not 0 <= self.config.initial_state < rule.n_states:
            raise ValueError("initial_state out of range")
        if not _integer(seed):
            raise ValueError("seed must be an integer")
        self._rng = random.Random(seed)
        self._initial_state = (self.config.initial_state if self.config.initial_state is not None
                               else self._rng.randrange(rule.n_states))
        self._latent_state = self._initial_state
        self._step = self._action_id = 0
        self._reward_queue: list[tuple[int, int, float, int]] = []
        self._evaluator_records: list[EvaluatorRecord] = []
        self._remaining_budget = self.config.interaction_budget
        self._done = False
        self._terminal_reason: str | None = None
        self._terminal_step: int | None = None

    @staticmethod
    def _fingerprint(rule: E0Rule) -> str:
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

    def _active_rule(self, step: int | None = None) -> E0Rule:
        index = self._step if step is None else step
        if self._schedule is None:
            return self.rule
        return self._schedule.rule_at(index)

    def _view(self, probe_result: int | None = None,
              feedback: tuple[Feedback, ...] = ()) -> AgentView:
        active_rule = self._active_rule(min(self._step, self.config.max_steps - 1))
        return AgentView(
            observation=active_rule.observation_map[self._latent_state],
            probe_result=probe_result,
            feedback=feedback,
            step=self._step,
            remaining_steps=max(0, self.config.max_steps - self._step),
            remaining_interaction_budget=self._remaining_budget,
        )

    def reset(self) -> AgentView:
        self._latent_state = self._initial_state
        self._step = self._action_id = 0
        self._reward_queue.clear()
        self._evaluator_records.clear()
        self._remaining_budget = self.config.interaction_budget
        self._done = False
        self._terminal_reason = None
        self._terminal_step = None
        return self._view()

    def _finish(self, reason: str) -> None:
        self._done = True
        self._terminal_reason = reason
        self._terminal_step = self._step

    def step(self, action: Action) -> AgentView:
        if self._done:
            raise RuntimeError("episode is finished")
        if self._step >= self.config.max_steps:
            self._finish("horizon_exhausted")
            raise RuntimeError("episode step horizon exhausted")
        active_rule = self._active_rule(self._step)
        if isinstance(action, TaskAction):
            if not _integer(action.action) or not 0 <= action.action < active_rule.n_actions:
                raise ValueError("task action out of range")
            cost, kind = self.config.task_action_cost, "task"
        elif isinstance(action, ProbeAction):
            if not _integer(action.channel) or not 0 <= action.channel < len(active_rule.probe_maps):
                raise ValueError("probe channel out of range")
            cost, kind = self.config.probe_cost, "probe"
        elif isinstance(action, InterveneAction):
            if not _integer(action.action) or not 0 <= action.action < active_rule.n_actions:
                raise ValueError("intervention task action out of range")
            if (not _integer(action.value)
                    or not 0 <= action.value < active_rule.n_intervention_values):
                raise ValueError("intervention value out of range")
            cost, kind = self.config.task_action_cost + self.config.intervention_cost, "intervention"
        else:
            raise TypeError("unsupported action type")

        if cost > self._remaining_budget:
            self._finish("interaction_budget_exhausted")
            return self._view()

        self._action_id += 1
        action_id, before = self._action_id, self._latent_state
        budget_before = self._remaining_budget
        probe_result = reward = due_at = None
        assigned = isinstance(action, InterveneAction)
        executed = None
        requested_value = action.value if assigned else None
        actual_value = None

        if isinstance(action, ProbeAction):
            probe_result = active_rule.probe_maps[action.channel][self._latent_state]
        else:
            if isinstance(action, TaskAction):
                next_state = active_rule.transitions[self._latent_state][action.action]
                actual_value = None
            else:
                executed = self._rng.random() < self.config.intervention_compliance
                actual_value = action.value if executed else None
                table = (active_rule.intervention_transitions[action.value]
                         if executed else active_rule.transitions)
                next_state = table[self._latent_state][action.action]
            self._latent_state = next_state
            reward = float(self._latent_state in active_rule.reward_states)
            delay = self._rng.randint(self.config.reward_delay_min, self.config.reward_delay_max)
            due_at = self._step + 1 + delay
            self._reward_queue.append((due_at, action_id, reward, self._step + 1))

        self._step += 1
        self._remaining_budget -= cost
        if self._step >= self.config.max_steps:
            self._finish("horizon_exhausted")
        due_rows = sorted((row for row in self._reward_queue if row[0] <= self._step),
                          key=lambda row: (row[0], row[1]))
        self._reward_queue = [row for row in self._reward_queue if row[0] > self._step]
        feedback = tuple(Feedback(action_id=i, reward=r, generated_at=g,
                                  scheduled_due_at=d, actual_delivered_at=d)
                         for d, i, r, g in due_rows)
        self._evaluator_records.append(EvaluatorRecord(
            self._step, action_id, kind, before, self._latent_state,
            self._fingerprint(active_rule), assigned, requested_value, executed,
            actual_value, cost, budget_before, self._remaining_budget, reward, due_at
        ))
        return self._view(probe_result, feedback)

    def finalize(self) -> tuple[Feedback, ...]:
        """Drain all pending feedback after terminal decision-making; no more actions."""
        if not self._done:
            raise RuntimeError("finalize is available only after episode termination")
        rows = sorted(self._reward_queue, key=lambda row: (row[0], row[1]))
        self._reward_queue.clear()
        terminal_step = self._terminal_step if self._terminal_step is not None else self._step
        return tuple(
            Feedback(action_id=i, reward=r, generated_at=g,
                     scheduled_due_at=d, actual_delivered_at=d,
                     terminal_drain_delay=max(0, d - terminal_step))
            for d, i, r, g in rows
        )

    def evaluator_records(self) -> tuple[EvaluatorRecord, ...]:
        """Return private audit records to the trusted harness."""
        return tuple(self._evaluator_records)

    def evaluator_change_labels(self) -> tuple[object, ...]:
        """Return schedule ground truth to the trusted harness, never to AgentView."""
        if self._schedule is None:
            return ()
        return self._schedule.evaluator_labels()

    @property
    def done(self) -> bool:
        return self._done

    @property
    def terminal_reason(self) -> str | None:
        return self._terminal_reason
