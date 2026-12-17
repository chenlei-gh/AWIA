"""AR(1) temporal-noise stress test with paired IID/MBB interval summaries."""
from __future__ import annotations

import statistics
from collections.abc import Callable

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
BOOTSTRAPS = (
    ("IID bootstrap", 1),
    ("moving-block bootstrap (L=5)", 5),
    ("moving-block bootstrap (L=10)", 10),
    ("moving-block bootstrap (L=20)", 20),
)


def _metric(result: object, prefix: str) -> dict[str, object]:
    if prefix == "gaussian":
        improvement = result.nll_improvement
        low = result.nll_improvement_ci_low
        high = result.nll_improvement_ci_high
    else:
        improvement = result.loss_improvement
        low = result.loss_improvement_ci_low
        high = result.loss_improvement_ci_high
    return {
        "status": result.status,
        "improvement": improvement,
        "ci_low": low,
        "ci_high": high,
        "ci_width": high - low,
    }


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
        return {"run": False, "gaussian": None, "robust": None}

    # Freeze the mean-model adequacy gate to IID bootstrap for every arm.
    # Otherwise each block length selects a different seed cohort, making
    # interval-width comparisons confounded by gate selection.
    mean_statuses = (
        audit_polynomial_candidate_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 1_000, bootstrap_block_size=1,
        ).status,
        audit_additional_parent_coverage(
            samples, parent, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 2_000, bootstrap_block_size=1,
        ).status,
        audit_interaction_coverage(
            samples, bootstrap_samples=300, confidence_level=CONFIDENCE,
            seed=seed + 3_000, bootstrap_block_size=1,
        ).status,
    )
    if any(status != "not_detected" for status in mean_statuses):
        return {"run": False, "gaussian": None, "robust": None}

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
    return {
        "run": True,
        "gaussian": _metric(gaussian, "gaussian"),
        "robust": _metric(robust, "robust"),
    }


def _quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("quantile requires at least one value")
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _rate(rows: list[dict[str, object]], status: str) -> float:
    return sum(row["status"] == status for row in rows) / len(rows) if rows else 0.0


def _summary(rows: dict[int, dict[str, object]], method: str) -> dict[str, object]:
    executed = [row[method] for row in rows.values() if row["run"]]
    if not executed:
        return {"n_run": 0}
    gains = [float(item["improvement"]) for item in executed]
    widths = [float(item["ci_width"]) for item in executed]
    return {
        "n_run": len(executed),
        "misspecified": _rate(executed, "misspecified"),
        "not_detected": _rate(executed, "not_detected"),
        "inconclusive": _rate(executed, "inconclusive"),
        "gain_median": statistics.median(gains),
        "gain_q25": _quantile(gains, 0.25),
        "gain_q75": _quantile(gains, 0.75),
        "width_median": statistics.median(widths),
        "width_q25": _quantile(widths, 0.25),
        "width_q75": _quantile(widths, 0.75),
    }


def _print_summary_table(rows_by_seed: dict[int, dict[str, object]], method: str) -> None:
    unit = "NLL gain" if method == "gaussian" else "Laplace-loss gain"
    print(f"### {method} probe ({unit}; CI level={CONFIDENCE:.4f})")
    print(
        "| truth | gate n/30 | misspecified | not-detected | inconclusive | "
        f"median gain [Q1,Q3] | median CI width [Q1,Q3] |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|")
    for label, _, _ in SCENARIOS:
        rows = SCENARIO_RESULTS[label]
        summary = _summary(rows, method)
        n_run = int(summary["n_run"])
        if n_run == 0:
            print(f"| {label} | 0/30 | — | — | — | — | — |")
            continue
        print(
            f"| {label} | {n_run}/30 | {summary['misspecified']:.2f} | "
            f"{summary['not_detected']:.2f} | {summary['inconclusive']:.2f} | "
            f"{summary['gain_median']:.5g} "
            f"[{summary['gain_q25']:.5g},{summary['gain_q75']:.5g}] | "
            f"{summary['width_median']:.5g} "
            f"[{summary['width_q25']:.5g},{summary['width_q75']:.5g}] |"
        )


