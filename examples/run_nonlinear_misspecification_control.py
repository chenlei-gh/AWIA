"""Negative control: nonlinear mechanism change with an unchanged direct parent."""

from __future__ import annotations

import statistics

from awia.models import MechanismRevisionModel, ParameterOnlyModel
from awia.synthetic import Sample, generate_stream
from awia.causal_status import CausalClaimEvidence, assess_causal_claim


def _solve_3x3(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    augmented = [
        [float(value) for value in row] + [float(target)]
        for row, target in zip(matrix, rhs)
    ]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda row: abs(augmented[row][col]))
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        scale = augmented[col][col]
        if abs(scale) < 1e-12:
            raise ValueError("quadratic design matrix is singular")
        for j in range(col, 4):
            augmented[col][j] /= scale
        for row in range(3):
            if row == col:
                continue
            factor = augmented[row][col]
            for j in range(col, 4):
                augmented[row][j] -= factor * augmented[col][j]
    return [augmented[row][3] for row in range(3)]


def fit_quadratic_parent(samples: list[Sample], parent: str) -> tuple[float, float, float, float]:
    """Fit C = beta0 + beta1*X + beta2*X^2 and return BIC."""
    if parent not in {"A", "B"}:
        raise ValueError("parent must be 'A' or 'B'")
    xs = [getattr(sample, parent.lower()) for sample in samples]
    ys = [sample.c for sample in samples]
    design = [[1.0, x, x * x] for x in xs]
    xtx = [
        [sum(row[i] * row[j] for row in design) for j in range(3)]
        for i in range(3)
    ]
    xty = [
        sum(row[i] * y for row, y in zip(design, ys))
        for i in range(3)
    ]
    beta0, beta1, beta2 = _solve_3x3(xtx, xty)
    rss = sum(
        (y - (beta0 + beta1 * x + beta2 * x * x)) ** 2
        for x, y in zip(xs, ys)
    )
    n = len(samples)
    bic = n * __import__("math").log(max(rss, 1e-12) / n) + 4 * __import__("math").log(n)
    return beta0, beta1, beta2, bic


def run_one(seed: int) -> dict[str, float | int | bool]:
    stream = generate_stream(
        seed=seed,
        before_change=500,
        after_change=500,
        noise_std=0.05,
        intervention_probability=0.5,
        b_noise_std=0.0,
        post_change_regime="B_to_C_nonlinear",
    )
    fixed = ParameterOnlyModel(window=100)
    revision = MechanismRevisionModel(window=100)
    fixed_errors: list[float] = []
    revision_errors: list[float] = []

    for index, sample in enumerate(stream):
        if index >= 500:
            fixed_errors.append((fixed.predict(sample) - sample.c_true) ** 2)
            revision_errors.append((revision.predict(sample) - sample.c_true) ** 2)
        fixed.update(sample)
        revision.update(sample)

    quadratic_a = fit_quadratic_parent(revision.history, "A")
    quadratic_b = fit_quadratic_parent(revision.history, "B")
    # A positive A-minus-B BIC difference means the quadratic B model wins.
    quadratic_b_advantage = quadratic_a[3] - quadratic_b[3]
    function_family_rejected = quadratic_b_advantage > 10.0
    causal_assessment = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="unknown",
            candidate_space_exhaustive=True,
            function_space_validated=(False if function_family_rejected else None),
        )
    )
    return {
        "seed": seed,
        "fixed_mse": statistics.mean(fixed_errors),
        "revision_mse": statistics.mean(revision_errors),
        "final_false_A_parent": revision.selected_parent == "A",
        "revision_count": revision.revision_count,
        "quadratic_B_wins": quadratic_b_advantage > 0.0,
        "quadratic_B_advantage": quadratic_b_advantage,
        "causal_status_is_misspecified": causal_assessment.status == "model_misspecified",
    }


if __name__ == "__main__":
    rows = [run_one(seed) for seed in range(30)]
    print("| seeds | fixed linear-B latent MSE | linear revision latent MSE | final false A-parent rate | mean parent switches | quadratic-B reference win rate | mean quadratic BIC advantage |")
    print("|---:|---:|---:|---:|---:|---:|")
    print(
        f"| {len(rows)} | "
        f"{statistics.mean(float(r['fixed_mse']) for r in rows):.4f} | "
        f"{statistics.mean(float(r['revision_mse']) for r in rows):.4f} | "
        f"{sum(bool(r['final_false_A_parent']) for r in rows) / len(rows):.2f} | "
        f"{statistics.mean(int(r['revision_count']) for r in rows):.2f} | "
        f"{sum(bool(r['quadratic_B_wins']) for r in rows) / len(rows):.2f} | "
        f"{statistics.mean(float(r['quadratic_B_advantage']) for r in rows):.2f} | "
        f"{sum(bool(r['causal_status_is_misspecified']) for r in rows) / len(rows):.2f} |"
    )
