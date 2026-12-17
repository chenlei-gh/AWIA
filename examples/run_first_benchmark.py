"""Run the first controlled structural-change comparison.

Usage:
    python examples/run_first_benchmark.py
"""

from __future__ import annotations

from awia.models import MechanismRevisionModel, ParameterOnlyModel, mean_squared_error
from awia.synthetic import generate_stream


def run(seed: int = 7, before: int = 500, after: int = 500) -> dict[str, float | int | str]:
    stream = generate_stream(
        seed=seed,
        before_change=before,
        after_change=after,
        noise_std=0.05,
        intervention_probability=0.5,
    )
    parameter_only = ParameterOnlyModel(window=100)
    revision = MechanismRevisionModel(window=100)

    parameter_errors: list[float] = []
    revision_errors: list[float] = []

    for index, sample in enumerate(stream):
        # Evaluate prequentially: predict first, then reveal the sample.
        if index >= before:
            parameter_errors.append((parameter_only.predict(sample) - sample.c) ** 2)
            revision_errors.append((revision.predict(sample) - sample.c) ** 2)
        parameter_only.update(sample)
        revision.update(sample)

    return {
        "seed": seed,
        "change_index": before,
        "post_change_samples": after,
        "parameter_only_mse": mean_squared_error(
            parameter_errors, [0.0] * len(parameter_errors)
        ) if False else sum(parameter_errors) / len(parameter_errors),
        "mechanism_revision_mse": sum(revision_errors) / len(revision_errors),
        "selected_parent_at_end": revision.selected_parent or "not_selected",
        "mechanism_revision_count": revision.revision_count,
    }


if __name__ == "__main__":
    result = run()
    for key, value in result.items():
        print(f"{key}: {value}")
