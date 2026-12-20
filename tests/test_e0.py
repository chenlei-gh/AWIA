from dataclasses import fields
import pytest
from awia.e0 import AgentView, E0Config, E0Environment, E0Rule, InterveneAction, ProbeAction, TaskAction, generate_rule


def tiny_rule():
    base = E0Rule(
        transitions=((1, 2), (0, 2), (2, 1), (3, 0)),
        observation_map=(0, 0, 1, 1),
        reward_states=frozenset({2}),
        probe_maps=((0, 1, 0, 1), (0, 0, 1, 1)),
        intervention_transitions=(((2, 2), (0, 2), (2, 1), (3, 0)),),
        n_observation_symbols=2,
        probe_output_cardinalities=(2, 2),
    )
    return base


def test_rule_generation_is_deterministic_and_valid():
    assert generate_rule(17) == generate_rule(17)
    assert generate_rule(17) != generate_rule(18)
    generate_rule(17).validate()


def test_observation_aliases_hide_distinct_latent_states():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0), seed=1)
    view = env.reset()
    assert view.observation == 0
    assert tiny_rule().observation_map[1] == view.observation
    assert not hasattr(view, "latent_state")
    assert not hasattr(view, "rule_fingerprint")


def test_probe_returns_channel_value_without_revealing_state_or_rule():
    env = E0Environment(tiny_rule(), E0Config(initial_state=2), seed=2)
    view = env.step(ProbeAction(0))
    assert view.probe_result == 0
    assert isinstance(view, AgentView)
    assert {f.name for f in fields(view)} == {
        "observation", "probe_result", "feedback", "step", "remaining_steps",
        "remaining_interaction_budget"
    }


def test_intervention_assigns_control_variable_not_hidden_state():
    rule = tiny_rule()
    env = E0Environment(rule, E0Config(initial_state=0), seed=3)
    env.step(InterveneAction(action=0, value=0))
    record = env.evaluator_records()[0]
    assert record.intervention_assigned
    assert record.intervention_requested_value == 0
    assert record.intervention_executed is True
    assert record.intervention_actual_value == 0
    assert record.latent_state_after == rule.intervention_transitions[0][0][0]
    assert record.latent_state_after != 3


def test_noncompliance_uses_natural_transition_not_state_reset():
    rule = tiny_rule()
    env = E0Environment(rule, E0Config(initial_state=0, intervention_compliance=0.0), seed=3)
    env.step(InterveneAction(action=0, value=0))
    record = env.evaluator_records()[0]
    assert record.intervention_executed is False
    assert record.intervention_actual_value is None
    assert record.latent_state_after == rule.transitions[0][0]


def test_intervention_cost_includes_task_and_assignment():
    env = E0Environment(tiny_rule(), E0Config(interaction_budget=3,
        task_action_cost=1, intervention_cost=2), seed=4)
    view = env.step(InterveneAction(action=0, value=0))
    assert view.remaining_interaction_budget == 0
    record = env.evaluator_records()[0]
    assert record.action_cost == 3
    assert record.remaining_budget_before == 3
    assert record.remaining_budget_after == 0


def test_budget_exhaustion_rejects_action_without_advancing_state_or_step():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, interaction_budget=0,
        task_action_cost=1), seed=5)
    view = env.step(TaskAction(0))
    assert env.done
    assert env.terminal_reason == "interaction_budget_exhausted"
    assert view.step == 0
    assert view.observation == tiny_rule().observation_map[0]
    assert env.evaluator_records() == ()


def test_zero_cost_action_is_allowed_with_zero_budget():
    env = E0Environment(tiny_rule(), E0Config(interaction_budget=0,
        task_action_cost=0, max_steps=1), seed=6)
    view = env.step(TaskAction(0))
    assert view.step == 1
    assert env.done
    assert env.terminal_reason == "horizon_exhausted"


def test_delayed_feedback_is_not_visible_before_due_step():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=5,
        reward_delay_min=2, reward_delay_max=2), seed=7)
    assert env.step(TaskAction(0)).feedback == ()
    assert env.step(TaskAction(0)).feedback == ()
    feedback = env.step(TaskAction(0)).feedback[0]
    assert feedback.generated_at == 1
    assert feedback.scheduled_due_at == feedback.actual_delivered_at == 3
    assert feedback.action_id == 1


def test_terminal_finalize_drains_pending_feedback_at_original_due_time():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=1,
        reward_delay_min=3, reward_delay_max=3), seed=8)
    env.step(TaskAction(0))
    assert env.done
    drained = env.finalize()
    assert len(drained) == 1
    assert drained[0].generated_at == 1
    assert drained[0].scheduled_due_at == drained[0].actual_delivered_at == 4
    assert drained[0].terminal_drain_delay == 3
    assert env.finalize() == ()


def test_finalize_is_not_available_before_terminal():
    env = E0Environment(tiny_rule(), E0Config(max_steps=2), seed=9)
    with pytest.raises(RuntimeError):
        env.finalize()


def test_episode_horizon_and_action_validation():
    env = E0Environment(tiny_rule(), E0Config(max_steps=1), seed=10)
    env.step(TaskAction(0))
    assert env.done
    with pytest.raises(RuntimeError):
        env.step(TaskAction(0))
    with pytest.raises(ValueError):
        E0Environment(tiny_rule(), E0Config(initial_state=9))
    with pytest.raises(ValueError):
        env = E0Environment(tiny_rule(), E0Config(max_steps=3), seed=11)
        env.step(TaskAction(99))


