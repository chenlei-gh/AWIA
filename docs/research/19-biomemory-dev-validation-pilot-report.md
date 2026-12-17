# AWIA-BM development/validation data-quality pilot report

Date: 2026-12-17  
Status: **PASS — data generation and partition checks only**

Historical note: this is the v0.6.0 P1–P6 pilot report. It is superseded by the [v0.7.0 P1–P7 pilot report](20-biomemory-p1-p7-dev-validation-report.md); retained for audit history.  
Workflow: [49999984566](https://github.com/chenlei-gh/AWIA/actions/runs/49999984566)  
Run source commit: `affc22da41632af012ae976db1cb10d1e6bf1755`

## 1. Frozen generation inputs

| Field | Value |
|---|---|
| Generator version | `0.6.0` |
| Generator + task source SHA-256 | `01abc8704ca3204e66e3dc1f0079f27cbc50dfc5ed2ddb725acfc2b4c5ab305f` |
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

The generator and task source hash is calculated by the generator from the exact source bytes of `biomemory_synthetic.py` and `biomemory_tasks.py`. The configuration hash covers the serialized `SyntheticConfig`.

## 2. Seed partition

| Split | Seeds | Worlds | Episodes |
|---|---:|---:|---:|
| Development (`train`) | 12000–12009 | 10 | 2,000 |
| Validation | 112000–112004 | 5 | 1,000 |
| Confirmatory | none generated | 0 | 0 |
| Stress | none generated | 0 | 0 |

Confirmatory and stress splits were deliberately left empty. No confirmatory seed was opened or used.

## 3. Task coverage and integrity

- Every one of the 15 generated worlds produced exactly one task in each of P1–P6.
- The generator's event and task validators completed successfully.
- The dataset manifest contained SHA-256 entries for all 16 expected JSONL files, including evaluator-only files.
- The CI job did not print, upload, or publish evaluator-only contents, hashes, labels, or audit manifest.
- The development/validation pilot workflow did not upload any dataset artifact.

## 4. Agent-visible file SHA-256

| File | SHA-256 |
|---|---|
| `agent-visible/train.jsonl` | `6f42b44bebf77a2b1a48ee6d6474526fe7b10ce82029498c3dcd824f2ce8d2a2` |
| `agent-visible/validation.jsonl` | `932a6cabf6615ba44302305a89dbf5e13c71543a6ba8c3e1d39acc18e77b4f23` |
| `agent-visible/tasks/train.jsonl` | `7f7b58386caa28636dd67dc5383fa43fa98390892c20cb9913ddc4358cbfb507` |
| `agent-visible/tasks/validation.jsonl` | `f3bfe8f030813c12efee89d2108af7c218b3bb4e7ee2127b91385d58491c6f42` |
| `agent-visible/confirmatory.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/stress.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/tasks/confirmatory.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |
| `agent-visible/tasks/stress.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` (empty) |

Evaluator-only hashes remain in the trusted ephemeral manifest and are intentionally not copied into this public-facing report.

## 5. Interpretation and limits

**What passed:** reproducible data generation for the declared development/validation seed cohort; P1–P6 task coverage; split separation; generation-time schema checks; and SHA-256 creation.

**What did not run:** agent responses, scoring agreement study, difficulty/variance analysis across competing memory systems, Hindsight installation, Hindsight retain/recall/document round-trip, and any architecture comparison.

Therefore this report is not evidence that the scorer is reliable, that Hindsight is reproduced, or that AWIA-BM improves memory or causal reasoning. It is a successful data-quality pilot only. The confirmatory set remains sealed and no confirmatory performance claim is authorized.
