"""Negative control: sensor noise changes while the latent mechanism stays fixed."""

from __future__ import annotations

import statistics

from awia.models import MechanismRevisionModel, ParameterOnlyModel, fit_single_parent
from awia.synthetic import generate_stream


def run_one(seed: int) -> dict[str, float | int | bool]:
    stream = generate_stream(
        seed=seed,
        before_change=500,
        after_change=500,
        noise_std=0.05,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C",
        measurement_noise_before=0.05,
        measurement_noise_after=1.0,
    )
    fixed = ParameterOnlyModel(window=100)
    revision = MechanismRevisionModel(window=100)
    fixed_latent_sq: list[float] = []
    revision_latent_sq: list[float] = []

    for index, sample in enumerate(stream):
        if index >= 500:
            fixed_latent_sq.append((fixed.predict(sample) - sample.c_true) ** 2)
            revision_latent_sq.append((revision.predict(sample) - sample.c_true) ** 2)
        fixed.update(sample)
        revision.update(sample)

    fit_a = fit_single_parent(revision.history, "A")
    fit_b = fit_single_parent(revision.history, "B")
    gap = abs(fit_a.bic - fit_b.bic)
    decisive_false_structure = revision.selected_parent == "A" and gap >= 2.0
    return {
        "seed": seed,
        "fixed_latent_mse": statistics.mean(fixed_latent_sq),
        "revision_latent_mse": statistics.mean(revision_latent_sq),
        "final_parent_is_B": revision.selected_parent == "B",
        "decisive_false_structure": decisive_false_structure,
        "final_bic_gap": gap,
    }


if __name__ == "__main__":
    rows = [run_one(seed) for seed in range(30)]
    print("| seeds | fixed-parent latent MSE | revision latent MSE | final B selection rate | decisive false structure rate |")
    print("|---:|---:|---:|---:|---:|")
    print(
        f"| {len(rows)} | "
        f"{statistics.mean(float(r['fixed_latent_mse']) for r in rows):.4f} | "
        f"{statistics.mean(float(r['revision_latent_mse']) for r in rows):.4f} | "
        f"{sum(bool(r['final_parent_is_B']) for r in rows) / len(rows):.2f} | "
        f"{sum(bool(r['decisive_false_structure']) for r in rows) / len(rows):.2f} |"
    )
