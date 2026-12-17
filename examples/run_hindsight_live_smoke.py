"""Run a live Hindsight v1.3.2 smoke test against an isolated agent staging dir.

This process reads only events.jsonl/tasks.jsonl and staging-manifest.json from
the staging directory. It must never receive the original dataset directory.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from hindsight_client import Hindsight

from awia.hindsight_adapter import (
    bank_id_for_world,
    ensure_world_bank,
    fetch_exact_episode_events,
    recall_memories,
    retain_events,
    retain_events_streaming,
)
from awia.biomemory_synthetic import validate_agent_visible


def _read_jsonl_objects(path: Path, *, label: str) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{label} row {line_number} is invalid JSON") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{label} row {line_number} is not an object")
            rows.append(row)
    if not rows:
        raise ValueError(f"staged {label} file is empty")
    return rows


def _read_events(path: Path) -> list[dict[str, Any]]:
    return _read_jsonl_objects(path, label="events.jsonl")


def _validate_staged_tasks(path: Path, world_id: str) -> None:
    expected_types = {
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
    tasks = _read_jsonl_objects(path, label="tasks.jsonl")
    if any(task.get("world_id") != world_id for task in tasks):
        raise ValueError("staged tasks contain a different or missing world_id")
    if len({task.get("task_id") for task in tasks}) != len(tasks):
        raise ValueError("staged tasks contain duplicate task IDs")
    if {task.get("task_type") for task in tasks} != expected_types or len(tasks) != len(expected_types):
        raise ValueError("staged tasks do not contain exactly one P1-P9 task per world")


async def _run(args: argparse.Namespace, safe_manifest: dict[str, Any]) -> None:
    base_url = os.environ.get("HINDSIGHT_BASE_URL")
    if not base_url:
        raise SystemExit("HINDSIGHT_BASE_URL is required")
    api_key = os.environ.get("HINDSIGHT_API_KEY")
    client = Hindsight(base_url=base_url, api_key=api_key)

    events = _read_events(args.staging_dir / "events.jsonl")
    world_ids = {event["world_id"] for event in events}
    if len(world_ids) != 1:
        raise ValueError("staged event file must contain exactly one world")
    world_id = next(iter(world_ids))
    if safe_manifest.get("world_id") != world_id:
        raise ValueError("staging manifest world_id does not match staged events")
    if (
        safe_manifest.get("evaluator_only_copied") is not False
        or safe_manifest.get("audit_manifest_copied") is not False
    ):
        raise ValueError("staging manifest does not attest evaluator-only isolation")
    _validate_staged_tasks(args.staging_dir / "tasks.jsonl", world_id)
    world_events = events
    validate_agent_visible(world_events)
    episode_id = world_events[0]["episode_id"]
    episode_events = [
        event for event in world_events if event["episode_id"] == episode_id
    ]
    validate_agent_visible(episode_events)

    bank_id = bank_id_for_world(world_id)
    await ensure_world_bank(client, world_id)
    if args.streaming:
        await retain_events_streaming(
            client,
            bank_id=bank_id,
            events=world_events,
            events_per_batch=args.events_per_batch,
        )
        retention_mode = f"streaming:{args.events_per_batch}-events-per-batch"
    else:
        await retain_events(client, bank_id=bank_id, events=episode_events)
        retention_mode = "single-episode"

    restored = await fetch_exact_episode_events(
        client,
        bank_id=bank_id,
        episode_id=episode_id,
    )
    expected = sorted(
        episode_events,
        key=lambda event: (event["timestamp"], event["event_id"]),
    )
    if restored != expected:
        raise RuntimeError("Hindsight exact-document round-trip did not preserve source events")

    recall = await recall_memories(
        client,
        bank_id=bank_id,
        query="Reconstruct the observed sequence, intervention assignment, and execution status.",
        tags=[f"episode:{episode_id}"],
        include_observations=False,
        max_tokens=1200,
    )
    results = getattr(recall, "results", None)
    if not isinstance(results, list) or not results:
        raise RuntimeError("Hindsight raw-fact recall returned no results")

    print("Hindsight v1.3.2 live smoke: PASS")
    print(f"retention_mode={retention_mode}")
    print(f"world_event_count={len(world_events)}")
    print(f"exact_document_round_trip_events={len(restored)}")
    print(f"raw_fact_recall_results={len(results)}")
    print("evaluator-only data was not available to this process.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging-dir", type=Path, required=True)
    parser.add_argument(
        "--streaming",
        action="store_true",
        help="Retain the selected world in chronological event batches (P9 smoke).",
    )
    parser.add_argument("--events-per-batch", type=int, default=100)
    args = parser.parse_args()
    allowed = {"events.jsonl", "tasks.jsonl", "staging-manifest.json"}
    present = {path.name for path in args.staging_dir.iterdir()}
    if present != allowed:
        raise SystemExit("staging directory must contain only events.jsonl, tasks.jsonl, and staging-manifest.json")
    manifest_path = args.staging_dir / "staging-manifest.json"
    safe_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = safe_manifest.get("staged_files_sha256")
    if not isinstance(expected, dict) or set(expected) != {"events.jsonl", "tasks.jsonl"}:
        raise SystemExit("staging manifest has an invalid file hash map")
    for name, digest in expected.items():
        actual = hashlib.sha256((args.staging_dir / name).read_bytes()).hexdigest()
        if actual != digest:
            raise SystemExit(f"staged file SHA-256 mismatch: {name}")
    asyncio.run(_run(args, safe_manifest))


if __name__ == "__main__":
    main()
