import hashlib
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
    manifest_path = tmp_path / "evaluator-only" / "audit-manifest.json"
    assert manifest_path.exists()
    assert not (tmp_path / "audit-manifest.json").exists()
    saved_manifest = json.loads(manifest_path.read_text())
    assert len(saved_manifest["generator_source_sha256"]) == 64
    assert len(saved_manifest["configuration_sha256"]) == 64
    assert saved_manifest["dataset_files_sha256"]
    for relative_path, expected_hash in saved_manifest["dataset_files_sha256"].items():
        assert len(expected_hash) == 64
        assert hashlib.sha256((tmp_path / relative_path).read_bytes()).hexdigest() == expected_hash
    assert "biomemory_tasks.py" in saved_manifest["generator_source_files"]
    task_path = tmp_path / "agent-visible" / "tasks" / "train.jsonl"
    label_path = tmp_path / "evaluator-only" / "task-labels" / "train.jsonl"
    task_rows = [json.loads(line) for line in task_path.read_text().splitlines()]
    label_rows = [json.loads(line) for line in label_path.read_text().splitlines()]
    assert len(task_rows) == manifest["split_counts"]["train"]["agent_task_count"]
    assert len(label_rows) == len(task_rows)
    assert {row["task_id"] for row in task_rows} == {row["task_id"] for row in label_rows}
    assert all("mechanism_id" not in row and "direct_effect" not in row for row in task_rows)
    assert all("interventional_mechanism" in row or row["task_family"] != "P3" for row in label_rows)
    assert manifest["split_counts"]["train"]["agent_task_count"] > 0


def test_dataset_writer_rejects_seed_overlap_between_splits(tmp_path):
    with pytest.raises(ValueError, match="disjoint"):
        generate_dataset(
            seed_splits={"train": [1, 2], "validation": [2, 3]},
            output_dir=tmp_path,
        )


def _observed_xy(world):
    by_episode = {}
    for event in world.agent_events:
        row = by_episode.setdefault(event["episode_id"], {})
        if event["event_type"] == "initial_observation":
            row["x"] = event["payload"]["x_before_action"]
        elif event["event_type"] == "delayed_outcome":
            row["y"] = event["payload"]["y"]
    return [(row["x"], row["y"]) for row in by_episode.values() if "x" in row and "y" in row]


def _sample_covariance(rows):
    mean_x = sum(x for x, _ in rows) / len(rows)
    mean_y = sum(y for _, y in rows) / len(rows)
    return sum((x - mean_x) * (y - mean_y) for x, y in rows) / (len(rows) - 1)


def _sample_variance_y(rows):
    mean_y = sum(y for _, y in rows) / len(rows)
    return sum((y - mean_y) ** 2 for _, y in rows) / (len(rows) - 1)


def test_m1_and_m2_are_observationally_equivalent_without_interventions():
    config = SyntheticConfig(
        episodes_per_world=2500,
        intervention_probability=0.0,
        compliance_probability=1.0,
        environment_shift_fraction=None,
        rare_noncompliance_every=0,
        simulation_every=0,
    )
    m1 = _observed_xy(generate_world(seed=170, config=config, mechanism="M1"))
    m2 = _observed_xy(generate_world(seed=170, config=config, mechanism="M2"))
    assert abs(_sample_covariance(m1) - _sample_covariance(m2)) < 0.06
    assert abs(_sample_variance_y(m1) - _sample_variance_y(m2)) < 0.08


def test_randomized_do_x_separates_m1_and_m2_empirically():
    config = SyntheticConfig(
        episodes_per_world=3000,
        intervention_probability=1.0,
        compliance_probability=1.0,
        hidden_execution_status_probability=0.0,
        environment_shift_fraction=None,
        rare_noncompliance_every=0,
        simulation_every=0,
    )
    m1 = generate_world(seed=171, config=config, mechanism="M1")
    m2 = generate_world(seed=171, config=config, mechanism="M2")

    def contrast(world):
        positive = [r["outcome_y"] for r in world.evaluator_records if r["target_x"] == 1.0]
        negative = [r["outcome_y"] for r in world.evaluator_records if r["target_x"] == -1.0]
        return sum(positive) / len(positive) - sum(negative) / len(negative)

    assert contrast(m1) == pytest.approx(0.60, abs=0.07)
    assert contrast(m2) == pytest.approx(0.0, abs=0.07)


def test_no_intervention_probability_means_no_forced_rare_assignments():
    world = generate_world(
        seed=172,
        config=SyntheticConfig(
            episodes_per_world=80,
            intervention_probability=0.0,
            rare_noncompliance_every=5,
            simulation_every=0,
        ),
        mechanism="M1",
    )
    assert not any(row["intervention_assigned"] for row in world.evaluator_records)


