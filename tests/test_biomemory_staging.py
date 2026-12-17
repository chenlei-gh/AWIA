from __future__ import annotations

import json

import pytest

from awia.biomemory_staging import stage_agent_visible_dataset
from awia.biomemory_synthetic import SyntheticConfig, generate_dataset


def _dataset(tmp_path):
    root = tmp_path / "dataset"
    return generate_dataset(
        seed_splits={
            "train": [12000],
            "validation": [],
            "confirmatory": [],
            "stress": [],
        },
        output_dir=root,
        config=SyntheticConfig(episodes_per_world=200),
    ), root


def test_staging_copies_only_verified_agent_visible_files(tmp_path):
    _, root = _dataset(tmp_path)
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
    assert "seed_splits" not in summary
    assert "split" not in summary
    assert not (stage / "evaluator-only").exists()
    assert not (stage / "audit-manifest.json").exists()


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
