"""Run a live Hindsight v1.3.2 smoke test against an isolated agent staging dir.

This process reads only events.jsonl/tasks.jsonl and staging-manifest.json from
the staging directory. It must never receive the original dataset directory.
"""
from __future__ import annotations

import argparse
import asyncio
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
)
from awia.biomemory_synthetic import validate_agent_visible


def _read_events(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"event row {line_number} is not an object")
            rows.append(row)
    if not rows:
        raise ValueError("staged events.jsonl is empty")
    return rows


async def _run(args: argparse.Namespace) -> None:
    base_url = os.environ.get("HINDSIGHT_BASE_URL")
    if not base_url:
        raise SystemExit("HINDSIGHT_BASE_URL is required")
    api_key = os.environ.get("HINDSIGHT_API_KEY")
    client = Hindsight(base_url=base_url, api_key=api_key)

    events = _read_events(args.staging_dir / "events.jsonl")
    world_id = events[0]["world_id"]
    episode_id = events[0]["episode_id"]
    episode_events = [
        event for event in events
        if event["world_id"] == world_id and event["episode_id"] == episode_id
    ]
    validate_agent_visible(episode_events)

    bank_id = bank_id_for_world(world_id)
    await ensure_world_bank(client, world_id)
    await retain_events(client, bank_id=bank_id, events=episode_events)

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
    print(f"exact_document_round_trip_events={len(restored)}")
    print(f"raw_fact_recall_results={len(results)}")
    print("evaluator-only data was not available to this process.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging-dir", type=Path, required=True)
    args = parser.parse_args()
    if not (args.staging_dir / "staging-manifest.json").is_file():
        raise SystemExit("staging-manifest.json is required; stage data with the trusted staging CLI first")
    if (args.staging_dir / "evaluator-only").exists() or (args.staging_dir / "audit-manifest.json").exists():
        raise SystemExit("staging directory contains forbidden evaluator-only content")
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
