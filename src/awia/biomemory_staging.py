"""Trusted-side staging of agent-visible BM0 files.

The staging process reads the evaluator-only audit manifest solely to verify
hashes, then copies only the selected agent-visible event/task JSONL files.
The staged directory contains no evaluator labels, oracle records, or hashes
for evaluator-only files.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
from typing import Any, Literal

Split = Literal["train", "validation", "confirmatory", "stress"]
SPLITS = ("train", "validation", "confirmatory", "stress")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stage_agent_visible_dataset(
    *,
    dataset_dir: str | Path,
    output_dir: str | Path,
    split: Split,
) -> dict[str, Any]:
    """Verify all agent-visible dataset hashes and stage only one split."""
    if split not in SPLITS:
        raise ValueError(f"unsupported split: {split}")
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

    selected = {
        "events.jsonl": f"agent-visible/{split}.jsonl",
        "tasks.jsonl": f"agent-visible/tasks/{split}.jsonl",
    }
    stage_root.mkdir(parents=True, exist_ok=True)
    staged_hashes: dict[str, str] = {}
    for destination_name, source_relative in selected.items():
        destination = stage_root / destination_name
        shutil.copyfile(source_root / source_relative, destination)
        staged_hashes[destination_name] = _sha256(destination)
        if staged_hashes[destination_name] != expected[source_relative]:
            raise ValueError(f"staged file hash mismatch: {destination_name}")

    safe_manifest = {
        "staging_version": "0.1.0",
        "generator_version": manifest.get("generator_version"),
        "split": split,
        "staged_files_sha256": staged_hashes,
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
