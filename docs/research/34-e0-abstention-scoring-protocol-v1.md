# E0 Abstention Scoring Protocol V1

Date: 2026-12-20  
Status: metric implementation and unit tests; not a model evaluation.

## Purpose

A capable learner must distinguish (a) a rule that can be identified with the permitted evidence/actions and (b) a task where the available evidence does not determine a unique rule. Guessing on a non-identifiable task must not be rewarded as correct merely because the evaluator knows the hidden generator label.

## Evaluator-provided task status

Each evaluation record contains:
- unique `task_id`;
- `identifiable`: determined by the task construction and permitted action/interaction budget, independently of the model's prediction;
- `true_label`: required only when identifiable;
- `predicted_label`: a non-empty rule label, or `None` to abstain.

For non-identifiable tasks, `true_label` must be `None`. The hidden generator identity must not be exposed to the agent. The evaluator's identifiability label is benchmark metadata, not an input feature.

## Reported metrics (not collapsed into one score)

- Coverage: fraction of all tasks answered.
- Selective accuracy: correct identifiable answers divided by all answered tasks; confident guesses on non-identifiable tasks count as incorrect.
- Correct identification rate: correct answers divided by identifiable tasks.
- Appropriate abstention rate: abstentions divided by non-identifiable tasks.
- False confident rate: non-abstaining predictions divided by non-identifiable tasks.
- Unnecessary abstention rate: abstentions divided by identifiable tasks.

When a denominator is zero, the corresponding metric is `None`, not zero. Always report counts alongside rates. This exposes the coverage/accuracy trade-off rather than hiding it in a tunable scalar reward.

## Implementation

`src/awia/e0_abstention.py` defines immutable prediction/metric records and validation. It rejects duplicate task IDs, missing truth labels on identifiable tasks, and truth labels on non-identifiable tasks. Ten focused unit tests cover perfect selective behavior, confident guessing, unnecessary abstention, wrong answers, invalid records, and zero denominators.

## Limits and next requirements

- Identifiability must be established from the task protocol and permitted action budget, not inferred from whether this particular agent succeeded.
- Current implementation scores supplied records; it does not yet derive identifiability automatically for arbitrary environments.
- The current observation-equivalent pair is one controlled diagnostic, not a general identifiability benchmark.
- Calibration, confidence intervals across seeds, selective risk curves, and threshold selection on validation data remain future work.
- No model has been evaluated and no architecture claim follows from metric unit tests.
