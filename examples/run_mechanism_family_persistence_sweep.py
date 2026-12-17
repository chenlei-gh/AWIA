"""R2-B2 persistence sweep: raw versus temporally confirmed consensus."""

from __future__ import annotations

import statistics

from awia.mechanism_models import MechanismFamilyRevisionModel
from awia.models import ParameterOnlyModel
from awia.synthetic import generate_stream

PATIENCE_VALUES = (1, 5, 10)
SEEDS = range(20)


def run_nonlinear(seed: int, patience: int):
    stream = generate_stream(
        seed=seed, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    model = MechanismFamilyRevisionModel(
        window=100, min_samples=20, ambiguity_delta=2.0,
        revision_patience=patience,
    )
    baseline = ParameterOnlyModel(window=100)
    for sample in stream[:500]:
        model.update(sample)
        baseline.update(sample)
    pre_raw_family = model.function_consensus
    pre_confirmed_family = model.confirmed_function_consensus

    errors, baseline_errors = [], []
    function_delay_raw = None
    function_delay_confirmed = None
    for offset, sample in enumerate(stream[500:]):
        errors.append((model.predict(sample) - sample.c_true) ** 2)
        baseline_errors.append((baseline.predict(sample) - sample.c_true) ** 2)
        model.update(sample)
        baseline.update(sample)
        if function_delay_raw is None and model.function_consensus == "quadratic":
            function_delay_raw = offset
        if function_delay_confirmed is None and model.confirmed_function_consensus == "quadratic":
            function_delay_confirmed = offset

    return {
        "pre_raw_linear": pre_raw_family == "linear",
        "pre_confirmed_linear": pre_confirmed_family == "linear",
        "final_raw_B": model.parent_consensus == "B",
        "final_confirmed_B": model.confirmed_parent_consensus == "B",
        "final_raw_quadratic": model.function_consensus == "quadratic",
        "final_confirmed_quadratic": model.confirmed_function_consensus == "quadratic",
        "raw_parent_revisions": model.parent_revision_count,
        "confirmed_parent_revisions": model.confirmed_parent_revision_count,
        "raw_function_revisions": model.function_revision_count,
        "confirmed_function_revisions": model.confirmed_function_revision_count,
        "raw_function_delay": function_delay_raw if function_delay_raw is not None else 500,
        "confirmed_function_delay": function_delay_confirmed if function_delay_confirmed is not None else 500,
        "baseline_mse": statistics.mean(baseline_errors),
        "model_mse": statistics.mean(errors),
    }


def run_structure(seed: int, patience: int):
    stream = generate_stream(
        seed=seed + 20_000, before_change=500, after_change=500,
        noise_std=0.05, intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(
        window=100, min_samples=20, ambiguity_delta=2.0,
        revision_patience=patience,
    )
    for sample in stream[:500]:
        model.update(sample)
    pre_confirmed_parent = model.confirmed_parent_consensus
    parent_delay = None
    function_delay = None
    for offset, sample in enumerate(stream[500:]):
        model.update(sample)
        if parent_delay is None and model.confirmed_parent_consensus == "A":
            parent_delay = offset
        if function_delay is None and model.confirmed_function_consensus == "linear":
            function_delay = offset
    return {
        "pre_confirmed_B": pre_confirmed_parent == "B",
        "final_raw_A": model.parent_consensus == "A",
        "final_confirmed_A": model.confirmed_parent_consensus == "A",
        "final_raw_linear": model.function_consensus == "linear",
        "final_confirmed_linear": model.confirmed_function_consensus == "linear",
        "raw_parent_revisions": model.parent_revision_count,
        "confirmed_parent_revisions": model.confirmed_parent_revision_count,
        "raw_function_revisions": model.function_revision_count,
        "confirmed_function_revisions": model.confirmed_function_revision_count,
        "confirmed_parent_delay": parent_delay if parent_delay is not None else 500,
        "confirmed_function_delay": function_delay if function_delay is not None else 500,
    }


def run_observational(seed: int, patience: int):
    stream = generate_stream(
        seed=seed + 40_000, before_change=500, after_change=500,
        noise_std=0.05, intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(
        window=100, min_samples=20, ambiguity_delta=2.0,
        revision_patience=patience,
    )
    for sample in stream:
        model.update(sample)
    return {
        "raw_parent_ambiguous": model.parent_consensus is None,
        "confirmed_parent_ambiguous": model.confirmed_parent_consensus is None,
    }


def rate(rows, key: str) -> float:
    return sum(bool(row[key]) for row in rows) / len(rows)


if __name__ == "__main__":
    print("| patience | pre-change raw linear | pre-change confirmed linear | final raw B | final confirmed B | final raw quadratic | final confirmed quadratic | raw/confirmed function revisions | raw/confirmed function delay | linear baseline MSE | family model MSE |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for patience in PATIENCE_VALUES:
        rows = [run_nonlinear(seed, patience) for seed in SEEDS]
        print(
            f"| {patience} | {rate(rows, 'pre_raw_linear'):.2f} | "
            f"{rate(rows, 'pre_confirmed_linear'):.2f} | "
            f"{rate(rows, 'final_raw_B'):.2f} | {rate(rows, 'final_confirmed_B'):.2f} | "
            f"{rate(rows, 'final_raw_quadratic'):.2f} | {rate(rows, 'final_confirmed_quadratic'):.2f} | "
            f"{statistics.mean(r['raw_function_revisions'] for r in rows):.2f}/"
            f"{statistics.mean(r['confirmed_function_revisions'] for r in rows):.2f} | "
            f"{statistics.mean(r['raw_function_delay'] for r in rows):.1f}/"
            f"{statistics.mean(r['confirmed_function_delay'] for r in rows):.1f} | "
            f"{statistics.mean(r['baseline_mse'] for r in rows):.4f} | "
            f"{statistics.mean(r['model_mse'] for r in rows):.4f} |"
        )

    print()
    print("| patience | pre-change confirmed B | final raw A | final confirmed A | final raw linear | final confirmed linear | raw/confirmed parent revisions | raw/confirmed family revisions | parent detection delay |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for patience in PATIENCE_VALUES:
        rows = [run_structure(seed, patience) for seed in SEEDS]
        print(
            f"| {patience} | {rate(rows, 'pre_confirmed_B'):.2f} | "
            f"{rate(rows, 'final_raw_A'):.2f} | {rate(rows, 'final_confirmed_A'):.2f} | "
            f"{rate(rows, 'final_raw_linear'):.2f} | {rate(rows, 'final_confirmed_linear'):.2f} | "
            f"{statistics.mean(r['raw_parent_revisions'] for r in rows):.2f}/"
            f"{statistics.mean(r['confirmed_parent_revisions'] for r in rows):.2f} | "
            f"{statistics.mean(r['raw_function_revisions'] for r in rows):.2f}/"
            f"{statistics.mean(r['confirmed_function_revisions'] for r in rows):.2f} | "
            f"{statistics.mean(r['confirmed_parent_delay'] for r in rows):.1f} |"
        )

    print()
    print("| patience | raw parent ambiguity rate | confirmed parent ambiguity rate |")
    print("|---:|---:|---:|")
    for patience in PATIENCE_VALUES:
        rows = [run_observational(seed, patience) for seed in SEEDS]
        print(
            f"| {patience} | {rate(rows, 'raw_parent_ambiguous'):.2f} | "
            f"{rate(rows, 'confirmed_parent_ambiguous'):.2f} |"
        )
