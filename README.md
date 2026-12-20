# AWIA — Autonomous World Intelligence Architecture

> 从零研究尽可能小、资源效率尽可能高的计算系统，探索其实现通用智能（AGI）的可行路径。

**Status: exploratory research. No claim of a validated AGI architecture, minimum AGI scale, or demonstrated general intelligence is made.**

AWIA 的长期目标不变，研究路线允许根据证据调整。核心模型必须自行完成被测任务中的状态更新、学习、推理/决策和迁移；外部 LLM/Agent 不得替代核心能力。成熟训练框架、自动微分、数值库和硬件 kernel 可以使用，但须披露并计入资源账本。

## Research principles

1. **Evidence before novelty claims.** 区分既有结果、先前工作、研究假设和实验发现。
2. **Falsifiability before architecture commitment.** 不预设单一架构、模块或理论是通用智能的必要/充分条件。
3. **No architecture-by-accumulation.** 功能不等于独立模块；复杂机制必须通过消融证明净收益。
4. **Matched budgets and full accounting.** 同时核算参数、FLOPs、数据、存储、交互、延迟、能耗、工具和人工成本。
5. **Hidden tests and negative controls.** 防止任务泄漏、模板记忆、外部能力补足和选择性报告。
6. **Cross-disciplinary ideas are hypotheses.** 生物、物理、化学和数学机制必须经过抽象、实现、同预算比较和反证。
7. **ATG is a mathematical research direction, not an AI architecture.** 不把几何复杂度直接等同于智能、因果复杂度或 FLOPs。

## Current research baseline

- **Route A:** 从零研究最小智能模型；核心能力由 AWIA 自身训练和验证。
- **V3.1 roadmap:** P1 世界理解、P2 知识积累、P3 自主发现；P4 固定资源知识增长和 P5 稳定而可修正的个体连续性作为贯穿性质。
- **Competing candidates:** A 统一状态驱动、B 世界模型与主动认知、C 多尺度自适应与竞争记忆、D 资源调节的非平衡自适应动力学。D 目前仅为待验证候选。
- **Research tracks:** 生物记忆、信息论与数学、主动性与控制、个体性与元认知、物理与化学计算。
- **Experiment levels:** E0 极小有限状态环境、E1 动态网格与隐藏规则、E2 多任务非平稳长期学习、E3 跨领域和长期自主研究。
- **Evidence boundary:** 任何阶段性合成任务成功都不能单独证明 AGI；所有结论必须限定到实际验证范围。

## Repository map

### Current V3.1 governance
- [AWIA roadmap V3.1](docs/research/26-awia-roadmap-v3.1.md)
- [Cross-disciplinary mechanism research framework](docs/research/27-cross-disciplinary-research-framework.md)
- [Experimental protocol V1.0](docs/research/28-experimental-protocol-v1.md)
- [Research hypothesis register](docs/research/29-research-hypothesis-register.md)
- [Task 01 mathematical specification](docs/research/30-minimal-dynamic-agent-mathematical-spec-v1.md)
- [Task 01 E0 environment specification](docs/research/31-e0-finite-state-environment-spec-v1.md)
- [E0 environment implementation note V0.1](docs/research/32-e0-environment-implementation-note-v0.1.md)
- [E0 dataset manifest and IID/OOD split specification V1](docs/research/33-e0-dataset-manifest-and-splits-v1.md)
- [E0 abstention scoring protocol V1](docs/research/34-e0-abstention-scoring-protocol-v1.md)
- [E0 nonstationary mechanism-shift specification V1](docs/research/35-e0-nonstationary-mechanism-shift-spec-v1.md)
- [E0 deterministic shift prototype note V0.1](docs/research/36-e0-deterministic-shift-prototype-note-v0.1.md)
- [Core mathematical problem: finite-resource predictive-decision sufficient state](docs/research/37-finite-resource-predictive-decision-sufficiency-v1.md)
- [Cross-disciplinary CPDR mathematical framework V0.1](docs/research/38-causal-predictive-decision-rate-distortion-v0.1.md)
- [E0 exact analyzer prototype V0.1](docs/research/39-e0-exact-analyzer-prototype-v0.1.md)
- [Decision-witness finite-memory lower bound V0.1](docs/research/40-decision-witness-finite-memory-lower-bound-v0.1.md)
- [Research decision log](docs/DECISIONS.md)

