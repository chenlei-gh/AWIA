"""AR(1) temporal-noise stress test across IID and moving-block bootstrap lengths."""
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

SEEDS = range(120, 150)
CONFIDENCE = 1.0 - 0.05 / 4.0
AR1 = 0.7


def run_one(seed: int, regime: str, distribution: str, block_size: int) -> dict[str, object]:
    stream = generate_stream(
        seed=seed,
        before_change=600,
        after_change=600,
        noise_std=0.05,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime=regime,
        noise_distribution=distribution,
        noise_ar1=AR1,
    )
    samples = stream[600:]
    if not samples or any(sample.regime != regime for sample in samples):
        raise AssertionError("temporal audit must use only the requested post-change regime")

    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in samples:
        model.update(sample)
    parent = model.parent_consensus
    if parent is None:
        return {"run": False, "gaussian": "not_run", "robust": "not_run"}

    mean_statuses = (
        audit_polynomial_candidate_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 1_000, bootstrap_block_size=block_size,
        ).status,
        audit_additional_parent_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 2_000, bootstrap_block_size=block_size,
        ).status,
        audit_interaction_coverage(
            samples, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 3_000, bootstrap_block_size=block_size,
        ).status,
    )
    if any(status != "not_detected" for status in mean_statuses):
        return {"run": False, "gaussian": "not_run", "robust": "not_run"}

    gaussian = audit_heteroscedastic_noise(
        samples, parent, bootstrap_samples=300,
        confidence_level=CONFIDENCE, seed=seed + 4_000,
        bootstrap_block_size=block_size,
    )
    robust = audit_heteroscedastic_noise_robust(
        samples, parent, bootstrap_samples=300,
        confidence_level=CONFIDENCE, seed=seed + 5_000,
        bootstrap_block_size=block_size,
    )
    return {"run": True, "gaussian": gaussian.status, "robust": robust.status}


def rate(rows: list[dict[str, object]], key: str, value: object) -> float:
    return sum(row[key] == value for row in rows) / len(rows)


if __name__ == "__main__":
    scenarios = (
        ("Gaussian homoskedastic AR(1)", "B_to_C", "gaussian"),
        ("Gaussian heteroscedastic AR(1)", "B_to_C_heteroscedastic", "gaussian"),
        ("Student-t3 homoskedastic AR(1)", "B_to_C", "student_t3"),
        ("Student-t3 heteroscedastic AR(1)", "B_to_C_heteroscedastic", "student_t3"),
    )
    print(f"# AR(1) noise correlation={AR1}; seed cohort={SEEDS.start}-{SEEDS.stop - 1}")
    for mode, block_size in (
        ("IID bootstrap", 1),
        ("moving-block bootstrap (L=5)", 5),
        ("moving-block bootstrap (L=10)", 10),
        ("moving-block bootstrap (L=20)", 20),
    ):
        print(f"## {mode}")
        print("| truth | seeds | gate/run rate | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | robust misspecified | robust not-detected | robust inconclusive |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
        for label, regime, distribution in scenarios:
            rows = [run_one(seed, regime, distribution, block_size) for seed in SEEDS]
            print(
                f"| {label} | {len(rows)} | {rate(rows, 'run', True):.2f} | "
                f"{rate(rows, 'gaussian', 'misspecified'):.2f} | "
                f"{rate(rows, 'gaussian', 'not_detected'):.2f} | "
                f"{rate(rows, 'gaussian', 'inconclusive'):.2f} | "
                f"{rate(rows, 'robust', 'misspecified'):.2f} | "
                f"{rate(rows, 'robust', 'not_detected'):.2f} | "
                f"{rate(rows, 'robust', 'inconclusive'):.2f} |"
            )
