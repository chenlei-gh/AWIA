"""Run a multi-seed identifiability and adaptation sweep.

This is a diagnostic benchmark, not a claim that the candidate-selection
baseline is a general causal discovery algorithm.
"""

from __future__ import annotations

import statistics

from awia.models import MechanismRevisionModel, ParameterOnlyModel
from awia.synthetic import generate_stream


def run_one(seed: int, intervention_probability: float) -> dict[str, float | int | str]:
    before, after, window = 500, 500, 100
    stream = generate_stream(
        seed=seed,
        before_change=before,
        after_change=after,
        noise_std=0.05,
        intervention_probability=intervention_probability,
    )
    fixed = ParameterOnlyModel(window=window)
    revision = MechanismRevisionModel(window=window)

    fixed_sq: list[float] = []
    revision_sq: list[float] = []
    first_correct_at: int | None = None

    for index, sample in enumerate(stream):
        # Strict prequential scoring: prediction precedes observation/update.
        if index >= before:
            fixed_sq.append((fixed.predict(sample) - sample.c) ** 2)
            revision_sq.append((revision.predict(sample) - sample.c) ** 2)
            if first_correct_at is None and revision.selected_parent == "A":
                first_correct_at = index - before

        fixed.update(sample)
        revision.update(sample)

    return {
        "seed": seed,
        "intervention_probability": intervention_probability,
        "fixed_parent_post_change_mse": statistics.mean(fixed_sq),
        "candidate_revision_post_change_mse": statistics.mean(revision_sq),
        "final_selected_parent": revision.selected_parent or "none",
        "detection_delay": first_correct_at if first_correct_at is not None else after,
    }


def run_sweep(seeds: range = range(30)) -> list[dict[str, float | int | str]]:
    rows = []
    for probability in (0.0, 0.5, 1.0):
        for seed in seeds:
            rows.append(run_one(seed, probability))
    return rows


def summarize(rows: list[dict[str, float | int | str]]) -> None:
    print("| P(do(B)) | n | fixed MSE | revision MSE | final A rate | mean detection delay |")
    print("|---:|---:|---:|---:|---:|---:|")
    for probability in (0.0, 0.5, 1.0):
        group = [r for r in rows if r["intervention_probability"] == probability]
        fixed = [float(r["fixed_parent_post_change_mse"]) for r in group]
        revised = [float(r["candidate_revision_post_change_mse"]) for r in group]
        detected = [int(r["detection_delay"]) for r in group]
        final_a = sum(r["final_selected_parent"] == "A" for r in group) / len(group)
        print(
            f"| {probability:.1f} | {len(group)} | {statistics.mean(fixed):.4f} "
            f"| {statistics.mean(revised):.4f} | {final_a:.2f} | "
            f"{statistics.mean(detected):.1f} |"
        )


if __name__ == "__main__":
    results = run_sweep()
    summarize(results)
