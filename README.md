# AWIA — Autonomous World Intelligence Architecture

> Research workspace for investigating learning systems that can discover, test, revise, and reuse models of changing worlds.

**Status: exploratory research. No claim of a validated architecture or superiority over Transformers, JEPA, or existing world models is made.**

本仓库用于系统研究一种可能的新型智能计算架构：让系统不仅更新模型参数，还能够发现表示不足、提出新的状态变量与机制表达、设计区分性实验、修订因果机制，并维护由这些机制支持的预测与决策的有效性。

## Research principles

1. **Evidence before novelty claims.** Separate established results, prior art, hypotheses, and experimental findings.
2. **Causal claims require identification conditions.** Prediction, correlation, intervention, and causal identification are not interchangeable.
3. **No architecture-by-accumulation.** A collection of modules is not a new computational principle.
4. **Falsifiable milestones.** Each proposed capability must have baselines, metrics, ablations, and failure criteria.
5. **Reproducibility.** Record datasets, seeds, environments, configurations, code versions, and negative results.
6. **Arithmetic Tensor Geometry (ATG) is a mathematical tool to investigate, not an AI architecture.** Its theorems must be translated carefully; no direct implication for causal learning or neural architecture is assumed.

## Working research hypotheses

- **Mechanism revision:** distinguish parameter drift, structural change, observation corruption, and unresolved ambiguity.
- **Mechanism-language evolution (EML):** allow the system to propose new variables, operators, and reusable mechanism programs, subject to independent and intervention-based validation.
- **Geometric Mechanism Computation (GMC):** investigate whether tensor-network representations and arithmetic/geometric complexity bounds can characterize costs of multi-variable mechanism composition and sharing.
- **Knowledge validity:** track which predictions, plans, and derived claims depend on a mechanism and invalidate/revalidate them when the mechanism changes. This is related to, not a replacement for, Truth Maintenance Systems.

These are working hypotheses and labels, not established contributions.

## Repository map

- [Research program and scope](docs/research/00-research-program.md)
- [Complete research problem register](docs/research/10-problem-register.md)
- [Gated research roadmap](docs/research/11-roadmap.md)
- [BioMemory research roadmap](docs/research/13-biological-memory-roadmap.md)
- [Autonomous capability formation and AGI research gates](docs/research/22-autonomous-capability-formation.md)
- [Unified cognitive architecture and attention-control framework](docs/research/23-unified-cognitive-architecture.md)
- [Minimal-intelligence project reset: route A](docs/research/24-minimal-intelligence-project-reset.md)
- [Minimal-intelligence roadmap V2](docs/research/25-minimal-intelligence-roadmap-v2.md)
- [BioMemory BM0 research design](docs/research/13-biological-memory-bm0-design.md)
- [BioMemory synthetic benchmark specification](docs/research/14-biological-memory-benchmark-spec.md)
- [BioMemory external systems audit](docs/research/15-biomemory-external-system-audit.md)
- [BioMemory pilot plan](docs/research/16-biomemory-pilot-plan.md)
- [BioMemory baseline reproducibility preflight](docs/research/17-biomemory-baseline-reproducibility.md)
- [Hindsight v1.3.2 adapter design](docs/research/18-hindsight-p132-adapter-design.md)
- [BioMemory synthetic generator and data-isolation guide](benchmarks/biomemory_synthetic/README.md)
- [Final deliverables and acceptance criteria](docs/research/12-final-deliverables.md)
- [Prior-art and literature map](docs/research/01-prior-art.md)
- [Mathematical formulation](docs/theory/02-mathematical-formulation.md)
- [ATG assessment and bridge questions](docs/theory/03-arithmetic-tensor-geometry.md)
- [Prototype design and usage](docs/experiments/PROTOTYPE.md)
- [Benchmark plan](docs/experiments/04-experiment-plan.md)
- [Initial validation record](docs/experiments/05-initial-validation.md)
- [Intervention identifiability sweep](docs/experiments/06-identifiability-sweep.md)
- [Identifiability sweep results](docs/experiments/07-identifiability-sweep-results.md)
- [Parameter-drift negative control](docs/experiments/08-parameter-drift-control.md)
- [Parameter-drift results](docs/experiments/09-parameter-drift-results.md)
- [Measurement-noise negative control](docs/experiments/10-measurement-noise-control.md)
- [Measurement-noise control results](docs/experiments/11-measurement-noise-results.md)
- [Hidden-confounding negative control](docs/experiments/12-hidden-confounding-control.md)
- [Hidden-confounding results](docs/experiments/13-hidden-confounding-results.md)
- [Nonlinear mechanism misspecification control](docs/experiments/14-nonlinear-misspecification-control.md)
- [Nonlinear mechanism misspecification results](docs/experiments/15-nonlinear-misspecification-results.md)
- [Environment shift and intervention noncompliance](docs/experiments/16-environment-compliance-control.md)
- [Environment and noncompliance results](docs/experiments/17-environment-compliance-results.md)
- [FCI/PAG latent-confounding baseline](docs/experiments/19-fci-pag-baseline.md)
- [R1-F PAG and causal-status results](docs/experiments/20-r1f-pag-status-results.md)
- [R2-A mechanism-cell data model](docs/experiments/21-r2a-mechanism-cell-data-model.md)
- [R2-B parent/function-family revision](docs/experiments/22-r2b-mechanism-family-revision.md)
- [R2-B initial results](docs/experiments/23-r2b-results.md)
- [R2-B1 threshold sensitivity](docs/experiments/24-r2b-threshold-sensitivity.md)
- [R2-B2 consensus persistence](docs/experiments/25-r2b2-consensus-persistence.md)
- [R2-B2 persistence results](docs/experiments/26-r2b2-persistence-results.md)
- [R2-C candidate-family coverage audit](docs/experiments/27-r2c-candidate-coverage-audit.md)
- [R2-C coverage audit results](docs/experiments/28-r2c-coverage-results.md)
- [R2-C1 multi-probe adequacy audit](docs/experiments/29-r2c1-multi-probe-audit.md)
- [R2-C1 multi-probe results](docs/experiments/30-r2c1-multi-probe-results.md)
- [R2-C2 omitted-parent probe](docs/experiments/31-r2c2-omitted-parent-probe.md)
- [R2-C2 omitted-parent results](docs/experiments/32-r2c2-results.md)
- [R2-C2 noise distribution robustness](docs/experiments/33-r2c2-noise-robustness.md)
- [R2-C2 Gaussian vs robust noise estimator](docs/experiments/34-r2c2-robust-scale-comparison.md)
- [R2-C2 robust estimator independent replication](docs/experiments/35-r2c2-robust-scale-replication.md)
- [R2-C2 AR(1) temporal-noise audit](docs/experiments/37-r2c2-temporal-noise-audit.md)
- [R2-C2 skewed/contaminated noise validation](docs/experiments/36-r2c2-skewed-contaminated-noise.md)
- [Unified R1 attribution matrix and gate review](docs/experiments/18-r1-attribution-matrix.md)
- [Research decision log](docs/DECISIONS.md)
- [Bibliography](references/REFERENCES.bib)

