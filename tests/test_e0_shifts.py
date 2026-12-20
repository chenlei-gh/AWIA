import pytest

from awia.e0 import E0Rule
from awia.e0_shifts import E0RuleSchedule, E0ShiftEvent, rule_digest


def make_rule(transitions, observation_map, reward_states, probe_maps,
              intervention_transitions=(), n_observation_symbols=None,
              probe_output_cardinalities=None):
    return E0Rule(
        transitions=transitions,
        observation_map=observation_map,
        reward_states=reward_states,
        probe_maps=probe_maps,
        intervention_transitions=intervention_transitions,
        n_observation_symbols=(max(observation_map) + 1 if n_observation_symbols is None
                               else n_observation_symbols),
        probe_output_cardinalities=(
            tuple(max(mapping) + 1 for mapping in probe_maps)
            if probe_output_cardinalities is None else probe_output_cardinalities
        ),
    )


def base_rule():
    return make_rule(
        transitions=((1, 2), (0, 2), (2, 1), (3, 0)),
        observation_map=(0, 0, 1, 1),
        reward_states=frozenset({2}),
        probe_maps=((0, 1, 0, 1),),
        n_observation_symbols=2,
        probe_output_cardinalities=(2,),
    )


def test_transition_structure_shift_changes_only_transition_table():
    before = base_rule()
    after = make_rule(((3, 2), (0, 2), (2, 1), (3, 0)),
                   before.observation_map, before.reward_states, before.probe_maps, before.intervention_transitions,
                   before.n_observation_symbols, before.probe_output_cardinalities)
    event = E0ShiftEvent(3, "transition_structure", before, after)
    event.validate()
    assert before.observation_map == after.observation_map
    assert before.reward_states == after.reward_states
    assert before.probe_maps == after.probe_maps
    assert before.transitions != after.transitions


def test_observation_shift_changes_only_observation_mapping():
    before = base_rule()
    after = make_rule(before.transitions, (1, 0, 1, 1),
                   before.reward_states, before.probe_maps)
    E0ShiftEvent(2, "observation_mapping", before, after).validate()


def test_reward_shift_changes_only_reward_objective():
    before = base_rule()
    after = make_rule(before.transitions, before.observation_map,
                   frozenset({1}), before.probe_maps, before.intervention_transitions,
                   before.n_observation_symbols, before.probe_output_cardinalities)
    E0ShiftEvent(4, "reward_objective", before, after).validate()


@pytest.mark.parametrize("component", [
    "transition_structure", "observation_mapping", "reward_objective"
])
def test_each_shift_rejects_changes_to_an_unrelated_component(component):
    before = base_rule()
    if component == "transition_structure":
        after = make_rule(before.transitions, (1, 0, 1, 1),
                       before.reward_states, before.probe_maps)
    elif component == "observation_mapping":
        after = make_rule(((3, 2), (0, 2), (2, 1), (3, 0)),
                       before.observation_map, before.reward_states, before.probe_maps,
                       before.intervention_transitions, before.n_observation_symbols,
                       before.probe_output_cardinalities)
    else:
        after = make_rule(((3, 2), (0, 2), (2, 1), (3, 0)), before.observation_map,
                       frozenset({1}), before.probe_maps)
    with pytest.raises(ValueError):
        E0ShiftEvent(1, component, before, after).validate()


def test_schedule_switches_at_zero_based_onset_and_is_reproducible():
    before = base_rule()
    after = make_rule(before.transitions, (1, 0, 1, 1),
                   before.reward_states, before.probe_maps)
    event = E0ShiftEvent(3, "observation_mapping", before, after)
    schedule = E0RuleSchedule(before, (event,))
    assert schedule.rule_at(0) == before
    assert schedule.rule_at(2) == before
    assert schedule.rule_at(3) == after
    assert schedule.rule_at(9) == after
    assert schedule == E0RuleSchedule(before, (event,))


def test_schedule_requires_chained_before_rule_and_unique_onsets():
    a = base_rule()
    b = make_rule(a.transitions, (1, 0, 1, 1), a.reward_states, a.probe_maps)
    c = make_rule(a.transitions, a.observation_map, frozenset({1}), a.probe_maps)
    event1 = E0ShiftEvent(2, "observation_mapping", a, b)
    event2 = E0ShiftEvent(5, "reward_objective", a, c)
    with pytest.raises(ValueError):
        E0RuleSchedule(a, (event1, event2)).validate()
    with pytest.raises(ValueError):
        E0RuleSchedule(a, (event1, E0ShiftEvent(2, "reward_objective", b, c))).validate()


def test_evaluator_labels_are_ground_truth_and_stable_digests():
    before = base_rule()
    after = make_rule(before.transitions, (1, 0, 1, 1),
                   before.reward_states, before.probe_maps)
    schedule = E0RuleSchedule(before, (E0ShiftEvent(7, "observation_mapping", before, after),))
    labels = schedule.evaluator_labels()
    assert len(labels) == 1
    assert labels[0].onset_step == 7
    assert labels[0].component == "observation_mapping"
    assert labels[0].old_digest == rule_digest(before)
    assert labels[0].new_digest == rule_digest(after)


