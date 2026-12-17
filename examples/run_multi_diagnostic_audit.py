"""R2-C2: multi-probe adequacy audit across Gaussian and non-Gaussian noise."""
from __future__ import annotations
import statistics
from awia.mechanism_models import (
    MechanismFamilyRevisionModel,
    audit_polynomial_candidate_coverage,
    audit_interaction_coverage,
    audit_heteroscedastic_noise,
    audit_additional_parent_coverage,
)
from awia.synthetic import generate_stream

# Four probe families share a Bonferroni-adjusted confidence allocation.
CONFIDENCE = 1.0 - 0.05 / 4.0
SEEDS = range(30)


def audit_stream(seed: int, regime: str, noise_distribution: str = "gaussian"):
    stream = generate_stream(
        seed=seed, before_change=600, after_change=600, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0, post_change_regime=regime,
        noise_distribution=noise_distribution,
    )
    # Keep the audit strictly inside the post-change regime. The pre-change
    # segment is deliberately excluded from training and validation.
    samples = stream[600:]
    if not samples or any(sample.regime != regime for sample in samples):
        raise AssertionError("multi-probe audit must use only post-change samples")
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in samples:
        model.update(sample)
    parent = model.parent_consensus
    if parent is None:
        polynomial_status = "inconclusive"
    else:
        polynomial_status = audit_polynomial_candidate_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 1_000,
        ).status
    interaction_status = audit_interaction_coverage(
        samples, bootstrap_samples=300, confidence_level=CONFIDENCE, seed=seed + 3_000
    ).status
    if parent is None:
        additional_parent_status = "inconclusive"
    else:
        additional_parent_status = audit_additional_parent_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 4_000,
        ).status

    # Residual variance is only interpretable after the tested mean-function
    # probes pass. Otherwise an omitted mean term can masquerade as changing
    # conditional variance. "not_run" is distinct from an inconclusive test.
    mean_probes_passed = (
        polynomial_status == "not_detected"
        and interaction_status == "not_detected"
        and additional_parent_status == "not_detected"
    )
    noise_ran = parent is not None and mean_probes_passed
    noise_status = (
        audit_heteroscedastic_noise(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 2_000,
        ).status
        if noise_ran
        else "not_run"
    )
    overall_statuses = (
        polynomial_status,
        additional_parent_status,
        interaction_status,
        noise_status if noise_ran else "inconclusive",
    )
    overall = (
        "misspecified" if "misspecified" in overall_statuses
        else "inconclusive" if "inconclusive" in overall_statuses
        else "not_detected"
    )
    return {
        "parent_unique": parent is not None,
        "polynomial": polynomial_status,
        "interaction": interaction_status,
        "additional_parent": additional_parent_status,
        "noise": noise_status,
        "noise_ran": noise_ran,
        "overall": overall,
    }


def rate(rows, key, value):
    return sum(row[key] == value for row in rows) / len(rows)


if __name__ == "__main__":
    scenarios = (
        ("quadratic covered", "B_to_C_nonlinear", "gaussian"),
        ("additional parent omitted", "B_and_A_to_C", "gaussian"),
        ("interaction omitted", "B_to_C_interaction", "gaussian"),
        ("heteroscedastic noise", "B_to_C_heteroscedastic", "gaussian"),
        ("linear homoskedastic control", "B_to_C", "gaussian"),
        ("Laplace homoskedastic", "B_to_C", "laplace"),
        ("Student-t3 homoskedastic", "B_to_C", "student_t3"),
        ("Student-t3 heteroscedastic", "B_to_C_heteroscedastic", "student_t3"),
    )
    print("| truth | seeds | unique parent rate | polynomial misspecified | additional parent misspecified | interaction misspecified | noise probe run | noise misspecified | overall misspecified | overall inconclusive |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, regime, noise_distribution in scenarios:
        rows = [audit_stream(seed, regime, noise_distribution) for seed in SEEDS]
        print(
            f"| {label} | {len(rows)} | {rate(rows, 'parent_unique', True):.2f} | "
            f"{rate(rows, 'polynomial', 'misspecified'):.2f} | "
            f"{rate(rows, 'additional_parent', 'misspecified'):.2f} | "
            f"{rate(rows, 'interaction', 'misspecified'):.2f} | "
            f"{rate(rows, 'noise_ran', True):.2f} | "
            f"{rate(rows, 'noise', 'misspecified'):.2f} | "
            f"{rate(rows, 'overall', 'misspecified'):.2f} | "
            f"{rate(rows, 'overall', 'inconclusive'):.2f} |"
        )