### Route A and earlier research assets
- [Minimal-intelligence project reset: route A](docs/research/24-minimal-intelligence-project-reset.md)
- [Minimal-intelligence roadmap V2](docs/research/25-minimal-intelligence-roadmap-v2.md)
- [Prior-art and literature map](docs/research/01-prior-art.md)
- [Complete research problem register](docs/research/10-problem-register.md)
- [Autonomous capability formation research gates](docs/research/22-autonomous-capability-formation.md)
- [Unified cognitive architecture and attention-control framework](docs/research/23-unified-cognitive-architecture.md)
- [BioMemory research roadmap](docs/research/13-biological-memory-roadmap.md)
- [BioMemory BM0 research design](docs/research/13-biological-memory-bm0-design.md)
- [BioMemory synthetic benchmark specification](docs/research/14-biological-memory-benchmark-spec.md)
- [BioMemory external systems audit](docs/research/15-biomemory-external-system-audit.md)
- [BioMemory pilot plan](docs/research/16-biomemory-pilot-plan.md)
- [BioMemory baseline reproducibility preflight](docs/research/17-biomemory-baseline-reproducibility.md)
- [Hindsight v1.3.2 adapter design](docs/research/18-hindsight-p132-adapter-design.md)
- [Final deliverables and acceptance criteria](docs/research/12-final-deliverables.md)

### World-mechanism and mathematical research assets
- [Original research program (superseded by V3.1 for project-level priorities)](docs/research/00-research-program.md)
- [Mathematical formulation](docs/theory/02-mathematical-formulation.md)
- [ATG assessment and bridge questions](docs/theory/03-arithmetic-tensor-geometry.md)
- [Prototype design and usage](docs/experiments/PROTOTYPE.md)
- [Benchmark plan](docs/experiments/04-experiment-plan.md)
- [Initial validation and subsequent experiment records](docs/experiments/05-initial-validation.md)

Existing W/BM experiments, source code, benchmark generators, and historical documents are retained as research assets. Their results are not automatically evidence for the V3.1 candidate architectures; reuse requires checking task fit, controls, and resource comparability.

## Run the existing research prototype

```bash
python -m pip install -e ".[dev,causal]"
python -m pytest -q
python examples/run_first_benchmark.py
```

The existing mechanism-learning prototype and its historical validation records are a separate research asset. They do not by themselves implement or validate the V3.1 minimum-intelligence model.

## Current milestone

**V3.1 governance, Task 01 specifications, CPDR V0.1, the first deterministic E0 exact-analysis slice, and the decision-witness finite-memory lower-bound specification are recorded. The Task 01 branch contains an initial E0 environment kernel and deterministic shift schedule prototype; G0/G1 are not complete. No E0 agent baseline has been trained.**

Current E0 implementation status:
- Implemented: finite-state transition rules, aliased observations, probe/intervention actions, delayed feedback, evaluator audit records, diagnostic observation-equivalent rule pairs, and three structural rule families.
- Local focused tests: 21 passed in an isolated test directory. The repository-wide test suite has not yet been run.
- Dataset manifest prototype: separates validation/IID hidden instances from held-out rule-family OOD instances; stores per-rule and whole-manifest SHA-256. Eight new manifest tests passed in an isolated local test directory.
- Abstention scoring prototype: reports coverage, selective accuracy, correct identification, appropriate abstention, false confidence, and unnecessary abstention separately; ten focused tests pass.
- Implemented shift slice: deterministic transition-structure, observation-mapping, and reward-objective schedule is integrated into E0Environment; stochastic transition kernels/parameter shifts, gradual shifts, detector/adaptation baselines remain unimplemented.
- Exact-analysis slice: deterministic fully observed finite-horizon V/Q backward induction, task-history replay, Q-value distance, representative-action regret, and local 2ε-bound checker are implemented. This is not yet a POMDP/hidden-rule oracle; its new tests have not been run.
- Outstanding before G0/G1: solvability/coverage audit, process-level evaluator isolation, a frozen benchmark release process, and integrated/full-suite test execution.

Latest repository validation discovered a blocking syntax error in tests/test_e0.py (an unmatched closing brace at line 135) during pytest collection on PR #3 head bd8498e174079b05b20d27ade1a8d67ffbb83ec7. The offending brace has been removed in the current PR branch; a fresh CI run is required before claiming the suite passes.

Next:
1. Confirm the syntax repair by rerunning pytest collection and the complete repository suite in GitHub Actions.
2. Run and record E0 core, manifest, abstention, shift, and exact-analysis test groups; repair integration defects before adding oracle code.
3. Establish process-level agent/evaluator isolation and audit all object/API paths for hidden-state, rule, schedule, seed, evaluator-record, and oracle leakage.
4. Build a 2–4-state hidden-rule Bayesian belief-tree oracle with exact reward timing and delayed-feedback information state where applicable.
5. Verify Bellman values and decision-witness conditions, then validate full and relaxed B-bit regret converses against exact controller regret.
6. Compare witness-guided quantization, uniform belief quantization, sliding-window, and FIFO under matched cross-step memory bits, update FLOPs, retrieval, and interaction budgets.
7. Only after G0/G1 and benchmark audits pass, train B0, Elman RNN, and GRU baselines.

No architecture hypothesis has been supported or rejected by these software tests. No AGI, autonomy, personality, or consciousness milestone is claimed.

## Language

Research documents are primarily in Chinese. Mathematical notation and code identifiers use English conventions.
