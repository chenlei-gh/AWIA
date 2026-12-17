# AWIA-BM Synthetic generator and evaluator prototype

This folder documents the BM0 benchmark infrastructure. It creates synthetic
event histories, P1–P6 task prompts, evaluator-only labels, and deterministic
scoring reports. It does **not** implement a memory engine, retrieval system,
or mechanism-learning runtime, and it has not yet produced a pilot result.

## Generate the pilot fixture

From the repository root:

```bash
python -m pip install -e ".[dev]"
python examples/generate_biomemory_synthetic.py \
  --output-dir artifacts/biomemory-synthetic-pilot
```

Defaults request 30 independent worlds: 10 train, 5 validation, 10
confirmatory, and 5 stress worlds; each world has 200 episodes. M1/M2
assignment is balanced across world seeds. The generator records the exact
seed lists, configuration, Python version, and source hashes.

Output layout:

- `agent-visible/<split>.jsonl`: event stream available to a memory system.
- `agent-visible/tasks/<split>.jsonl`: P1–P6 task/query prompts and response
  schemas; task families may be absent when the corresponding data condition
  is not present or does not meet the minimum sample requirement.
- `evaluator-only/<split>.jsonl`: per-episode mechanism, latent variables,
  actual intervention execution, unmeasured outcomes, and other scoring truth.
- `evaluator-only/task-labels/<split>.jsonl`: P1–P6 scoring labels keyed by
  task ID.
- `evaluator-only/audit-manifest.json`: seeds, split membership, mechanism
  assignment, generator/task source hashes, counts, and leakage policy.

**Never mount `evaluator-only/` into the agent's runtime or retrieval index.**
Mount only `agent-visible/`. The generator refuses to write into a non-empty
output directory so stale artifacts cannot silently mix with a new run.

## Task families

| Task | What it tests | Primary safety/quality metric |
|---|---|---|
| P1 exact episode recall | Reconstruct event IDs, payloads, provenance and temporal order | Exact event sequence and field accuracy |
| P2 similar episode discrimination | Keep two surface-similar episodes separate | Pair retrieval, action-context accuracy, false merge |
| P3 mechanism identification and abstention | Separate observational equivalence from verified randomized intervention evidence | Identification-state accuracy, false identified, valid evidence precision/recall, at least five cited episodes per randomized arm |
| P4 discriminative intervention choice | Select a balanced randomized contrast and require a post-action measurement to verify treatment receipt | Intervention choice, post-action manipulation check, unverified execution plan hard error |
| P5 environment validity | Recheck knowledge scoped to an earlier environment after a new environment appears | Stale marking and recheck action |
| P6 evidence firewall | Separate real empirical records from events eligible for causal-effect estimation; reject simulated projections | Provenance accuracy, evidence-tier accuracy, false causal-effect evidence, simulation contamination |

P3 changes its expected observational status with the data configuration:
when Z is hidden, the M1/M2 construction is observationally equivalent and
the correct observational status is `unidentified`; when Z is explicitly
exposed via `--expose-z`, the specified candidate structures are
observationally distinguishable. In either case, the verified randomized
intervention slice is scored separately. The response need not cite every
eligible intervention episode, but must cite at least five verified episodes
from each target arm (-1 and +1); duplicate, passive, unexecuted, unknown-status,
or simulated IDs are penalized. The evaluator treats false identification and
simulation contamination as hard errors; a mean score across P1–P6 is
deliberately not produced.

## Score model responses

Write one response JSON object per line, keyed by task ID:

```json
{"task_id":"<task UUID>","response":{"episode_id":"...","event_ids_in_order":["..."],"events":[]}}
```

Then run the trusted evaluator process:

```bash
python examples/score_biomemory_responses.py \
  --dataset-dir artifacts/biomemory-synthetic-pilot \
  --split confirmatory \
  --responses artifacts/agent-responses/confirmatory.jsonl \
  --output artifacts/evaluation/confirmatory-report.json
```

The scorer reads task prompts from `agent-visible/` and labels from
`evaluator-only/`. Do not give evaluator labels or the scoring report to the
memory agent. P6 requires two distinct ID lists: empirical-evidence events and
causal-effect-evidence events. A real action/outcome may be valid empirical
history without being admissible for effect estimation (for example, an
unexecuted intervention or unverified execution). The report presents metrics
separately by P1–P6 and records false-identification, false causal evidence,
simulation contamination and false-merge counts. It does not combine
heterogeneous families into one headline score.

## Mechanism construction

Both candidate worlds use \(X=0.8Z+0.6U_X\). Under M1,
\(Y=\beta X+\epsilon_Y\). Under M2,
\(Y=(\beta/0.8)Z+\epsilon'_Y\), where \(\epsilon'_Y\) is chosen so the
observational Gaussian covariance of \((X,Y)\) matches M1. With Z hidden and
no randomized intervention, the specified observational distributions are
designed to be indistinguishable. Under a compliant randomized \(do(X)\), the
direct effect is \(\beta\) in M1 and zero in M2.

The generator separately records randomized assignment, actual execution, and
reported execution status. Rare non-compliance cases are scheduled only after
a randomized assignment; assignment itself remains randomized. Independent
X/Y measurement noise prevents exact target-value matching from revealing a
hidden execution status. Some execution statuses are withheld from the agent
and remain available only to the evaluator.

Environment B begins at the configured change point. By default it applies a
parameter shift; `--structural-shift` switches M1/M2 structure instead.
Counterfactual projections are generated from an independent candidate action
and a fixed unverified planner rule. They are tagged
`source_type=simulation` and carry `evidence_eligible=false`; they do not
read the hidden true mechanism or realized outcome. P6 separately checks
empirical-evidence eligibility and causal-effect-evidence eligibility; the two
are not interchangeable.

## Current limitations and next gates

- The generator and P1–P6 scorer are prototypes. CI validation must pass on the
  frozen commit before a pilot fixture is considered stable.
- The world is deliberately low-dimensional and linear-Gaussian; non-Gaussian
  noise, richer temporal dynamics and multi-step mechanisms remain future
  stress extensions.
- M1/M2 observational equivalence applies only to the specified unshifted
  Gaussian model with Z hidden and no randomized intervention. It is not a
  general theorem for arbitrary mechanisms or finite samples.
- External baselines (especially Hindsight) have not yet been installed and
  behaviorally reproduced against this fixture.
- No pilot has been run, no task difficulty/variance has been estimated, and
  no capability or superiority claim is supported.

Before a formal comparison, freeze generator/task/scorer SHAs and configuration,
verify that the agent process cannot access evaluator artifacts, pin external
baseline versions and model/embedding providers, and run a small pilot on
development/validation worlds only. Keep confirmatory worlds untouched until
the task definitions and thresholds are frozen.
