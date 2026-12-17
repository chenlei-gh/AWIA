"""Hidden-confounding challenge: observational association is not a direct cause."""

from __future__ import annotations

import statistics

from awia.models import MechanismRevisionModel, fit_single_parent
from awia.synthetic import generate_hidden_confounding_records


def run_one(seed: int) -> dict[str, float | int | bool]:
    observational = generate_hidden_confounding_records(
        seed=seed,
        num_samples=1000,
        intervene_a=False,
        u_to_a=1.0,
        u_to_c=2.0,
        a_noise_std=0.25,
        c_noise_std=0.05,
    )
    randomized_a = generate_hidden_confounding_records(
        seed=seed + 10_000,
        num_samples=1000,
        intervene_a=True,
        u_to_a=1.0,
        u_to_c=2.0,
        a_noise_std=0.25,
        c_noise_std=0.05,
    )

    # Only observed A/B/C values enter the model. U and c_true stay in the
    # evaluation records and are never passed to update() or predict().
    model = MechanismRevisionModel(window=200)
    for record in observational:
        model.update(record.observation)

    obs_fit_a = fit_single_parent(
        [record.observation for record in observational], "A"
    )
    obs_fit_b = fit_single_parent(
        [record.observation for record in observational], "B"
    )
    do_a_fit_a = fit_single_parent(
        [record.observation for record in randomized_a], "A"
    )

    model_transfer_sq = [
        (model.predict(record.observation) - record.c_true) ** 2
        for record in randomized_a
    ]
    mean_prediction = statistics.mean(
        record.observation.c for record in observational
    )
    mean_baseline_sq = [
        (mean_prediction - record.c_true) ** 2 for record in randomized_a
    ]

    return {
        "seed": seed,
        "selected_A": model.selected_parent == "A",
        "observational_A_slope": obs_fit_a.slope,
        "observational_B_slope": obs_fit_b.slope,
        "do_A_slope": do_a_fit_a.slope,
        "observational_bic_gap": abs(obs_fit_a.bic - obs_fit_b.bic),
        "selected_model_do_A_latent_mse": statistics.mean(model_transfer_sq),
        "mean_baseline_do_A_latent_mse": statistics.mean(mean_baseline_sq),
    }


if __name__ == "__main__":
    rows = [run_one(seed) for seed in range(30)]
    print("| seeds | false A-parent selection rate | mean observational A slope | mean do(A) A slope | mean BIC gap | transferred A-model latent MSE | do(A) mean-baseline latent MSE |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    print(
        f"| {len(rows)} | "
        f"{sum(bool(r['selected_A']) for r in rows) / len(rows):.2f} | "
        f"{statistics.mean(float(r['observational_A_slope']) for r in rows):.4f} | "
        f"{statistics.mean(float(r['do_A_slope']) for r in rows):.4f} | "
        f"{statistics.mean(float(r['observational_bic_gap']) for r in rows):.2f} | "
        f"{statistics.mean(float(r['selected_model_do_A_latent_mse']) for r in rows):.4f} | "
        f"{statistics.mean(float(r['mean_baseline_do_A_latent_mse']) for r in rows):.4f} |"
    )
