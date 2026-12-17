"""R2-B: online revision across parent sets and function families."""
from __future__ import annotations

import statistics

from awia.mechanism_models import MechanismFamilyRevisionModel
from awia.models import ParameterOnlyModel
from awia.synthetic import generate_stream


def run_nonlinear(seed: int):
    stream = generate_stream(
        seed=seed, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    linear_baseline = ParameterOnlyModel(window=100)
    for sample in stream[:500]:
        model.update(sample)
        linear_baseline.update(sample)
    pre_change_family = model.function_consensus
    errors = []
    baseline_errors = []
    for sample in stream[500:]:
        errors.append((model.predict(sample) - sample.c_true) ** 2)
        baseline_errors.append((linear_baseline.predict(sample) - sample.c_true) ** 2)
        model.update(sample)
        linear_baseline.update(sample)
    return {
        "pre_change_family": pre_change_family,
        "parent": model.parent_consensus,
        "family": model.function_consensus,
        "parent_revisions": model.parent_revision_count,
        "function_revisions": model.function_revision_count,
        "latent_mse": statistics.mean(errors),
        "linear_baseline_mse": statistics.mean(baseline_errors),
    }


def run_structure_change(seed: int):
    stream = generate_stream(
        seed=seed + 20_000, before_change=500, after_change=500,
        noise_std=0.05, intervention_probability=0.5, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in stream:
        model.update(sample)
    return {
        "parent": model.parent_consensus or "ambiguous",
        "family": model.function_consensus or "ambiguous",
        "parent_revisions": model.parent_revision_count,
        "function_revisions": model.function_revision_count,
    }


def run_observational_equivalence(seed: int):
    stream = generate_stream(
        seed=seed + 40_000, before_change=500, after_change=500,
        noise_std=0.05, intervention_probability=0.0, b_noise_std=0.0,
        post_change_regime="A_to_C",
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in stream:
        model.update(sample)
    return {
        "parent_ambiguous": model.parent_consensus is None,
        "family": model.function_consensus or "ambiguous",
    }


if __name__ == "__main__":
    nonlinear = [run_nonlinear(seed) for seed in range(30)]
    structure = [run_structure_change(seed) for seed in range(30)]
    observational = [run_observational_equivalence(seed) for seed in range(30)]

    print("| seeds | pre-change linear consensus rate | pre-change ambiguous rate | nonlinear final B-parent rate | nonlinear final quadratic rate | mean parent revisions | mean function revisions | fixed linear-B MSE | family-model MSE |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    print(
        f"| 30 | {sum(r['pre_change_family'] == 'linear' for r in nonlinear) / 30:.2f} | "
        f"{sum(r['pre_change_family'] is None for r in nonlinear) / 30:.2f} | "
        f"{sum(r['parent'] == 'B' for r in nonlinear) / 30:.2f} | "
        f"{sum(r['family'] == 'quadratic' for r in nonlinear) / 30:.2f} | "
        f"{statistics.mean(r['parent_revisions'] for r in nonlinear):.2f} | "
        f"{statistics.mean(r['function_revisions'] for r in nonlinear):.2f} | "
        f"{statistics.mean(r['linear_baseline_mse'] for r in nonlinear):.4f} | "
        f"{statistics.mean(r['latent_mse'] for r in nonlinear):.4f} |"
    )
    print()
    print("| seeds | true structure-change final A-parent rate | final linear rate | mean parent revisions | mean function revisions |")
    print("|---:|---:|---:|---:|---:|")
    print(
        f"| 30 | {sum(r['parent'] == 'A' for r in structure) / 30:.2f} | "
        f"{sum(r['family'] == 'linear' for r in structure) / 30:.2f} | "
        f"{statistics.mean(r['parent_revisions'] for r in structure):.2f} | "
        f"{statistics.mean(r['function_revisions'] for r in structure):.2f} |"
    )
    print()
    print("| seeds | observational parent ambiguity rate | final linear-family consensus rate |")
    print("|---:|---:|---:|")
    print(
        f"| 30 | {sum(r['parent_ambiguous'] for r in observational) / 30:.2f} | "
        f"{sum(r['family'] == 'linear' for r in observational) / 30:.2f} |"
    )
