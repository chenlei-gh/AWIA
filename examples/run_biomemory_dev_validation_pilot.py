"""Run the BM0 development/validation data-quality pilot only.

No confirmatory or stress seeds are generated. The output is ephemeral CI data;
evaluator-only files are never uploaded as workflow artifacts.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from awia.biomemory_synthetic import SyntheticConfig, generate_dataset


EXPECTED_FAMILIES = {
    "P1_exact_episode_recall",
    "P2_similar_episode_discrimination",
    "P3_mechanism_identification_and_abstention",
    "P4_discriminative_intervention_choice",
    "P5_environment_shift_validity",
    "P6_simulation_evidence_firewall",
    "P7_discriminative_replay_selection",
    "P8_mechanism_version_downstream_revalidation",
    "P9_dual_timescale_stability_plasticity",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/bm0-dev-validation-pilot"),
    )
    args = parser.parse_args()

    seed_splits = {
        "train": list(range(12000, 12010)),
        "validation": list(range(112000, 112005)),
        "confirmatory": [],
        "stress": [],
    }
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise SystemExit(f"refusing to overwrite non-empty output: {args.output_dir}")

    manifest = generate_dataset(
        seed_splits=seed_splits,
        output_dir=args.output_dir,
        config=SyntheticConfig(episodes_per_world=200, simulation_every=10),
    )

    assert manifest["generator_version"] == "0.7.0"
    assert manifest["task_generator_version"] == "0.3.0"
    assert manifest["seed_splits"] == seed_splits
    assert manifest["split_counts"]["train"]["world_count"] == 10
    assert manifest["split_counts"]["validation"]["world_count"] == 5
    assert manifest["split_counts"]["confirmatory"]["world_count"] == 0
    assert manifest["split_counts"]["stress"]["world_count"] == 0

    worlds = manifest["worlds"]
    assert len(worlds) == 15
    for world in worlds:
        task_audit = world["task_audit"]
        actual_families = set(task_audit["task_families_generated"])
        if actual_families != EXPECTED_FAMILIES:
            print(
                "TASK_FAMILY_COVERAGE_FAILURE",
                world["world_id"],
                "missing=", sorted(EXPECTED_FAMILIES - actual_families),
                "unexpected=", sorted(actual_families - EXPECTED_FAMILIES),
                "counts=", task_audit["task_counts"],
            )
        assert actual_families == EXPECTED_FAMILIES
        assert task_audit["task_count"] == 9

    expected_hash_paths = {
        f"{root}/{split}.jsonl"
        for root in ("agent-visible", "evaluator-only")
        for split in ("train", "validation", "confirmatory", "stress")
    } | {
        f"{root}/{split}.jsonl"
        for root in ("agent-visible/tasks", "evaluator-only/task-labels")
        for split in ("train", "validation", "confirmatory", "stress")
    }
    assert set(manifest["dataset_files_sha256"]) == expected_hash_paths
    assert all(len(value) == 64 for value in manifest["dataset_files_sha256"].values())

    for split in ("confirmatory", "stress"):
        assert (args.output_dir / "agent-visible" / f"{split}.jsonl").stat().st_size == 0
        assert (args.output_dir / "evaluator-only" / f"{split}.jsonl").stat().st_size == 0
        assert (
            args.output_dir / "agent-visible" / "tasks" / f"{split}.jsonl"
        ).stat().st_size == 0
        assert (
            args.output_dir / "evaluator-only" / "task-labels" / f"{split}.jsonl"
        ).stat().st_size == 0

    agent_visible_hashes = {
        path: digest
        for path, digest in manifest["dataset_files_sha256"].items()
        if path.startswith("agent-visible/")
    }
    print("BM0 development/validation data-quality pilot: PASS")
    print(f"generator_version={manifest['generator_version']}")
    print(f"task_generator_version={manifest['task_generator_version']}")
    print(f"generator_source_sha256={manifest['generator_source_sha256']}")
    print(f"configuration_sha256={manifest['configuration_sha256']}")
    print("train_worlds=10 validation_worlds=5 confirmatory_worlds=0 stress_worlds=0")
    print("episodes_per_world=200 total_pilot_episodes=3000")
    print("P1-P9 generated exactly once per world: PASS")
    print(f"dataset_files_sha256_count={len(manifest['dataset_files_sha256'])}")
    print("agent_visible_sha256=" + json.dumps(agent_visible_hashes, sort_keys=True))
    print("evaluator-only data, hashes, and audit manifest were not printed or uploaded.")


if __name__ == "__main__":
    main()