def test_invalid_step_and_negative_onset_are_rejected():
    with pytest.raises(ValueError):
        E0RuleSchedule(base_rule()).rule_at(-1)
    with pytest.raises(ValueError):
        E0ShiftEvent(-1, "reward_objective", base_rule(), base_rule()).validate()


def test_schedule_does_not_mutate_agent_view_contract():
    from awia.e0 import AgentView
    assert {field.name for field in __import__("dataclasses").fields(AgentView)} == {
        "observation", "probe_result", "feedback", "step", "remaining_steps",
        "remaining_interaction_budget"
    }

def test_environment_applies_shift_at_zero_based_boundary_without_agent_label_leak():
    from dataclasses import fields
    from awia.e0 import E0Config, E0Environment, TaskAction

    before = make_rule(
        transitions=((1, 0), (1, 0), (2, 0), (3, 0)),
        observation_map=(0, 0, 1, 1),
        reward_states=frozenset({3}),
        probe_maps=(),
        n_observation_symbols=2,
        probe_output_cardinalities=(),
    )
    after = make_rule(
        transitions=before.transitions,
        observation_map=(1, 1, 0, 0),
        reward_states=before.reward_states,
        probe_maps=before.probe_maps,
        n_observation_symbols=before.n_observation_symbols,
        probe_output_cardinalities=before.probe_output_cardinalities,
    )
    schedule = E0RuleSchedule(
        before, (E0ShiftEvent(1, "observation_mapping", before, after),)
    )
    env = E0Environment(
        before, E0Config(initial_state=0, max_steps=3), seed=12, schedule=schedule
    )
    assert env.reset().observation == 0
    view = env.step(TaskAction(0))
    assert view.observation == 1
    assert env.evaluator_records()[0].rule_fingerprint == rule_digest(before)
    env.step(TaskAction(0))
    assert env.evaluator_records()[1].rule_fingerprint == rule_digest(after)
    assert env.evaluator_change_labels() == schedule.evaluator_labels()
    assert {field.name for field in fields(view)} == {
        "observation", "probe_result", "feedback", "step", "remaining_steps",
        "remaining_interaction_budget"
    }


def test_environment_uses_new_reward_objective_only_after_change_boundary():
    from awia.e0 import E0Config, E0Environment, TaskAction

    before = make_rule(
        transitions=((1, 0), (2, 1), (2, 0), (3, 0)),
        observation_map=(0, 0, 1, 1),
        reward_states=frozenset({3}),
        probe_maps=(),
    )
    after = make_rule(
        transitions=before.transitions,
        observation_map=before.observation_map,
        reward_states=frozenset({2}),
        probe_maps=before.probe_maps,
    )
    schedule = E0RuleSchedule(
        before, (E0ShiftEvent(1, "reward_objective", before, after),)
    )
    env = E0Environment(
        before, E0Config(initial_state=0, max_steps=3), seed=13, schedule=schedule
    )
    first = env.step(TaskAction(0))
    assert first.feedback[0].reward == 0.0
    second = env.step(TaskAction(0))
    assert second.feedback[0].reward == 1.0
    assert env.evaluator_records()[0].reward_generated == 0.0
    assert env.evaluator_records()[1].reward_generated == 1.0


def test_environment_applies_transition_structure_shift_to_boundary_action():
    from awia.e0 import E0Config, E0Environment, TaskAction

    before = make_rule(
        transitions=((1, 0), (1, 0), (2, 0), (3, 0)),
        observation_map=(0, 0, 1, 1),
        reward_states=frozenset({3}),
        probe_maps=(),
    )
    after = make_rule(
        transitions=((2, 0), (1, 0), (2, 0), (3, 0)),
        observation_map=before.observation_map,
        reward_states=before.reward_states,
        probe_maps=before.probe_maps,
    )
    schedule = E0RuleSchedule(
        before, (E0ShiftEvent(0, "transition_structure", before, after),)
    )
    env = E0Environment(
        before, E0Config(initial_state=0, max_steps=2), seed=14, schedule=schedule
    )
    env.reset()
    env.step(TaskAction(0))
    assert env.evaluator_records()[0].latent_state_after == 2
    assert env.evaluator_records()[0].rule_fingerprint == rule_digest(after)



def test_schedule_validates_once_at_construction(monkeypatch):
    calls = 0
    original = E0RuleSchedule.validate
    def counted(self):
        nonlocal calls
        calls += 1
        return original(self)
    monkeypatch.setattr(E0RuleSchedule, "validate", counted)
    schedule = E0RuleSchedule(base_rule())
    assert calls == 1
    for step in range(10):
        schedule.rule_at(step)
    schedule.evaluator_labels()
    assert calls == 1


def test_schedule_rejects_mutable_event_container():
    with pytest.raises(ValueError):
        E0RuleSchedule(base_rule(), [E0ShiftEvent(1, "reward_objective",
                                                 base_rule(), make_rule(
                                                     base_rule().transitions,
                                                     base_rule().observation_map,
                                                     frozenset({1}),
                                                     base_rule().probe_maps))])


def test_schedule_rejects_non_rule_initial_value():
    with pytest.raises(ValueError):
        E0RuleSchedule(None)  # type: ignore[arg-type]


def test_shift_event_rejects_non_rule_payloads():
    with pytest.raises(ValueError):
        E0ShiftEvent(0, "reward_objective", None, base_rule()).validate()
