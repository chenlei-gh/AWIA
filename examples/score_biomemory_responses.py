"""Score AWIA-BM structured responses in a trusted evaluator process."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from awia.biomemory_tasks import score_task_batch


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"required JSONL file does not exist: {path}")
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at {path}:{line_number}: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"each JSONL row must be an object: {path}:{line_number}")
            rows.append(row)
    return rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--split", choices=("train", "validation", "confirmatory", "stress"), default="confirmatory")
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    dataset_dir = args.dataset_dir
    tasks_path = dataset_dir / "agent-visible" / "tasks" / f"{args.split}.jsonl"
    labels_path = dataset_dir / "evaluator-only" / "task-labels" / f"{args.split}.jsonl"
    tasks = _read_jsonl(tasks_path)
    labels = _read_jsonl(labels_path)
    responses = _read_jsonl(args.responses)

    report = score_task_batch(
        agent_tasks=tasks,
        evaluator_labels=labels,
        responses=responses,
    )
    report["dataset_dir"] = str(dataset_dir)
    report["split"] = args.split
    report["responses_path"] = str(args.responses)

    rendered = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Scoring report written to: {args.output}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
