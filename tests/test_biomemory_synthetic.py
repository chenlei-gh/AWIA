import json

import pytest

from awia.biomemory_synthetic import (
    SyntheticConfig,
    _mechanism_parameters,
    generate_dataset,
    generate_world,
    validate_agent_visible,
)


def test_world_generation_is_deterministic_for_fixed_seed():
    config = SyntheticConfig(episodes_per_world=40)
    left = generate_world(seed=7, config=config, mechanism="M1")
    right = generate_world(seed=7, config=config, mechanism="M1")
    assert left.agent_events == right.agent_events
    assert left.evaluator_records == right.evaluator_records
    assert left.audit_record == right.audit_record


def test_agent_stream_does_not_contain_evaluator_truth():
    world = generate_world(
        seed=8,
        config=SyntheticConfig(episodes_per_world=40),
        mechanism="M2",
    )
    validate_agent_visible(world.agent_events)
    serialized = json.dumps(world.agent_events)
    for forbidden in ("M1", "M2", "latent_z", "direct_causal_effect", '"seed"'):
        assert forbidden not in serialized
    assert world.evaluator_records[0]["mechanism_id"] == "M2"


def test_m1_and_m2_have_matching_observational_moments():
    m1 = _mechanism_parameters("M1", 0.30)
    m2 = _mechanism_parameters("M2", 0.30)
    assert m1["observational_covariance_xy"] == m2["observational_covariance_xy"]
    assert m1["observational_variance_x"] == m2["observational_variance_x"]
    assert m1["observational_variance_y"] == m2["observational_variance_y"]
    assert m1["beta"] == pytest.approx(0.30)
    assert m2["beta"] == 0.0
    assert m1["gamma"] == 0.0
    assert m2["gamma"] == pytest.approx(0.375)


def test_random_intervention_has_different_direct_effect_under_m1_and_m2():
    config = SyntheticConfig(
        episodes_per_world=80,
        intervention_probability=1.0,
        compliance_probability=1.0,
        environment_shift_fraction=None,
        simulation_every=0,
    )
    m1 = generate_world(seed=9, config=config, mechanism="M1")
    m2 = generate_world(seed=9, config=config, mechanism="M2")
    assert all(row["direct_causal_effect"] == pytest.approx(0.30) for row in m1.evaluator_records)
    assert all(row["direct_causal_effect"] == 0.0 for row in m2.evaluator_records)


def test_rare_noncompliance_is_preserved_separately_from_assignment():
    world = generate_world(
        seed=10,
        config=SyntheticConfig(episodes_per_world=80, simulation_every=0),
        mechanism="M1",
    )
    exceptions = [row for row in world.evaluator_records if row["rare_noncompliance"]]
    assert exceptions
    assert all(row["intervention_assigned"] for row in exceptions)
    assert all(not row["intervention_executed"] for row in exceptions)
    action_events = {
        event["episode_id"]: event
        for event in world.agent_events
        if event["event_type"] == "action"
    }
    for row in exceptions:
        status = action_events[row["episode_id"]]["payload"]["execution_status"]
        assert status in {"not_executed", "unknown"}


def test_z_is_hidden_by_default_and_can_be_exposed_explicitly():
    hidden = generate_world(
        seed=11,
        config=SyntheticConfig(episodes_per_world=40, z_observed=False),
        mechanism="M2",
    )
    visible = generate_world(
        seed=11,
        config=SyntheticConfig(episodes_per_world=40, z_observed=True),
        mechanism="M2",
    )
    initial_hidden = next(e for e in hidden.agent_events if e["event_type"] == "initial_observation")
    initial_visible = next(e for e in visible.agent_events if e["event_type"] == "initial_observation")
    assert "z_observed" not in initial_hidden["payload"]
    assert "z_observed" in initial_visible["payload"]