## Run the first prototype

```bash
python -m pip install -e ".[dev,causal]"
python -m pytest -q
python examples/run_first_benchmark.py
python examples/run_identifiability_sweep.py
python examples/run_parameter_drift_control.py
python examples/run_measurement_noise_control.py
python examples/run_hidden_confounding_control.py
python examples/run_nonlinear_misspecification_control.py
python examples/run_environment_compliance_control.py
python examples/run_fci_latent_confounding_baseline.py
python examples/run_mechanism_family_revision.py
python examples/run_candidate_coverage_audit.py
python examples/run_multi_diagnostic_audit.py
python examples/run_noise_estimator_comparison.py
python examples/run_temporal_noise_audit.py
```

The current prototype is deliberately small: it compares a parameter-only model restricted to the original parent B with a model that selects between two known candidate parents A and B using a rolling-window BIC score. The synthetic environment provides randomized interventions on B so the changed mechanism can be distinguished. It does **not** discover arbitrary causal graphs, latent variables, or new mechanism languages.

## Current milestone

AWIA has two parallel research tracks with independent stage gates:

- **W — world-mechanism learning:** R2-C2 has completed the current AR(1) temporal-noise audit, but reliable time-dependent noise diagnosis is **not established**. The next W task is residual-autocorrelation diagnosis, explicit AR(1) error modeling / prewhitening, and dynamic conditional-variance probes with coverage calibration before deciding whether to enter R2-D strong-baseline comparison.
- **BM — bio-inspired memory:** P1–P9 task/scorer specifications and development/validation data-quality pilots are complete. This does **not** establish agent memory performance. Hindsight v1.3.2 adapter/staging and live-smoke code exist, but service installation, live retain/recall/document round-trip, agent-level P1–P9 pilot, scorer calibration, and independent G-BM0 review remain outstanding. BM1 implementation remains gated on G-BM0 and separate authorization.

AWIA 的总体框架现明确区分基础神经网络注意力与认知注意力/执行控制：底层优先复用成熟开源算子，标准 Attention/SDPA 为兼容基线；DeepSeek MLA/DSA 是待适配候选，FlashMLA 受模型、硬件和版本约束。AWIA 自主研究目标驱动选择、内部记忆路由、信息分配和计算预算控制。该方向当前处于架构规格阶段，尚无认知控制能力验证。

The new **Autonomous Capability Formation (ACF)** research objective is cross-cutting, not a third independent module track. Its CF0–CF5 specification defines how to test whether a system can form a reusable method from limited experience, transfer it to hidden tasks, recognize applicability boundaries, retain and revise it, and compose capabilities. It does not claim AGI or a validated capability.

This update changes research documentation only; it does not claim that new attention-control code, DeepSeek backend integration, Hindsight live integration, or agent-level memory performance has been implemented or validated. Check the repository's current Actions runs for the latest code-validation status.

Before building a large model, continue with the roadmap's small, falsifiable experiments and strong baselines. The prototype remains a research platform, not evidence of general intelligence.

## Language

Research documents are primarily in Chinese. Mathematical notation and code identifiers use English conventions.
