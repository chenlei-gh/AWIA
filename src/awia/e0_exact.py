"""Exact finite-horizon evaluator for the deterministic, fully observed E0 subcase.

This is a mathematical reference only. It is not an agent component and does not
solve the partially observed, hidden-mechanism E0 problem.
"""
from __future__ import annotations

from dataclasses import dataclass

from .e0 import E0Rule


@dataclass(frozen=True)
class E0ExactAnalysis:
    """Backward-induction tables indexed by remaining horizon, state, action."""

    horizon: int
    discount: float
    values: tuple[tuple[float, ...], ...]
    q_values: tuple[tuple[tuple[float, ...], ...], ...]

    def value(self, state: int, remaining: int) -> float:
        self._validate_state_horizon(state, remaining)
        return self.values[remaining][state]

    def q(self, state: int, remaining: int) -> tuple[float, ...]:
        self._validate_state_horizon(state, remaining)
        return self.q_values[remaining][state]

    def greedy_action(self, state: int, remaining: int) -> int:
        """Return the lowest-index maximizing action for deterministic tie-breaking."""
        row = self.q(state, remaining)
        return max(range(len(row)), key=lambda action: (row[action], -action))

    def _validate_state_horizon(self, state: int, remaining: int) -> None:
        if not 0 <= state < len(self.values[0]):
            raise ValueError("state out of range")
        if not 0 <= remaining <= self.horizon:
            raise ValueError("remaining horizon out of range")


def analyze_deterministic_rule(
    rule: E0Rule, horizon: int, *, discount: float = 1.0
) -> E0ExactAnalysis:
    """Compute exact finite-horizon values for the deterministic full-state subcase.

    Reward timing follows E0: a task action first transitions to the next state,
    then generates reward 1 iff that next state is in rule.reward_states.
    Probe/intervention actions, hidden rule uncertainty, stochastic compliance,
    random initial states, and delayed-feedback information states are outside
    this first exact-analysis slice.
    """
    rule.validate()
    if not isinstance(horizon, int) or horizon < 0:
        raise ValueError("horizon must be a non-negative integer")
    if not 0.0 <= discount <= 1.0:
        raise ValueError("discount must be in [0, 1]")

    n_states, n_actions = rule.n_states, rule.n_actions
    values: list[tuple[float, ...]] = [tuple(0.0 for _ in range(n_states))]
    q_values: list[tuple[tuple[float, ...], ...]] = [
        tuple(tuple(0.0 for _ in range(n_actions)) for _ in range(n_states))
    ]

    for remaining in range(1, horizon + 1):
        q_rows: list[tuple[float, ...]] = []
        v_rows: list[float] = []
        previous_values = values[remaining - 1]
        for state in range(n_states):
            action_values = []
            for action in range(n_actions):
                next_state = rule.transitions[state][action]
                reward = float(next_state in rule.reward_states)
                action_values.append(reward + discount * previous_values[next_state])
            row = tuple(action_values)
            q_rows.append(row)
            v_rows.append(max(row))
        q_values.append(tuple(q_rows))
        values.append(tuple(v_rows))

    return E0ExactAnalysis(horizon, float(discount), tuple(values), tuple(q_values))


def state_after_task_history(
    rule: E0Rule, initial_state: int, actions: tuple[int, ...] | list[int]
) -> int:
    """Replay a task-action-only history in the evaluator's known deterministic rule."""
    rule.validate()
    if not 0 <= initial_state < rule.n_states:
        raise ValueError("initial_state out of range")
    state = initial_state
    for action in actions:
        if not 0 <= action < rule.n_actions:
            raise ValueError("task action out of range")
        state = rule.transitions[state][action]
    return state


def q_value_distance(
    analysis: E0ExactAnalysis, state_a: int, state_b: int, remaining: int
) -> float:
    """L-infinity distance between two full-state optimal action-value vectors."""
    qa = analysis.q(state_a, remaining)
    qb = analysis.q(state_b, remaining)
    return max((abs(a - b) for a, b in zip(qa, qb)), default=0.0)


def representative_action_regret(
    analysis: E0ExactAnalysis,
    actual_state: int,
    representative_state: int,
    remaining: int,
) -> float:
    """Regret from using the representative state's greedy action at actual_state."""
    action = analysis.greedy_action(representative_state, remaining)
    actual_q = analysis.q(actual_state, remaining)
    return max(actual_q) - actual_q[action]


def local_two_epsilon_bound_holds(
    analysis: E0ExactAnalysis,
    actual_state: int,
    representative_state: int,
    remaining: int,
    epsilon: float,
    *,
    tolerance: float = 1e-12,
) -> bool:
    """Check the local 2ε result for one state pair and one decision horizon."""
    if epsilon < 0 or tolerance < 0:
        raise ValueError("epsilon and tolerance must be non-negative")
    distance = q_value_distance(analysis, actual_state, representative_state, remaining)
    regret = representative_action_regret(
        analysis, actual_state, representative_state, remaining
    )
    return distance <= epsilon + tolerance and regret <= 2.0 * epsilon + tolerance
