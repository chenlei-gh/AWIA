"""Stage a verified agent-visible split into a clean, evaluator-free directory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from awia.biomemory_staging import stage_agent_visible_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--world-id", help="UUID of the one world to stage; required when the split contains multiple worlds.")
    parser.add_argument(
        "--split",
        choices=("train", "validation", "confirmatory", "stress"),
        required=True,
    )
    args = parser.parse_args()
    summary = stage_agent_visible_dataset(
        dataset_dir=args.dataset_dir,
        output_dir=args.output_dir,
        split=args.split,
        world_id=args.world_id,
    )
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    print("Mount only output-dir into the agent/Hindsight process.")


if __name__ == "__main__":
    main()