def test_rule_validation_rejects_ragged_transition_table():
    bad = E0Rule(((0, 1), (1,)), (0, 1), frozenset({0}), ())
    with pytest.raises(ValueError):
        bad.validate()


def test_evaluator_records_are_separate_from_agent_view():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0), seed=12)
    view = env.step(InterveneAction(action=0, value=0))
    assert isinstance(view, AgentView)
    assert not hasattr(view, "evaluator_records")
    record = env.evaluator_records()[0]
    assert record.rule_fingerprint and record.latent_state_before == 0
    assert record.latent_state_after == 2


def test_delayed_feedback_is_delivered_once_only():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=6,
        reward_delay_min=1, reward_delay_max=1), seed=13)
    env.step(TaskAction(0))
    assert len(env.step(TaskAction(0)).feedback) == 1
    assert all(x.action_id != 1 for x in env.step(TaskAction(0)).feedback)


def test_generated_transition_graph_is_strongly_connected():
    rule = generate_rule(23, n_states=12, n_actions=3)
    for start in range(rule.n_states):
        reached, frontier = {start}, [start]
        while frontier:
            for nxt in rule.transitions[frontier.pop()]:
                if nxt not in reached:
                    reached.add(nxt)
                    frontier.append(nxt)
    assert len(reached) == rule.n_states


def test_invalid_rule_generation_arguments_are_rejected():
    with pytest.raises(ValueError):
        generate_rule(1, n_states=1)
    with pytest.raises(ValueError):
        generate_rule(1, n_states=4, n_observation_symbols=5)
    with pytest.raises(ValueError):
        generate_rule(True)


def test_config_rejects_bool_nan_infinity_and_negative_costs():
    with pytest.raises(ValueError):
        E0Config(max_steps=True).validate()
    with pytest.raises(ValueError):
        E0Config(interaction_budget=-1).validate()
    for field in ("task_action_cost", "probe_cost", "intervention_cost"):
        with pytest.raises(ValueError):
            E0Config(**{field: -1}).validate()
    with pytest.raises(ValueError):
        E0Config(task_action_cost=True).validate()
    with pytest.raises(ValueError):
        E0Config(intervention_compliance=float("nan")).validate()
    with pytest.raises(ValueError):
        E0Config(intervention_compliance=float("inf")).validate()


def test_reset_clears_episode_state_and_evaluator_history():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=3), seed=14)
    env.step(TaskAction(0))
    assert env.evaluator_records()
    view = env.reset()
    assert view.step == 0
    assert view.observation == tiny_rule().observation_map[0]
    assert not env.evaluator_records()
    assert env.step(TaskAction(0)).step == 1


def test_rule_validation_rejects_outputs_outside_declared_domains():
    bad_observation = E0Rule(
        transitions=((0,), (1,)), observation_map=(0, 2),
        reward_states=frozenset({1}), probe_maps=(),
        n_observation_symbols=2, probe_output_cardinalities=(),
    )
    with pytest.raises(ValueError):
        bad_observation.validate()
    bad_probe = E0Rule(
        transitions=((0,), (1,)), observation_map=(0, 1),
        reward_states=frozenset({1}), probe_maps=((0, 2),),
        n_observation_symbols=2, probe_output_cardinalities=(2,),
    )
    with pytest.raises(ValueError):
        bad_probe.validate()
    missing_domain = E0Rule(
        transitions=((0,), (1,)), observation_map=(0, 1),
        reward_states=frozenset({1}), probe_maps=(),
    )
    with pytest.raises(ValueError):
        missing_domain.validate()


@pytest.mark.parametrize("changes", [
    {"transitions": [[0], [1]]},
    {"transitions": ((0,), [1])},
    {"observation_map": [0, 1]},
    {"reward_states": {1}},
    {"probe_maps": [[0, 1]]},
    {"intervention_transitions": [[[0], [1]]]},
    {"probe_output_cardinalities": [2]},
])
def test_rule_validation_rejects_mutable_nested_containers(changes):
    values = {
        "transitions": ((0,), (1,)),
        "observation_map": (0, 1),
        "reward_states": frozenset({1}),
        "probe_maps": ((0, 1),),
        "intervention_transitions": (),
        "n_observation_symbols": 2,
        "probe_output_cardinalities": (2,),
    }
    values.update(changes)
    with pytest.raises(ValueError):
        E0Rule(**values).validate()


def test_budget_terminal_finalize_drains_pending_feedback_without_extra_action():
    env = E0Environment(
        tiny_rule(),
        E0Config(initial_state=0, max_steps=5, interaction_budget=1,
                 task_action_cost=1, reward_delay_min=3, reward_delay_max=3),
        seed=31,
    )
    first = env.step(TaskAction(0))
    assert first.step == 1
    assert first.feedback == ()
    before = env.evaluator_records()[0].latent_state_after
    terminal = env.step(TaskAction(0))
    assert env.done
    assert env.terminal_reason == "interaction_budget_exhausted"
    assert terminal.step == 1
    assert env.evaluator_records()[0].latent_state_after == before
    drained = env.finalize()
    assert len(drained) == 1
    assert drained[0].action_id == 1
    assert drained[0].scheduled_due_at == 4
    assert drained[0].actual_delivered_at == 4
    assert drained[0].terminal_drain_delay == 3
