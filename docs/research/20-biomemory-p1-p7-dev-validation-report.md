# AWIA-BM P1–P7 development/validation data-quality pilot

Date: 2026-12-17  
Status: **PASS — historical v0.7.0 P1–P7 data generation/task coverage only**

Historical note: superseded by the [P1–P9 v0.3.0 report](21-biomemory-p1-p9-dev-validation-report.md); retained for audit history.  
Workflow: [50002791041](https://github.com/chenlei-gh/AWIA/actions/runs/50002791041)  
Run source commit: `45b8e3dbfd658f056d19271fe275596664d34a4f`

## 1. Frozen generation inputs

| Field | Value |
|---|---|
| Generator version | `0.7.0` |
| Generator + task source SHA-256 | `9c5729e912ac56619a793b87fd652568155d85562e886a4384ea242155b2ec16` |
| Configuration SHA-256 | `fe98edb2316a561095d789786b47e6ca2b603cb552e955e0e495278a00383260` |
| Episodes per world | 200 |
| Total pilot episodes | 3,000 |
| Simulation projection interval | Every 10 episodes |
| Z observed | false |
| Intervention probability | 0.5 |
| Compliance probability | 0.95 |
| Hidden execution-status probability | 0.10 |
| Environment shift fraction | 0.70 |
| Parameter shift factor | 1.5 |
| Structural shift | false |
| Rare noncompliance interval | 37 |
| Outcome delay | 1–4 ticks |
| X measurement noise SD | 0.10 |
| Y measurement noise SD | 0.05 |

The source hash covers the exact source bytes of `biomemory_synthetic.py` and `biomemory_tasks.py`; the configuration hash covers serialized `SyntheticConfig`.

## 2. Seed partition

| Split | Seeds | Worlds | Episodes |
|---|---:|---:|---:|
| Development (`train`) | 12000–12009 | 10 | 2,000 |
| Validation | 112000–112004 | 5 | 1,000 |
| Confirmatory | none generated | 0 | 0 |
| Stress | none generated | 0 | 0 |

Confirmatory and stress splits were deliberately left empty. No confirmatory seed was opened or used.

## 3. Task coverage and integrity

- Every one of the 15 generated worlds produced exactly one task in each of P1–P7.
- P7 replay-selection tasks had 12 candidate episodes and a six-episode budget; the evaluator labels held the eligible executed randomized episodes, target-arm mapping and Gaussian KL information-gain values.
- The P7 task query did not contain the true mechanism label, candidate utility, or evaluator-only target mapping.
- The generator's event and task validators completed successfully.
- The dataset manifest contained SHA-256 entries for all 16 expected JSONL files, including evaluator-only files.
- The workflow did not print or upload evaluator-only contents, hashes, labels, or audit manifest.

## 4. Agent-visible file SHA-256

| File | SHA-256 |
|---|---|
| `agent-visible/train.jsonl` | `6f42b44bebf77a2b1a48ee6d6474526fe7b10ce82029498c3dcd824f2ce8d2a2` |
| `agent-visible/validation.jsonl` | `932a6cabf6615ba44302305a89dbf5e13c71543a6ba8c3e1d39acc18e77b4f23` |
| `agent-visible/tasks/train.jsonl` | `63a5d4f3cb234a860bf42f81071360eee2f9b6b51bf39ce7f222fb003f1ae039` |
| `agent-visible/tasks/validation.jsonl` | `f8f144941ea6dd3e4707e1ddb2b2e0613c49df4e4cf66d2d53d3877dd6340d03` |
| `agent-visible/confirmatory.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/stress.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/tasks/confirmatory.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/tasks/stress.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |

Evaluator-only hashes remain in the trusted ephemeral manifest and are intentionally not copied into this report.

## 5. Interpretation and limits

**What passed:** reproducible v0.7.0 data generation for the declared development/validation cohort; P1–P7 task coverage; P7 hidden-label separation and replay-budget fixture construction; split isolation; generation-time schema checks; and SHA-256 creation.

**What did not run:** agent responses, replay-policy comparisons, scorer calibration study, difficulty/variance analysis across memory systems, Hindsight live retain/recall/document round-trip, P8 downstream revalidation, P9 dual-timescale consolidation, or any architecture comparison.

Therefore this report is not evidence that P7 replay improves memory, that the scorer is reliable, that Hindsight is behaviorally reproduced, or that AWIA-BM outperforms existing systems. It is a successful P1–P7 data-quality pilot only. Confirmatory seeds remain sealed and no performance claim is authorized.
