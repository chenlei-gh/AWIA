"""Trusted-side staging of agent-visible BM0 files.

The staging process reads the evaluator-only audit manifest solely to verify
hashes, then stages one selected world and only its agent-visible event/task
JSONL rows. It never copies evaluator-only records or labels.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
from typing import Any, Literal
import uuid

from .biomemory_synthetic import validate_agent_visible

Split = Literal["train", "validation", "confirmatory", "stress"]
SPLITS = ("train", "validation", "confirmatory", "stress")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL row at {path}:{line_number}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"JSONL row must be an object at {path}:{line_number}")
            rows.append(row)
    return rows


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def stage_agent_visible_dataset(
    *,
    dataset_dir: str | Path,
    output_dir: str | Path,
    split: Split,
    world_id: str | None = None,
) -> dict[str, Any]:
    """Verify source hashes, then stage exactly one world and its tasks."""
    if split not in SPLITS:
        raise ValueError(f"unsupported split: {split}")
    if world_id is not None:
        try:
            uuid.UUID(world_id)
        except (ValueError, AttributeError, TypeError) as exc:
            raise ValueError("world_id must be a UUID") from exc

    source_root = Path(dataset_dir).resolve()
    stage_root = Path(output_dir).resolve()
    if source_root == stage_root or source_root in stage_root.parents or stage_root in source_root.parents:
        raise ValueError("dataset and staging directories must be separate, non-nested paths")
    if not source_root.is_dir():
        raise FileNotFoundError(f"dataset directory does not exist: {source_root}")
    if stage_root.exists() and any(stage_root.iterdir()):
        raise FileExistsError(f"staging directory is not empty: {stage_root}")

    manifest_path = source_root / "evaluator-only" / "audit-manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("trusted evaluator audit manifest is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = manifest.get("dataset_files_sha256")
    if not isinstance(expected, dict):
        raise ValueError("audit manifest has no dataset_files_sha256 mapping")

    agent_paths = [
        *(f"agent-visible/{name}.jsonl" for name in SPLITS),
        *(f"agent-visible/tasks/{name}.jsonl" for name in SPLITS),
    ]
    for relative in agent_paths:
        expected_hash = expected.get(relative)
        source = source_root / relative
        if not isinstance(expected_hash, str) or len(expected_hash) != 64:
            raise ValueError(f"missing or invalid trusted hash for {relative}")
        if not source.is_file() or _sha256(source) != expected_hash:
            raise ValueError(f"agent-visible SHA-256 mismatch: {relative}")

    events_path = source_root / "agent-visible" / f"{split}.jsonl"
    tasks_path = source_root / "agent-visible" / "tasks" / f"{split}.jsonl"
    all_events = _read_jsonl(events_path)
    all_tasks = _read_jsonl(tasks_path)
    if not all_events or not all_tasks:
        raise ValueError(f"selected split {split} has no events or tasks")

    source_world_ids = {event.get("world_id") for event in all_events}
    if None in source_world_ids or any(not isinstance(value, str) for value in source_world_ids):
        raise ValueError("agent-visible events contain missing or invalid world_id values")
    if world_id is None:
        if len(source_world_ids) != 1:
            raise ValueError("split contains multiple worlds; specify world_id to stage one world")
        selected_world_id = next(iter(source_world_ids))
    else:
        selected_world_id = world_id
        if selected_world_id not in source_world_ids:
            raise ValueError("requested world_id is not present in the selected split")

    selected_events = [row for row in all_events if row["world_id"] == selected_world_id]
    selected_tasks = [row for row in all_tasks if row.get("world_id") == selected_world_id]
    if not selected_tasks:
        raise ValueError("selected world has no agent-visible tasks")
    if any(row.get("world_id") not in source_world_ids for row in all_tasks):
        raise ValueError("agent-visible tasks contain missing or unknown world_id values")
    if len({row.get("task_id") for row in selected_tasks}) != len(selected_tasks):
        raise ValueError("selected world contains duplicate task IDs")

    validate_agent_visible(selected_events)
    _write_jsonl_path = None

    stage_root.mkdir(parents=True, exist_ok=True)
    staged_events_path = stage_root / "events.jsonl"
    staged_tasks_path = stage_root / "tasks.jsonl"
    _write_jsonl(staged_events_path, selected_events)
    _write_jsonl(staged_tasks_path, selected_tasks)

    staged_hashes = {
        "events.jsonl": _sha256(staged_events_path),
        "tasks.jsonl": _sha256(staged_tasks_path),
    }
    safe_manifest = {
        "staging_version": "0.2.0",
        "generator_version": manifest.get("generator_version"),
        "world_id": selected_world_id,
        "staged_files_sha256": staged_hashes,
        "event_count": len(selected_events),
        "task_count": len(selected_tasks),
        "evaluator_only_copied": False,
        "audit_manifest_copied": False,
    }
    (stage_root / "staging-manifest.json").write_text(
        json.dumps(safe_manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    if (stage_root / "evaluator-only").exists() or (stage_root / "audit-manifest.json").exists():
        raise ValueError("evaluator-only content appeared in staging output")
    return safe_manifest
