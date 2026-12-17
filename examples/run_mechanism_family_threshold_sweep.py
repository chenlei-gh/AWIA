"""Sensitivity analysis for the BIC near-optimal candidate-set threshold."""
from __future__ import annotations
import statistics
from awia.mechanism_models import MechanismFamilyRevisionModel
from awia.models import ParameterOnlyModel
from awia.synthetic import generate_stream

THRESHOLDS = (2.0, 4.0, 8.0)
SEEDS = range(20)

def nonlinear(seed: int, delta: float):
    stream = generate_stream(
        seed=seed, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20, ambiguity_delta=delta)
    baseline = ParameterOnlyModel(window=100)
    for sample in stream[:500]:
        model.update(sample)
        baseline.update(sample)
    pre_family = model.function_consensus
    errors, baseline_errors = [], []
    for sample in stream[500:]:
        errors.append((model.predict(sample) - sample.c_true) ** 2)
        baseline_errors.append((baseline.predict(sample) - sample.c_true) ** 2)
        model.update(sample)
        baseline.update(sample)
    return {
        "pre_linear": pre_family == "linear",
        "pre_ambiguous": pre_family is None,
        "final_B": model.parent_consensus == "B",
        "final_quadratic": model.function_consensus == "quadratic",
        "parent_revisions": model.parent_revision_count,
        "function_revisions": model.function_revision_count,
        "baseline_mse": statistics.mean(baseline_errors),
        "model_mse": statistics.mean(errors),
    }

def structure(seed: int, delta: float):
    stream = generate_stream(
        seed=seed + 20_000, before_change=500, after_change=500,
        noise_std=0.05, intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20, ambiguity_delta=delta)
    for sample in stream:
        model.update(sample)
    return {
        "final_A": model.parent_consensus == "A",
        "final_linear": model.function_consensus == "linear",
        "parent_revisions": model.parent_revision_count,
        "function_revisions": model.function_revision_count,
    }

def observational(seed: int, delta: float):
    stream = generate_stream(
        seed=seed + 40_000, before_change=500, after_change=500,
        noise_std=0.05, intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20, ambiguity_delta=delta)
    for sample in stream:
        model.update(sample)
    return {
        "parent_ambiguous": model.parent_consensus is None,
        "function_linear": model.function_consensus == "linear",
    }

def rate(rows, key: str) -> float:
    return sum(bool(row[key]) for row in rows) / len(rows)

if __name__ == "__main__":
    print("Same 20 seeds across thresholds; diagnostic sweep, not a post-hoc guarantee.")
    print("| delta | nonlinear pre-linear rate | pre-ambiguous rate | final B rate | final quadratic rate | parent revisions | function revisions | linear baseline MSE | family model MSE |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for delta in THRESHOLDS:
        rows = [nonlinear(seed, delta) for seed in SEEDS]
        print(
            f"| {delta:.1f} | {rate(rows, 'pre_linear'):.2f} | "
            f"{rate(rows, 'pre_ambiguous'):.2f} | {rate(rows, 'final_B'):.2f} | "
            f"{rate(rows, 'final_quadratic'):.2f} | "
            f"{statistics.mean(r['parent_revisions'] for r in rows):.2f} | "
            f"{statistics.mean(r['function_revisions'] for r in rows):.2f} | "
            f"{statistics.mean(r['baseline_mse'] for r in rows):.4f} | "
            f"{statistics.mean(r['model_mse'] for r in rows):.4f} |"
        )
    print()
    print("| delta | structure final A rate | structure final linear rate | parent revisions | function revisions | observational parent ambiguity rate |")
    print("|---:|---:|---:|---:|---:|---:|")
    for delta in THRESHOLDS:
        structures = [structure(seed, delta) for seed in SEEDS]
        obs = [observational(seed, delta) for seed in SEEDS]
        print(
            f"| {delta:.1f} | {rate(structures, 'final_A'):.2f} | "
            f"{rate(structures, 'final_linear'):.2f} | "
            f"{statistics.mean(r['parent_revisions'] for r in structures):.2f} | "
            f"{statistics.mean(r['function_revisions'] for r in structures):.2f} | "
            f"{rate(obs, 'parent_ambiguous'):.2f} |"
        )
