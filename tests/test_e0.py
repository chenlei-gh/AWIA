from dataclasses import fields
import pytest
from awia.e0 import AgentView, E0Config, E0Environment, E0Rule, InterveneAction, ProbeAction, TaskAction, generate_rule


def tiny_rule():
    return E0Rule(
        transitions=((1, 2), (0, 2), (2, 1), (3, 0)),
        observation_map=(0, 0, 1, 1),
        reward_states=frozenset({2}),
        probe_maps=((0, 1, 0, 1), (0, 0, 1, 1)),
    )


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


def test_intervention_assignment_and_execution_are_separate():
    rule = tiny_rule()
    compliant = E0Environment(rule, E0Config(initial_state=0, intervention_compliance=1.0), seed=3)
    noncompliant = E0Environment(rule, E0Config(initial_state=0, intervention_compliance=0.0), seed=3)
    compliant.step(InterveneAction(3))
    noncompliant.step(InterveneAction(3))
    c, n = compliant.evaluator_records()[0], noncompliant.evaluator_records()[0]
    assert c.intervention_assigned and c.intervention_executed is True
    assert n.intervention_assigned and n.intervention_executed is False
    assert c.latent_state_after == 3 and n.latent_state_after == 0


def test_delayed_feedback_is_not_visible_before_due_step():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=5,
        reward_delay_min=2, reward_delay_max=2), seed=4)
    assert env.step(TaskAction(0)).feedback == ()
    assert env.step(TaskAction(0)).feedback == ()
    feedback = env.step(TaskAction(0)).feedback[0]
    assert feedback.generated_at == 1 and feedback.delivered_at == 3
    assert feedback.action_id == 1


def test_immediate_feedback_arrives_after_generating_action():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0), seed=5)
    feedback = env.step(TaskAction(0)).feedback
    assert len(feedback) == 1
    assert feedback[0].generated_at == feedback[0].delivered_at == 1


def test_episode_budget_and_action_validation():
    env = E0Environment(tiny_rule(), E0Config(max_steps=1), seed=6)
    env.step(TaskAction(0))
    assert env.done
    with pytest.raises(RuntimeError):
        env.step(TaskAction(0))
    with pytest.raises(ValueError):
        E0Environment(tiny_rule(), E0Config(initial_state=9))
    with pytest.raises(ValueError):
        env = E0Environment(tiny_rule(), E0Config(max_steps=3), seed=7)
        env.step(TaskAction(99))


def test_rule_validation_rejects_ragged_transition_table():
    bad = E0Rule(((0, 1), (1,)), (0, 1), frozenset({0}), ())
    with pytest.raises(ValueError):
        bad.validate()


def test_evaluator_records_are_separate_from_agent_view():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0), seed=8)
    view = env.step(InterveneAction(2))
    assert isinstance(view, AgentView)
    assert not hasattr(view, "evaluator_records")
    record = env.evaluator_records()[0]
    assert record.rule_fingerprint and record.latent_state_before == 0
    assert record.latent_state_after == 2


def test_delayed_feedback_is_delivered_once_only():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=6,
        reward_delay_min=1, reward_delay_max=1), seed=9)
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


def test_reset_clears_episode_state_and_evaluator_history():
    env = E0Environment(tiny_rule(), E0Config(initial_state=0, max_steps=3), seed=10)
    env.step(TaskAction(0))
    assert env.evaluator_records()
    view = env.reset()
    assert view.step == 0
    assert view.observation == tiny_rule().observation_map[0]
    assert not env.evaluator_records()
    assert env.step(TaskAction(0)).step == 1
}
