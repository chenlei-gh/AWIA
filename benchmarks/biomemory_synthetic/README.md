# AWIA-BM Synthetic generator prototype

This folder documents the BM0 synthetic data generator. It creates benchmark
fixtures only; it does not implement a memory engine, retrieval system, or
mechanism-learning runtime.

## Generate the pilot fixture

From the repository root:

```bash
python -m pip install -e ".[dev]"
python examples/generate_biomemory_synthetic.py \
  --output-dir artifacts/biomemory-synthetic-pilot
```

Defaults produce 30 independent worlds: 10 train, 5 validation, 10
confirmatory, and 5 stress worlds; each world has 200 episodes. The generator
uses a deterministic balanced M1/M2 assignment across the requested world
seeds. M1/M2 labels are stored only in evaluator records and the audit
manifest.

Output layout:

- `agent-visible/<split>.jsonl`: event stream available to a memory system.
- `evaluator-only/<split>.jsonl`: per-episode mechanism, latent variables,
  intervention truth, and other scoring truth.
- `evaluator-only/audit-manifest.json`: seeds, split membership, configuration,
  mechanism assignment, source/configuration hashes, counts, and leakage policy.

**Never mount `evaluator-only/` into the agent's runtime or retrieval index.**
Mount only `agent-visible/`. The generator refuses to write into a non-empty
output directory so stale artifacts cannot silently mix with a new run.

## Mechanism construction

Both candidate worlds use \(X=0.8Z+0.6U_X\). Under M1,
\(Y=\beta X+\epsilon_Y\). Under M2, \(Y=(\beta/0.8)Z+\epsilon'_Y\), where
\(\epsilon'_Y\) is chosen so the observational Gaussian covariance of
\((X,Y)\) matches M1. With Z hidden and no randomized intervention, the
observational distributions are therefore designed to be indistinguishable.
Under a compliant randomized \(do(X)\), the direct effect is \(\beta\) in M1
and zero in M2.

The generator separately records assignment, actual execution, and observed
execution status. Rare non-compliance cases are scheduled only after a randomized assignment;
assignment itself remains randomized. Independent X/Y measurement noise means
an agent cannot infer hidden execution status by exact target-value matching. Some execution statuses are withheld from the
agent and remain available only to the evaluator.

Environment B begins at the configured change point. By default it applies a
parameter shift; `--structural-shift` switches M1/M2 structure instead.
Counterfactual projections are generated from a fixed unverified planner
proposal, are tagged `source_type=simulation`, and explicitly carry
`evidence_eligible=false`. They are not generated from the hidden true
mechanism.

## Current limitations

- The current version generates event data, not task prompts or evaluator
  scores for P1–P6.
- It has not yet been used in a pilot and establishes no performance result.
- The world is deliberately low-dimensional and linear-Gaussian; non-Gaussian
  noise and more complex temporal dynamics remain future stress extensions.
- Agent-visible X/Y values include independent measurement noise, so hiding an
  execution-status field does not still reveal treatment receipt by exact-value
  matching.
- The M1/M2 observational equivalence guarantee applies to the specified
  unshifted Gaussian model with Z hidden and no intervention. It is not a
  general theorem for arbitrary mechanisms or finite samples.
- External baselines (especially Hindsight) have not yet been installed and
  behaviorally reproduced against this fixture.

Before using any generated data in a formal comparison, run the leakage tests,
freeze the generator SHA/configuration, and verify that no evaluator artifacts
are visible to the agent process.
