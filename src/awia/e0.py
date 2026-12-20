"""E0 finite-state partially observable environment prototype."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import random
from typing import TypeAlias


@dataclass(frozen=True)
class E0Rule:
    """Private environment mechanism; never pass this object to an agent."""
    transitions: tuple[tuple[int, ...], ...]
    observation_map: tuple[int, ...]
    reward_states: frozenset[int]
    probe_maps: tuple[tuple[int, ...], ...]

    def validate(self) -> None:
        n = len(self.transitions)
        if n < 2 or not self.transitions[0]:
            raise ValueError("rule requires at least two states and one action")
        actions = len(self.transitions[0])
        if any(len(row) != actions for row in self.transitions):
            raise ValueError("transition table must be rectangular")
        if any(not 0 <= x < n for row in self.transitions for x in row):
            raise ValueError("transition target out of range")
        if len(self.observation_map) != n:
            raise ValueError("observation map must cover every state")
        if any(not 0 <= x < n for x in self.reward_states):
            raise ValueError("reward state out of range")
        if any(len(m) != n for m in self.probe_maps):
            raise ValueError("probe maps must cover every state")

    @property
    def n_states(self) -> int:
        return len(self.transitions)

    @property
    def n_actions(self) -> int:
        return len(self.transitions[0])


def generate_rule(seed: int, *, n_states: int = 8, n_actions: int = 3,
                  n_observation_symbols: int = 4, n_probe_channels: int = 2) -> E0Rule:
    """Generate a deterministic, strongly connected finite-state rule."""
    if n_states < 2 or n_actions < 1:
        raise ValueError("n_states >= 2 and n_actions >= 1 are required")
    if not 1 <= n_observation_symbols <= n_states or n_probe_channels < 0:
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
    rule = E0Rule(transitions, observations, reward_states, probes)
    rule.validate()
    return rule


@dataclass(frozen=True)
class E0Config:
    max_steps: int = 40
    initial_state: int | None = None
    reward_delay_min: int = 0
    reward_delay_max: int = 0
    intervention_compliance: float = 1.0
    task_action_cost: float = 1.0
    probe_cost: float = 1.0
    intervention_cost: float = 1.0

    def validate(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive")
        if self.reward_delay_min < 0 or self.reward_delay_max < self.reward_delay_min:
            raise ValueError("invalid reward delay range")
        if not 0 <= self.intervention_compliance <= 1:
            raise ValueError("intervention_compliance must be in [0, 1]")
        if min(self.task_action_cost, self.probe_cost, self.intervention_cost) < 0:
            raise ValueError("action costs must be non-negative")


@dataclass(frozen=True)
class Feedback:
    action_id: int
    reward: float
    generated_at: int
    delivered_at: int


@dataclass(frozen=True)
class AgentView:
    """Only agent-visible fields; no hidden state, rule, seed, or evaluator data."""
    observation: int
    probe_result: int | None
    feedback: tuple[Feedback, ...]
    step: int
    remaining_steps: int
    remaining_interaction_budget: float


@dataclass(frozen=True)
class TaskAction:
    action: int


@dataclass(frozen=True)
class ProbeAction:
    channel: int


@dataclass(frozen=True)
class InterveneAction:
    target_state: int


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
    intervention_executed: bool | None
    reward_generated: float | None
    reward_due_at: int | None


class E0Environment:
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
        self._rng = random.Random(seed)
        self._initial_state = (self.config.initial_state if self.config.initial_state is not None
                               else self._rng.randrange(rule.n_states))
        self._latent_state = self._initial_state
        self._step = self._action_id = 0
        self._reward_queue: list[tuple[int, Feedback]] = []
        self._evaluator_records: list[EvaluatorRecord] = []
        self._remaining_budget = self._initial_budget()
        self._rule_fingerprint = self._fingerprint(rule)
        self._done = False

    @staticmethod
    def _fingerprint(rule: E0Rule) -> str:
        payload = {
            "transitions": rule.transitions,
            "observation_map": rule.observation_map,
            "reward_states": sorted(rule.reward_states),
            "probe_maps": rule.probe_maps,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _initial_budget(self) -> float:
        return float(self.config.max_steps) * max(
            self.config.task_action_cost, self.config.probe_cost, self.config.intervention_cost
        )

    def _active_rule(self, step: int | None = None) -> E0Rule:
        """Return the harness-selected rule for a zero-based action step."""
        index = self._step if step is None else step
        if self._schedule is None:
            return self.rule
        return self._schedule.rule_at(index)

    def _view(self, probe_result: int | None = None,
              feedback: tuple[Feedback, ...] = ()) -> AgentView:
        active_rule = self._active_rule()
        return AgentView(
            observation=active_rule.observation_map[self._latent_state],
            probe_result=probe_result,
            feedback=feedback,
            step=self._step,
            remaining_steps=max(0, self.config.max_steps - self._step),
            remaining_interaction_budget=self._remaining_budget,
        )

    def reset(self) -> AgentView:
        """Reset this instance to its episode's initial state."""
        self._latent_state = self._initial_state
        self._step = self._action_id = 0
        self._reward_queue.clear()
        self._evaluator_records.clear()
        self._remaining_budget = self._initial_budget()
        self._done = False
        return self._view()

    def step(self, action: Action) -> AgentView:
        if self._done:
            raise RuntimeError("episode is finished")
        if self._step >= self.config.max_steps:
            self._done = True
            raise RuntimeError("episode step budget exhausted")
        active_rule = self._active_rule(self._step)
        if isinstance(action, TaskAction) and not 0 <= action.action < active_rule.n_actions:
            raise ValueError("task action out of range")
        if isinstance(action, ProbeAction) and not 0 <= action.channel < len(active_rule.probe_maps):
            raise ValueError("probe channel out of range")
        if isinstance(action, InterveneAction) and not 0 <= action.target_state < active_rule.n_states:
            raise ValueError("intervention target out of range")
        if not isinstance(action, (TaskAction, ProbeAction, InterveneAction)):
            raise TypeError("unsupported action type")

        self._action_id += 1
        action_id, before = self._action_id, self._latent_state
        probe_result = reward = due_at = None
        assigned = isinstance(action, InterveneAction)
        executed = None

        if isinstance(action, TaskAction):
            self._latent_state = active_rule.transitions[self._latent_state][action.action]
            reward = float(self._latent_state in active_rule.reward_states)
            delay = self._rng.randint(self.config.reward_delay_min, self.config.reward_delay_max)
            due_at = self._step + 1 + delay
            self._reward_queue.append((due_at, Feedback(action_id, reward, self._step + 1, due_at)))
            cost, kind = self.config.task_action_cost, "task"
        elif isinstance(action, ProbeAction):
            probe_result = active_rule.probe_maps[action.channel][self._latent_state]
            cost, kind = self.config.probe_cost, "probe"
        else:
            executed = self._rng.random() < self.config.intervention_compliance
            if executed:
                self._latent_state = action.target_state
            cost, kind = self.config.intervention_cost, "intervention"

        self._step += 1
        self._remaining_budget = max(0.0, self._remaining_budget - cost)
        self._done = self._step >= self.config.max_steps
        due = tuple(item for when, item in self._reward_queue if when <= self._step)
        self._reward_queue = [(when, item) for when, item in self._reward_queue if when > self._step]
        self._evaluator_records.append(EvaluatorRecord(
            self._step, action_id, kind, before, self._latent_state,
            self._fingerprint(active_rule),
            assigned, executed, reward, due_at
        ))
        return self._view(probe_result, due)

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