def _print_paired_deltas(
    current: dict[str, dict[int, dict[str, object]]],
    baseline: dict[str, dict[int, dict[str, object]]],
    method: str,
    block_label: str,
) -> None:
    print(f"### {method}: paired delta vs IID — {block_label}")
    print("| truth | median Δgain [Q1,Q3] | median ΔCI width [Q1,Q3] |")
    print("|---|---:|---:|")
    for label, _, _ in SCENARIOS:
        deltas_gain = []
        deltas_width = []
        for seed in SEEDS:
            current_row = current[label][seed]
            base_row = baseline[label][seed]
            if not current_row["run"] or not base_row["run"]:
                continue
            deltas_gain.append(
                float(current_row[method]["improvement"])
                - float(base_row[method]["improvement"])
            )
            deltas_width.append(
                float(current_row[method]["ci_width"])
                - float(base_row[method]["ci_width"])
            )
        if not deltas_gain:
            print(f"| {label} | — | — |")
            continue
        print(
            f"| {label} | {statistics.median(deltas_gain):.5g} "
            f"[{_quantile(deltas_gain, 0.25):.5g},{_quantile(deltas_gain, 0.75):.5g}] | "
            f"{statistics.median(deltas_width):.5g} "
            f"[{_quantile(deltas_width, 0.25):.5g},{_quantile(deltas_width, 0.75):.5g}] |"
        )


SCENARIOS = (
    ("Gaussian homoskedastic AR(1)", "B_to_C", "gaussian"),
    ("Gaussian heteroscedastic AR(1)", "B_to_C_heteroscedastic", "gaussian"),
    ("Student-t3 innovation homoskedastic AR(1)", "B_to_C", "student_t3"),
    ("Student-t3 innovation heteroscedastic AR(1)", "B_to_C_heteroscedastic", "student_t3"),
)
SCENARIO_RESULTS: dict[str, dict[int, dict[str, object]]] = {}


if __name__ == "__main__":
    print(
        f"# AR(1) noise rho={AR1}; seeds={SEEDS.start}-{SEEDS.stop - 1}; "
        f"bootstrap replicates=300; per-interval confidence={CONFIDENCE:.4f}"
    )
    results_by_block: dict[int, dict[str, dict[int, dict[str, object]]]] = {}
    for block_label, block_size in BOOTSTRAPS:
        scenario_results: dict[str, dict[int, dict[str, object]]] = {}
        for label, regime, distribution in SCENARIOS:
            scenario_results[label] = {
                seed: run_one(seed, regime, distribution, block_size) for seed in SEEDS
            }
        results_by_block[block_size] = scenario_results

    # The frozen gate must yield exactly the same evaluated seeds for all
    # bootstrap arms; fail rather than silently compare different cohorts.
    reference_masks = {
        label: tuple(results_by_block[1][label][seed]["run"] for seed in SEEDS)
        for label, _, _ in SCENARIOS
    }
    for block_label, block_size in BOOTSTRAPS[1:]:
        for label, _, _ in SCENARIOS:
            mask = tuple(
                results_by_block[block_size][label][seed]["run"] for seed in SEEDS
            )
            if mask != reference_masks[label]:
                raise AssertionError(
                    f"gate cohort changed for {label} under {block_label}"
                )

    for block_label, block_size in BOOTSTRAPS:
        print(f"\n## {block_label}")
        SCENARIO_RESULTS = results_by_block[block_size]
        for method in ("gaussian", "robust"):
            _print_summary_table({}, method)

    iid = results_by_block[1]
    for block_label, block_size in BOOTSTRAPS[1:]:
        print(f"\n## Paired comparison: {block_label} versus IID")
        for method in ("gaussian", "robust"):
            _print_paired_deltas(
                results_by_block[block_size], iid, method, block_label
            )
