"""Paired comparison of Gaussian log-square and robust log-absolute noise probes."""
from __future__ import annotations

from awia.mechanism_models import (
    MechanismFamilyRevisionModel,
    audit_polynomial_candidate_coverage,
    audit_additional_parent_coverage,
    audit_interaction_coverage,
    audit_heteroscedastic_noise,
    audit_heteroscedastic_noise_robust,
)
from awia.synthetic import generate_stream

SEEDS = range(30)
CONFIDENCE = 1.0 - 0.05 / 4.0


def run_one(seed: int, regime: str, distribution: str) -> dict[str, object]:
    stream = generate_stream(
        seed=seed,
        before_change=600,
        after_change=600,
        noise_std=0.05,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime=regime,
        noise_distribution=distribution,
    )
    samples = stream[600:]
    if not samples or any(sample.regime != regime for sample in samples):
        raise AssertionError("comparison must use only the requested post-change regime")

    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in samples:
        model.update(sample)
    parent = model.parent_consensus
    if parent is None:
        return {"run": False, "gaussian": "not_run", "robust": "not_run"}

    mean_statuses = (
        audit_polynomial_candidate_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 1_000,
        ).status,
        audit_additional_parent_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 2_000,
        ).status,
        audit_interaction_coverage(
            samples, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 3_000,
        ).status,
    )
    if any(status != "not_detected" for status in mean_statuses):
        return {"run": False, "gaussian": "not_run", "robust": "not_run"}

    gaussian = audit_heteroscedastic_noise(
        samples, parent, bootstrap_samples=300,
        confidence_level=CONFIDENCE, seed=seed + 4_000,
    )
    robust = audit_heteroscedastic_noise_robust(
        samples, parent, bootstrap_samples=300,
        confidence_level=CONFIDENCE, seed=seed + 5_000,
    )
    return {"run": True, "gaussian": gaussian.status, "robust": robust.status}


def rate(rows: list[dict[str, object]], key: str, value: object) -> float:
    return sum(row[key] == value for row in rows) / len(rows)


if __name__ == "__main__":
    scenarios = (
        ("Gaussian homoskedastic", "B_to_C", "gaussian"),
        ("Gaussian heteroscedastic", "B_to_C_heteroscedastic", "gaussian"),
        ("Laplace homoskedastic", "B_to_C", "laplace"),
        ("Student-t3 homoskedastic", "B_to_C", "student_t3"),
        ("Student-t3 heteroscedastic", "B_to_C_heteroscedastic", "student_t3"),
    )
    print("| truth | seeds | gate/run rate | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | robust misspecified | robust not-detected | robust inconclusive |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, regime, distribution in scenarios:
        rows = [run_one(seed, regime, distribution) for seed in SEEDS]
        gate_rate = rate(rows, "run", True)
        print(
            f"| {label} | {len(rows)} | {gate_rate:.2f} | "
            f"{rate(rows, 'gaussian', 'misspecified'):.2f} | "
            f"{rate(rows, 'gaussian', 'not_detected'):.2f} | "
            f"{rate(rows, 'gaussian', 'inconclusive'):.2f} | "
            f"{rate(rows, 'robust', 'misspecified'):.2f} | "
            f"{rate(rows, 'robust', 'not_detected'):.2f} | "
            f"{rate(rows, 'robust', 'inconclusive'):.2f} |"
        )
