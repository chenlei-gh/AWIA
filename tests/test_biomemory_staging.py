from __future__ import annotations

import json

import pytest

from awia.biomemory_staging import stage_agent_visible_dataset, validate_single_world_bundle
from awia.biomemory_synthetic import SyntheticConfig, generate_dataset


def _dataset(tmp_path, seeds=(12000,)):
    root = tmp_path / "dataset"
    manifest = generate_dataset(
        seed_splits={
            "train": list(seeds),
            "validation": [],
            "confirmatory": [],
            "stress": [],
        },
        output_dir=root,
        config=SyntheticConfig(episodes_per_world=200),
    )
    return manifest, root


def test_staging_copies_only_verified_agent_visible_files_for_one_world(tmp_path):
    manifest, root = _dataset(tmp_path, seeds=(12000,))
    stage = tmp_path / "agent-staging"
    summary = stage_agent_visible_dataset(
        dataset_dir=root,
        output_dir=stage,
        split="train",
    )
    assert set(p.name for p in stage.iterdir()) == {
        "events.jsonl", "tasks.jsonl", "staging-manifest.json"
    }
    assert summary["evaluator_only_copied"] is False
    assert summary["audit_manifest_copied"] is False
    assert summary["world_id"] == manifest["worlds"][0]["world_id"]
    assert summary["task_count"] == 9
    assert "seed_splits" not in summary
    assert "split" not in summary
    assert not (stage / "evaluator-only").exists()
    assert not (stage / "audit-manifest.json").exists()


def test_staging_requires_explicit_world_when_split_contains_multiple_worlds(tmp_path):
    _, root = _dataset(tmp_path, seeds=(12000, 12001))
    with pytest.raises(ValueError, match="multiple worlds"):
        stage_agent_visible_dataset(
            dataset_dir=root,
            output_dir=tmp_path / "ambiguous-staging",
            split="train",
        )


def test_staging_filters_events_and_tasks_to_selected_world(tmp_path):
    manifest, root = _dataset(tmp_path, seeds=(12000, 12001))
    selected_world_id = manifest["worlds"][1]["world_id"]
    stage = tmp_path / "selected-world-staging"
    summary = stage_agent_visible_dataset(
        dataset_dir=root,
        output_dir=stage,
        split="train",
        world_id=selected_world_id,
    )
    events = [
        json.loads(line)
        for line in (stage / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    tasks = [
        json.loads(line)
        for line in (stage / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert {row["world_id"] for row in events} == {selected_world_id}
    assert {row["world_id"] for row in tasks} == {selected_world_id}
    assert len(tasks) == 9
    assert summary["world_id"] == selected_world_id


def test_staging_fails_closed_on_agent_visible_hash_mismatch(tmp_path):
    _, root = _dataset(tmp_path)
    events = root / "agent-visible" / "train.jsonl"
    events.write_text(events.read_text(encoding="utf-8") + "{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        stage_agent_visible_dataset(
            dataset_dir=root,
            output_dir=tmp_path / "agent-staging",
            split="train",
        )


def test_staging_rejects_nested_source_and_destination(tmp_path):
    _, root = _dataset(tmp_path)
    with pytest.raises(ValueError, match="separate"):
        stage_agent_visible_dataset(
            dataset_dir=root,
            output_dir=root / "nested",
            split="train",
        )


def test_staging_manifest_does_not_expose_evaluator_hashes(tmp_path):
    _, root = _dataset(tmp_path)
    stage = tmp_path / "agent-staging"
    stage_agent_visible_dataset(
        dataset_dir=root,
        output_dir=stage,
        split="train",
    )
    safe = json.loads((stage / "staging-manifest.json").read_text(encoding="utf-8"))
    trusted = json.loads(
        (root / "evaluator-only" / "audit-manifest.json").read_text(encoding="utf-8")
    )
    assert set(safe["staged_files_sha256"]) == {"events.jsonl", "tasks.jsonl"}
    assert "split" not in safe
    evaluator_hashes = {
        key: value
        for key, value in trusted["dataset_files_sha256"].items()
        if key.startswith("evaluator-only/")
    }
    serialized = json.dumps(safe)
    assert all(value not in serialized for value in evaluator_hashes.values())



def test_single_world_bundle_validator_rejects_incomplete_or_cross_world_tasks(tmp_path):
    manifest, root = _dataset(tmp_path)
    world_id = manifest["worlds"][0]["world_id"]
    stage = tmp_path / "agent-staging"
    stage_agent_visible_dataset(
        dataset_dir=root,
        output_dir=stage,
        split="train",
    )
    events = [
        json.loads(line)
        for line in (stage / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    tasks = [
        json.loads(line)
        for line in (stage / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    validate_single_world_bundle(events, tasks, world_id)

    with pytest.raises(ValueError, match="exactly one P1-P9"):
        validate_single_world_bundle(events, tasks[:-1], world_id)

    mixed_tasks = [dict(row) for row in tasks]
    mixed_tasks[0]["world_id"] = manifest["worlds"][0]["world_id"] + "-other"
    with pytest.raises(ValueError, match="another world_id"):
        validate_single_world_bundle(events, mixed_tasks, world_id)


def test_staging_assigns_unique_bank_namespace_per_run(tmp_path):
    _, root = _dataset(tmp_path)
    first = stage_agent_visible_dataset(
        dataset_dir=root,
        output_dir=tmp_path / "stage-1",
        split="train",
    )
    second = stage_agent_visible_dataset(
        dataset_dir=root,
        output_dir=tmp_path / "stage-2",
        split="train",
    )
    import uuid
    uuid.UUID(first["bank_namespace"])
    uuid.UUID(second["bank_namespace"])
    assert first["bank_namespace"] != second["bank_namespace"]
