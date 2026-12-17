# AWIA-BM P1–P9 development/validation data-quality pilot

Date: 2026-12-17  
Status: **PASS — data generation and task coverage only**  
Workflow: [50004373033](https://github.com/chenlei-gh/AWIA/actions/runs/50004373033)  
Run source commit: `ff7a092de13232abb9034f2bdd2fe8164751351c`

## 1. Frozen generation inputs

| Field | Value |
|---|---|
| Event generator version | `0.7.0` |
| Task/scorer version | `0.3.0` |
| Generator + task source SHA-256 | `c0b538e9c985e8c6af2568fc4a64bd090d370a0da5bd13280d7c4b838f9ca691` |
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

- Every one of the 15 generated worlds produced exactly one task in each of P1–P9.
- P7 generated 12 candidate episodes with a six-episode replay budget. Its evaluator-only labels contain verified candidate/arm mappings and Gaussian KL expected-information values; these values were not exposed to the agent task.
- P8 generated a versioned mechanism reference, a partially identified new version, downstream prediction/plan/skill dependencies, and independent evidence IDs for revalidation. Evaluator labels contain the expected artifact statuses and exact revalidation evidence.
- P9 generated historical environment-A, early/late environment-B, and assigned-but-visibly-not-executed exception sets. Its task is a long-stream retention/adaptation proxy, not proof of a dual-timescale memory implementation.
- The task generator reported version `0.3.0`; the event generator reported version `0.7.0`.
- The generator's event and task validators completed successfully.
- The dataset manifest contained SHA-256 entries for all 16 expected JSONL files, including evaluator-only files.
- The workflow did not print or upload evaluator-only contents, hashes, labels, or audit manifest.

## 4. Agent-visible file SHA-256

| File | SHA-256 |
|---|---|
| `agent-visible/train.jsonl` | `6f42b44bebf77a2b1a48ee6d6474526fe7b10ce82029498c3dcd824f2ce8d2a2` |
| `agent-visible/validation.jsonl` | `932a6cabf6615ba44302305a89dbf5e13c71543a6ba8c3e1d39acc18e77b4f23` |
| `agent-visible/tasks/train.jsonl` | `1c94b9674a111bdefc5709f3ad4e11c73db50773da503892129dd6fa2aad3b7d` |
| `agent-visible/tasks/validation.jsonl` | `bf8b225554844bebaffe465154e5d8d54e826c9ab6e431d92fc8df51fed00e23` |
| `agent-visible/confirmatory.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/stress.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/tasks/confirmatory.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/tasks/stress.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |

Evaluator-only hashes remain in the trusted ephemeral manifest and are intentionally not copied into this report.

## 5. Interpretation and limits

**What passed:** reproducible v0.7.0 event generation and v0.3.0 P1–P9 task/label generation for the declared development/validation cohort; exactly-once task-family coverage per world; P7 hidden-label separation and budget fixture construction; P8 version/dependency fixture construction; P9 historical/early/late/exception fixture construction; split isolation; generation-time schema checks; and SHA-256 creation.

**What did not run:** agent responses, replay-policy comparisons, P8/P9 scorer calibration, difficulty/variance analysis across memory systems, Hindsight live retain/recall/document round-trip, P1–P9 memory-system pilot, or any architecture comparison.

Therefore this report is not evidence that discriminative replay improves memory, that downstream revalidation is accurate in a live system, that dual-timescale consolidation works, that Hindsight is behaviorally reproduced, or that AWIA-BM outperforms existing systems. It is a successful P1–P9 data-quality pilot only. Confirmatory seeds remain sealed and no performance claim is authorized.
