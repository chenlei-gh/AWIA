"""Generate the separated AWIA-BM Synthetic pilot dataset."""
from __future__ import annotations

import argparse
from pathlib import Path

from awia.biomemory_synthetic import SyntheticConfig, generate_dataset


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("artifacts/biomemory-synthetic-pilot"),
        help="Output directory (keeps evaluator-only files separate).",
    )
    parser.add_argument("--episodes-per-world", type=int, default=200)
    parser.add_argument("--base-seed", type=int, default=12000)
    parser.add_argument("--train-worlds", type=int, default=10)
    parser.add_argument("--validation-worlds", type=int, default=5)
    parser.add_argument("--confirmatory-worlds", type=int, default=10)
    parser.add_argument("--stress-worlds", type=int, default=5)
    parser.add_argument("--simulation-every", type=int, default=10)
    parser.add_argument("--expose-z", action="store_true")
    parser.add_argument("--structural-shift", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    counts = {
        "train": args.train_worlds,
        "validation": args.validation_worlds,
        "confirmatory": args.confirmatory_worlds,
        "stress": args.stress_worlds,
    }
    if any(value < 1 for value in counts.values()):
        raise SystemExit("each split must contain at least one world")
    if args.episodes_per_world < 20:
        raise SystemExit("--episodes-per-world must be at least 20")

    offsets = {
        "train": 0,
        "validation": 100_000,
        "confirmatory": 200_000,
        "stress": 300_000,
    }
    seed_splits = {
        split: list(range(args.base_seed + offsets[split], args.base_seed + offsets[split] + count))
        for split, count in counts.items()
    }
    config = SyntheticConfig(
        episodes_per_world=args.episodes_per_world,
        z_observed=args.expose_z,
        structural_shift=args.structural_shift,
        simulation_every=args.simulation_every,
    )
    manifest = generate_dataset(
        seed_splits=seed_splits,
        output_dir=args.output_dir,
        config=config,
    )
    print(f"Dataset written to: {args.output_dir}")
    for split, result in manifest["split_counts"].items():
        print(
            f"{split}: worlds={result['world_count']}, "
            f"episodes={result['evaluator_record_count']}, "
            f"agent_events={result['agent_event_count']}"
        )
    print("Agent-visible and evaluator-only files are stored in separate directories.")
    print("Do not give evaluator-only/ or evaluator-only/audit-manifest.json to the memory agent.")


if __name__ == "__main__":
    main()
