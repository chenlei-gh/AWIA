"""Run a multi-seed identifiability and adaptation sweep.

This is a diagnostic benchmark, not a claim that the candidate-selection
baseline is a general causal discovery algorithm.
"""

from __future__ import annotations

import statistics

from awia.models import MechanismRevisionModel, ParameterOnlyModel, fit_single_parent
from awia.synthetic import generate_stream
from awia.causal_status import CausalClaimEvidence, assess_causal_claim


def run_one(seed: int, intervention_probability: float) -> dict[str, float | int | str]:
    before, after, window = 500, 500, 100
    stream = generate_stream(
        seed=seed,
        before_change=before,
        after_change=after,
        noise_std=0.05,
        intervention_probability=intervention_probability,
        # With no intervention, B=2A exactly: A and B are observationally
        # indistinguishable as linear parents. Randomized do(B) breaks this.
        b_noise_std=0.0,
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
                current_a = fit_single_parent(revision.history, "A")
                current_b = fit_single_parent(revision.history, "B")
                if abs(current_a.bic - current_b.bic) >= 2.0:
                    first_correct_at = index - before

        fixed.update(sample)
        revision.update(sample)

    final_a = fit_single_parent(revision.history, "A")
    final_b = fit_single_parent(revision.history, "B")
    final_gap = abs(final_a.bic - final_b.bic)
    decisive = revision.selected_parent == "A" and final_gap >= 2.0
    verified_intervention = intervention_probability > 0.0
    assessment = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="adequate",
            candidate_space_exhaustive=True,
            function_space_validated=True,
            unique_claim_identified=verified_intervention and decisive,
            randomized_intervention_verified=verified_intervention,
            intervention_compliance_verified=verified_intervention,
            partial_constraints_identified=(
                not verified_intervention and abs(final_gap) < 1e-6
            ),
        )
    )

    return {
        "seed": seed,
        "intervention_probability": intervention_probability,
        "fixed_parent_post_change_mse": statistics.mean(fixed_sq),
        "candidate_revision_post_change_mse": statistics.mean(revision_sq),
        "final_selected_parent": revision.selected_parent or "none",
        "final_bic_gap": final_gap,
        "decisive_A": decisive,
        "causal_status": assessment.status,
        "detection_delay": first_correct_at if first_correct_at is not None else after,
    }


def run_sweep(seeds: range = range(30)) -> list[dict[str, float | int | str]]:
    rows = []
    for probability in (0.0, 0.5, 1.0):
        for seed in seeds:
            rows.append(run_one(seed, probability))
    return rows


def summarize(rows: list[dict[str, float | int | str]]) -> None:
    print("| P(do(B)) | n | fixed MSE | revision MSE | decisive A rate | identified rate | partially identified rate | mean BIC gap | mean decisive delay |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for probability in (0.0, 0.5, 1.0):
        group = [r for r in rows if r["intervention_probability"] == probability]
        fixed = [float(r["fixed_parent_post_change_mse"]) for r in group]
        revised = [float(r["candidate_revision_post_change_mse"]) for r in group]
        detected = [int(r["detection_delay"]) for r in group]
        decisive_a = sum(bool(r["decisive_A"]) for r in group) / len(group)
        identified = sum(r["causal_status"] == "identified" for r in group) / len(group)
        partially_identified = sum(r["causal_status"] == "partially_identified" for r in group) / len(group)
        gaps = [float(r["final_bic_gap"]) for r in group]
        print(
            f"| {probability:.1f} | {len(group)} | {statistics.mean(fixed):.4f} "
            f"| {statistics.mean(revised):.4f} | {decisive_a:.2f} | "
            f"{identified:.2f} | {partially_identified:.2f} | "
            f"{statistics.mean(gaps):.3f} | {statistics.mean(detected):.1f} |"
        )


if __name__ == "__main__":
    results = run_sweep()
    summarize(results)