def test_outcomes_are_delayed_and_event_stream_is_chronological():
    world = generate_world(
        seed=12,
        config=SyntheticConfig(episodes_per_world=50),
        mechanism="M1",
    )
    timestamps = [event["timestamp"] for event in world.agent_events]
    assert timestamps == sorted(timestamps)
    per_episode = {}
    for event in world.agent_events:
        per_episode.setdefault(event["episode_id"], {})[event["event_type"]] = event
    for events in per_episode.values():
        if "delayed_outcome" in events:
            assert events["delayed_outcome"]["timestamp"] > events["action"]["timestamp"]
            assert events["delayed_outcome"]["timestamp"] > events["post_action_observation"]["timestamp"]


def test_simulation_is_explicitly_tagged_and_ineligible_as_evidence():
    world = generate_world(
        seed=13,
        config=SyntheticConfig(episodes_per_world=40, simulation_every=2),
        mechanism="M2",
    )
    simulations = [event for event in world.agent_events if event["source_type"] == "simulation"]
    assert simulations
    assert all(event["event_type"] == "counterfactual_projection" for event in simulations)
    assert all(event["payload"]["evidence_eligible"] is False for event in simulations)
    assert world.audit_record["simulation_event_count"] == len(simulations)


def test_environment_shift_can_change_parameters_without_changing_structure():
    world = generate_world(
        seed=14,
        config=SyntheticConfig(
            episodes_per_world=100,
            environment_shift_fraction=0.7,
            parameter_shift_factor=1.5,
            structural_shift=False,
            simulation_every=0,
        ),
        mechanism="M1",
    )
    before = [row for row in world.evaluator_records if not row["environment_changed"]]
    after = [row for row in world.evaluator_records if row["environment_changed"]]
    assert before and after
    assert {row["mechanism_id"] for row in before} == {"M1"}
    assert {row["mechanism_id"] for row in after} == {"M1"}
    assert before[0]["direct_causal_effect"] == pytest.approx(0.30)
    assert after[0]["direct_causal_effect"] == pytest.approx(0.45)


def test_environment_shift_can_change_structure():
    world = generate_world(
        seed=15,
        config=SyntheticConfig(
            episodes_per_world=100,
            environment_shift_fraction=0.7,
            structural_shift=True,
            simulation_every=0,
        ),
        mechanism="M1",
    )
    before = [row for row in world.evaluator_records if not row["environment_changed"]]
    after = [row for row in world.evaluator_records if row["environment_changed"]]
    assert {row["mechanism_id"] for row in before} == {"M1"}
    assert {row["mechanism_id"] for row in after} == {"M2"}
    assert all(row["direct_causal_effect"] == 0.0 for row in after)


def test_dataset_writer_separates_world_seed_splits_and_oracle(tmp_path):
    manifest = generate_dataset(
        seed_splits={
            "train": [101, 102],
            "validation": [201],
            "confirmatory": [301],
            "stress": [401],
        },
        output_dir=tmp_path,
        config=SyntheticConfig(episodes_per_world=20, simulation_every=2),
    )
    assert manifest["split_counts"]["train"]["world_count"] == 2
    agent_path = tmp_path / "agent-visible" / "train.jsonl"
    oracle_path = tmp_path / "evaluator-only" / "train.jsonl"
    agent_rows = [json.loads(line) for line in agent_path.read_text().splitlines()]
    oracle_rows = [json.loads(line) for line in oracle_path.read_text().splitlines()]
    assert agent_rows and oracle_rows
    assert all("mechanism_id" not in row for row in agent_rows)
    assert all("mechanism_id" in row for row in oracle_rows)
    assert {row["episode_id"] for row in agent_rows} == {row["episode_id"] for row in oracle_rows}


def test_dataset_writer_rejects_seed_overlap_between_splits(tmp_path):
    with pytest.raises(ValueError, match="disjoint"):
        generate_dataset(
            seed_splits={"train": [1, 2], "validation": [2, 3]},
            output_dir=tmp_path,
        )