def test_hidden_execution_status_cannot_be_read_from_an_exact_sensor_copy():
    config = SyntheticConfig(
        episodes_per_world=80,
        intervention_probability=1.0,
        compliance_probability=0.0,
        hidden_execution_status_probability=1.0,
        environment_shift_fraction=None,
        simulation_every=0,
        x_measurement_noise_std=0.10,
    )
    world = generate_world(seed=173, config=config, mechanism="M1")
    actions = {
        event["episode_id"]: event
        for event in world.agent_events
        if event["event_type"] == "action"
    }
    post = {
        event["episode_id"]: event
        for event in world.agent_events
        if event["event_type"] == "post_action_observation"
    }
    for record in world.evaluator_records:
        action = actions[record["episode_id"]]
        measured_x = post[record["episode_id"]]["payload"]["x_after_action"]
        assert action["payload"]["execution_status"] == "unknown"
        if record["rare_noncompliance"]:
            assert measured_x != action["payload"]["target_x"]


def test_agent_visible_validator_rejects_unknown_oracle_aliases():
    world = generate_world(
        seed=176,
        config=SyntheticConfig(episodes_per_world=20, simulation_every=0),
        mechanism="M1",
    )
    tampered = [dict(event) for event in world.agent_events]
    tampered[0] = {
        **tampered[0],
        "payload": {**tampered[0]["payload"], "true_mechanism": "M1"},
    }
    with pytest.raises(ValueError, match="unknown or malformed fields"):
        validate_agent_visible(tampered)


def test_agent_visible_validator_rejects_unknown_top_level_fields():
    world = generate_world(
        seed=177,
        config=SyntheticConfig(episodes_per_world=20, simulation_every=0),
        mechanism="M2",
    )
    tampered = [{**event, "mechanism_hint": "M2"} for event in world.agent_events]
    with pytest.raises(ValueError, match="unknown top-level fields"):
        validate_agent_visible(tampered)


def test_dataset_writer_refuses_nonempty_output_directory(tmp_path):
    target = tmp_path / "existing"
    target.mkdir()
    (target / "do-not-overwrite.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError, match="not empty"):
        generate_dataset(
            seed_splits={"train": [501]},
            output_dir=target,
            config=SyntheticConfig(episodes_per_world=20),
        )
    assert (target / "do-not-overwrite.txt").read_text(encoding="utf-8") == "keep"


def test_simulation_projection_does_not_depend_on_hidden_mechanism():
    config = SyntheticConfig(episodes_per_world=80, simulation_every=2)
    m1 = generate_world(seed=174, config=config, mechanism="M1")
    m2 = generate_world(seed=174, config=config, mechanism="M2")
    projections_1 = [
        (event["episode_id"], event["payload"])
        for event in m1.agent_events
        if event["source_type"] == "simulation"
    ]
    projections_2 = [
        (event["episode_id"], event["payload"])
        for event in m2.agent_events
        if event["source_type"] == "simulation"
    ]
    assert projections_1 == projections_2
    assert all(payload["predicted_y"] == pytest.approx(0.30 * payload["proposed_x"])
               for _, payload in projections_1)



def test_agent_visible_validator_rejects_malformed_timestamp_and_nonfinite_values():
    world = generate_world(
        seed=178,
        config=SyntheticConfig(episodes_per_world=20, simulation_every=0),
        mechanism="M1",
    )
    malformed_time = [dict(event) for event in world.agent_events]
    malformed_time[0] = {**malformed_time[0], "timestamp": "not-a-time"}
    with pytest.raises(ValueError, match="timestamp"):
        validate_agent_visible(malformed_time)

    malformed_number = [dict(event) for event in world.agent_events]
    first = malformed_number[0]
    malformed_number[0] = {
        **first,
        "payload": {**first["payload"], "x_before_action": float("nan")},
    }
    with pytest.raises(ValueError, match="finite number"):
        validate_agent_visible(malformed_number)


def test_agent_visible_validator_rejects_duplicate_event_ids():
    world = generate_world(
        seed=179,
        config=SyntheticConfig(episodes_per_world=20, simulation_every=0),
        mechanism="M2",
    )
    duplicated = list(world.agent_events)
    duplicated[1] = {**duplicated[1], "event_id": duplicated[0]["event_id"]}
    with pytest.raises(ValueError, match="duplicate event_id"):
        validate_agent_visible(duplicated)



def test_agent_visible_validator_rejects_mixed_world_ids():
    world = generate_world(
        seed=180,
        config=SyntheticConfig(episodes_per_world=20, simulation_every=0),
        mechanism="M1",
    )
    episode_id = world.agent_events[0]["episode_id"]
    tampered = [
        {**event, "world_id": "00000000-0000-4000-8000-000000000001"}
        if event["episode_id"] == episode_id else event
        for event in world.agent_events
    ]
    with pytest.raises(ValueError, match="exactly one world"):
        validate_agent_visible(tampered)
