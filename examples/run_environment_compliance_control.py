"""R1-D: environment shifts and randomized-intervention noncompliance."""

from __future__ import annotations

from dataclasses import dataclass
import statistics

from awia.models import MechanismRevisionModel, ParameterOnlyModel
from awia.synthetic import Sample, generate_stream


@dataclass(frozen=True)
class ObservedTrial:
    """Learner-visible fields; actual compliance labels stay in the audit record."""

    a: float
    b: float
    c: float
    b_assigned: bool


def run_environment_shift(seed: int) -> dict[str, float | int | bool]:
    stream = generate_stream(
        seed=seed,
        before_change=500,
        after_change=500,
        noise_std=0.05,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C",
        a_mean_before=0.0,
        a_mean_after=3.0,
        intervention_compliance=1.0,
    )
    fixed = ParameterOnlyModel(window=100)
    revision = MechanismRevisionModel(window=100)
    fixed_errors: list[float] = []
    revision_errors: list[float] = []

    for index, sample in enumerate(stream):
        observed = ObservedTrial(sample.a, sample.b, sample.c, sample.b_assigned)
        if index >= 500:
            fixed_errors.append((fixed.predict(observed) - sample.c_true) ** 2)
            revision_errors.append((revision.predict(observed) - sample.c_true) ** 2)
        fixed.update(observed)
        revision.update(observed)

    return {
        "seed": seed,
        "final_parent_is_B": revision.selected_parent == "B",
        "revision_count": revision.revision_count,
        "fixed_mse": statistics.mean(fixed_errors),
        "revision_mse": statistics.mean(revision_errors),
    }


def run_noncompliance(seed: int) -> dict[str, float | int]:
    target_mean = 2.0
    stream = generate_stream(
        seed=seed + 20_000,
        before_change=1000,
        after_change=1,
        noise_std=0.05,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C",
        intervention_compliance=0.6,
        intervention_target_mean=target_mean,
    )
    assigned = [sample for sample in stream if sample.b_assigned]
    controls = [sample for sample in stream if not sample.b_assigned]
    if not assigned or not controls:
        raise RuntimeError("both assignment and control groups are required")

    compliance = sum(sample.b_intervened for sample in assigned) / len(assigned)
    first_stage = (
        statistics.mean(sample.b for sample in assigned)
        - statistics.mean(sample.b for sample in controls)
    )
    reduced_form = (
        statistics.mean(sample.c for sample in assigned)
        - statistics.mean(sample.c for sample in controls)
    )
    wald = reduced_form / first_stage if abs(first_stage) > 1e-12 else float("nan")
    # This is the biased estimate obtained by assuming every assigned unit
    # received the target treatment, rather than using the observed first stage.
    naive_full_compliance = reduced_form / target_mean

    # The learner receives assignment Z, but not the hidden actual-compliance flag.
    model = MechanismRevisionModel(window=200)
    for sample in stream:
        model.update(
            ObservedTrial(sample.a, sample.b, sample.c, sample.b_assigned)
        )

    return {
        "seed": seed,
        "assignment_rate": len(assigned) / len(stream),
        "compliance_rate": compliance,
        "actual_intervention_rate": sum(s.b_intervened for s in stream) / len(stream),
        "first_stage": first_stage,
        "reduced_form": reduced_form,
        "wald_estimate": wald,
        "naive_full_compliance_estimate": naive_full_compliance,
        "model_parent_is_B": int(model.selected_parent == "B"),
    }


if __name__ == "__main__":
    env_rows = [run_environment_shift(seed) for seed in range(30)]
    compliance_rows = [run_noncompliance(seed) for seed in range(30)]
    print("Environment shift: A mean changes 0 -> 3; C = 3B remains invariant.")
    print("| seeds | final B selection rate | mean parent switches | fixed-B latent MSE | revision latent MSE |")
    print("|---:|---:|---:|---:|---:|")
    print(
        f"| {len(env_rows)} | "
        f"{sum(bool(r['final_parent_is_B']) for r in env_rows) / len(env_rows):.2f} | "
        f"{statistics.mean(int(r['revision_count']) for r in env_rows):.2f} | "
        f"{statistics.mean(float(r['fixed_mse']) for r in env_rows):.4f} | "
        f"{statistics.mean(float(r['revision_mse']) for r in env_rows):.4f} |"
    )
    print()
    print("Intervention noncompliance: 50% randomized assignment; 60% compliance among assigned; target mean B=2.")
    print("| seeds | assignment rate | compliance among assigned | actual intervention rate | first stage | reduced form | Wald estimate | naive full-compliance estimate | B-parent selection rate |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    print(
        f"| {len(compliance_rows)} | "
        f"{statistics.mean(float(r['assignment_rate']) for r in compliance_rows):.2f} | "
        f"{statistics.mean(float(r['compliance_rate']) for r in compliance_rows):.3f} | "
        f"{statistics.mean(float(r['actual_intervention_rate']) for r in compliance_rows):.3f} | "
        f"{statistics.mean(float(r['first_stage']) for r in compliance_rows):.3f} | "
        f"{statistics.mean(float(r['reduced_form']) for r in compliance_rows):.3f} | "
        f"{statistics.mean(float(r['wald_estimate']) for r in compliance_rows):.3f} | "
        f"{statistics.mean(float(r['naive_full_compliance_estimate']) for r in compliance_rows):.3f} | "
        f"{statistics.mean(int(r['model_parent_is_B']) for r in compliance_rows):.2f} |"
    )
