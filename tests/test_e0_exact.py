import pytest

from awia.e0 import E0Rule
from awia.e0_exact import (
    analyze_deterministic_rule,
    local_two_epsilon_bound_holds,
    q_value_distance,
    representative_action_regret,
    state_after_task_history,
)


def make_rule(transitions, observation_map, reward_states, probe_maps,
              n_observation_symbols=None, probe_output_cardinalities=None):
    return E0Rule(
        transitions=transitions,
        observation_map=observation_map,
        reward_states=reward_states,
        probe_maps=probe_maps,
        n_observation_symbols=(max(observation_map) + 1 if n_observation_symbols is None
                               else n_observation_symbols),
        probe_output_cardinalities=(
            tuple(max(mapping) + 1 for mapping in probe_maps)
            if probe_output_cardinalities is None else probe_output_cardinalities
        ),
    )


def two_state_rule():
    return make_rule(
        transitions=((0, 1), (1, 0)),
        observation_map=(0, 0),
        reward_states=frozenset({1}),
        probe_maps=(),
        n_observation_symbols=1,
        probe_output_cardinalities=(),
    )


def test_two_state_two_step_values_match_hand_calculation():
    analysis = analyze_deterministic_rule(two_state_rule(), 2)
    assert analysis.value(0, 1) == 1.0
    assert analysis.value(1, 1) == 1.0
    assert analysis.q(0, 2) == (1.0, 2.0)
    assert analysis.q(1, 2) == (2.0, 1.0)
    assert analysis.value(0, 2) == 2.0
    assert analysis.value(1, 2) == 2.0


def test_zero_horizon_has_zero_value_and_q_values():
    analysis = analyze_deterministic_rule(two_state_rule(), 0)
    assert analysis.value(0, 0) == 0.0
    assert analysis.q(1, 0) == (0.0, 0.0)


def test_task_history_replay_matches_transition_table():
    rule = two_state_rule()
    assert state_after_task_history(rule, 0, [1, 0, 1]) == 0


def test_q_value_distance_is_symmetric_and_detects_decision_difference():
    analysis = analyze_deterministic_rule(two_state_rule(), 2)
    assert q_value_distance(analysis, 0, 1, 2) == 1.0
    assert q_value_distance(analysis, 1, 0, 2) == 1.0


def test_q_equivalent_states_have_zero_distance():
    rule = make_rule(
        transitions=((0, 1), (1, 2), (1, 2)),
        observation_map=(0, 0, 0),
        reward_states=frozenset({2}),
        probe_maps=(),
    )
    analysis = analyze_deterministic_rule(rule, 3)
    assert q_value_distance(analysis, 1, 2, 3) == 0.0


def test_local_two_epsilon_bound_holds_for_hand_solvable_pair():
    analysis = analyze_deterministic_rule(two_state_rule(), 2)
    regret = representative_action_regret(analysis, 1, 0, 2)
    assert regret == 1.0
    assert local_two_epsilon_bound_holds(analysis, 1, 0, 2, epsilon=1.0)


def test_invalid_horizon_discount_state_and_action_are_rejected():
    with pytest.raises(ValueError):
        analyze_deterministic_rule(two_state_rule(), -1)
    with pytest.raises(ValueError):
        analyze_deterministic_rule(two_state_rule(), 1, discount=1.1)
    analysis = analyze_deterministic_rule(two_state_rule(), 1)
    with pytest.raises(ValueError):
        analysis.value(4, 1)
    with pytest.raises(ValueError):
        analysis.q(0, 2)
    with pytest.raises(ValueError):
        state_after_task_history(two_state_rule(), 0, [2])


def test_negative_epsilon_is_rejected():
    analysis = analyze_deterministic_rule(two_state_rule(), 1)
    with pytest.raises(ValueError):
        local_two_epsilon_bound_holds(analysis, 0, 1, 1, epsilon=-0.1)
