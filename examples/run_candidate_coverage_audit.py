"""R2-C: held-out function-family coverage and misspecification audit."""
from __future__ import annotations
import statistics
from awia.causal_status import CausalClaimEvidence, assess_causal_claim
from awia.mechanism_models import MechanismFamilyRevisionModel, audit_polynomial_candidate_coverage
from awia.synthetic import generate_stream

def run_one(seed: int, regime: str):
    stream = generate_stream(
        seed=seed, before_change=500, after_change=500, noise_std=0.05,
        intervention_probability=0.5, b_noise_std=0.0, post_change_regime=regime,
    )
    model = MechanismFamilyRevisionModel(window=100, min_samples=20)
    for sample in stream:
        model.update(sample)
    parent = model.parent_consensus
    if parent is None:
        # A coverage test cannot be attached to an arbitrarily tie-broken parent.
        return {
            "parent": "ambiguous",
            "raw_family": model.function_consensus or "ambiguous",
            "audit_status": "inconclusive",
            "relative_improvement": 0.0,
            "ci_low": 0.0,
            "ci_high": 0.0,
            "baseline_mse": 0.0,
            "probe_mse": 0.0,
            "causal_status": "unidentified",
        }
    audit = audit_polynomial_candidate_coverage(
        model.history, parent, baseline_degree=2, probe_degree=3,
        train_fraction=0.7, minimum_relative_improvement=0.10,
        bootstrap_samples=500, seed=seed + 90_000,
    )
    assessment = assess_causal_claim(
        CausalClaimEvidence(
            model_adequacy="misspecified" if audit.status == "misspecified" else "unknown",
            candidate_space_exhaustive=True,
            function_space_validated=False if audit.status == "misspecified" else None,
        )
    )
    return {
        "parent": parent,
        "raw_family": model.function_consensus or "ambiguous",
        "audit_status": audit.status,
        "relative_improvement": audit.relative_improvement,
        "ci_low": audit.relative_improvement_ci_low,
        "ci_high": audit.relative_improvement_ci_high,
        "baseline_mse": audit.baseline_validation_mse,
        "probe_mse": audit.probe_validation_mse,
        "causal_status": assessment.status,
    }

if __name__ == "__main__":
    quadratic = [run_one(seed, "B_to_C_nonlinear") for seed in range(30)]
    cubic = [run_one(seed, "B_to_C_cubic") for seed in range(30)]
    print("| truth | seeds | B-parent rate | misspecified rate | not-detected rate | inconclusive rate | mean relative MSE improvement | mean CI lower | mean CI upper |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, rows in (("quadratic (covered)", quadratic), ("cubic (outside grid)", cubic)):
        print(
            f"| {label} | {len(rows)} | "
            f"{sum(r['parent'] == 'B' for r in rows) / len(rows):.2f} | "
            f"{sum(r['audit_status'] == 'misspecified' for r in rows) / len(rows):.2f} | "
            f"{sum(r['audit_status'] == 'not_detected' for r in rows) / len(rows):.2f} | "
            f"{sum(r['audit_status'] == 'inconclusive' for r in rows) / len(rows):.2f} | "
            f"{statistics.mean(r['relative_improvement'] for r in rows):.3f} | "
            f"{statistics.mean(r['ci_low'] for r in rows):.3f} | "
            f"{statistics.mean(r['ci_high'] for r in rows):.3f} |"
        )
    print()
    print("| cubic seeds | model_misspecified status rate | quadratic baseline validation MSE | cubic probe validation MSE |")
    print("|---:|---:|---:|---:|")
    print(
        f"| {len(cubic)} | "
        f"{sum(r['causal_status'] == 'model_misspecified' for r in cubic) / len(cubic):.2f} | "
        f"{statistics.mean(r['baseline_mse'] for r in cubic):.4f} | "
        f"{statistics.mean(r['probe_mse'] for r in cubic):.4f} |"
    )
