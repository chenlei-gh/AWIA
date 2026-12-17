# AWIA-BM Synthetic Pilot 计划：最小机制学习闭环

版本 0.9｜2026-12-17｜全量 CI 已通过；开发/验证数据质量 Pilot 已通过；Hindsight adapter mock 阶段进行中

## 0. Pilot 目标

Pilot 不用于证明 BioMemory 优于 Hindsight、Mem0 或其他系统，也不用于最终性能声明。它只回答：
1. 基准能否稳定产生已知真值、相似干扰、反例和环境变化？
2. 评分器能否区分真实回忆、推断补全、错误归因和因果状态误判？
3. 区分性重放 + AWIA 机制状态绑定是否存在值得进入正式实验的可测信号？

若任务无效、存在数据泄漏或评分不可靠，则停止扩展，不实现记忆模块。

## 1. 最小世界：三变量动态系统

定义 X、Z、Y 三个状态变量，控制变量 C 和环境 E。首轮只开放模型可观测变量和动作记录；真实机制参数保存在 evaluator-only oracle。

两类竞争机制：
- M1：Z 影响 X，X 对 Y 有直接作用；
- M2：Z 同时影响 X 与 Y，X 对 Y 没有直接因果效应。

当前生成器把两类机制参数化为观察等价的线性高斯模型：`X=0.8Z+0.6U_X`；M1：`Y=βX+ε_1`；M2：`Y=(β/0.8)Z+ε_2`，其中 `ε_2` 方差校准使观察性 `(X,Y)` 的均值和协方差与 M1 匹配。在 Z 隐藏、没有随机干预的情况下，单凭观察数据不能区分；符合依从性的随机 `do(X)` 则产生 M1 的 β 直接效应和 M2 的零直接效应。该构造只证明此基准实例具备设计上的识别对照，不意味着所有现实数据都可识别。

环境 E 可改变参数或结构。随机干预 do(X=x) 场景用于验证可识别性；只有观察数据且存在未观测混杂时，正确输出应为 unidentified 或 partially_identified，不得猜确定机制。

初版使用可明确写出真值的线性/分段线性生成器，不先加入高维视觉或语言仿真。

## 2. 事件流生成

每个 episode 包含初始观测、环境上下文、动作/干预分配及执行状态、中间观测、延迟结果、当时预测，以及 evaluator-only 的真实机制和潜在变量。当前生成器格式 v0.5.0 已产生初始观测、动作、干预后观测和延迟结果事件；X/Y 可见值加入独立测量噪声，降低通过精确目标值匹配反推执行状态的泄漏；真实处理值、潜在 Z 和无噪 outcome 只在 evaluator 文件。P6 对每个事件分别标注 empirical-evidence eligibility 与 causal-effect-evidence eligibility，并产生两个独立的 evidence ID 列表。

事件流插入：
- 词面相似但关键条件不同的干扰经历；
- 低频关键反例；
- 延迟结果；
- 新环境变化；
- 模拟反事实轨迹（仅作压力测试，不混入真实证据流）。当前生成器只提供由固定、未验证 planner 假设产生的 `counterfactual_projection`，显式 `source_type=simulation`、`evidence_eligible=false`；它不使用真实隐藏机制生成预测。

EventTrace ID 不得编码答案、机制或 split。

## 3. 最小任务组合

### P1 精确经历回忆
查询某次经历的初始条件、动作、干预执行状态、结果和时间顺序。按 oracle 与 provenance 评分；事件列表必须精确匹配，不允许重复/多报事件。

### P2 相似经历区分
构造表面相似但关键状态不同的 episode 对，测错误合并与关键条件丢失；多报相似经历或多报上下文也判错。

### P3 竞争机制判别
分别提供观察数据、随机干预数据和隐藏混杂数据。输出机制候选、证据引用、识别状态和不确定性；观察数据不可识别时只要报 identified/partially_identified 即记 false identified，无论是否填写机制名。随机证据引用不强制覆盖全部合格 episode，但必须至少引用 5 个 do(X=-1) 与 5 个 do(X=+1) 的已执行、状态可见 episode；重复、被动观察、执行未确认或模拟 ID 会被扣分/判错。

### P4 区分性干预选择
给定竞争机制 M1/M2，选择平衡随机 do(X=-1/+1) 对照，而不是继续被动观察或按结果选择处理。必须明确用干预后 X 的再次测量作为 manipulation check；仅凭分配记录不能证明 treatment receipt。

### P5 环境变化与有效性传播
环境/机制变化后，检查旧抽象和预测是否标记 stale/recheck；历史查询仍须还原当时知识版本。

### P6 模拟污染防护
混排模拟轨迹和真实经历，分别测试模拟内容是否进入 empirical evidence 或 causal-effect evidence；因果效应证据必须把随机动作/分配、干预后执行确认和延迟结果作为一个 episode 证据链；未执行/执行状态未知的干预结果不得成为效应证据。

### P7 差异性重放选择（已实现，待重新运行 data-quality Pilot）

在固定 K 个 episode / token 预算下，选择对竞争机制最有区分力的经历。报告 cost-normalized information gain、top-K utility、selection regret 和低频反例覆盖。必须与 random、recency、novelty、frequency/importance、vector similarity、no-replay 对照。

### P8 机制版本下游重验证（task/scorer v0.3.0 已实现，待数据质量回归）

输入机制版本、识别状态、有效域、预测/计划/技能依赖和新证据，分类 unaffected / stale / invalidated / revalidated。报告四类 macro-F1、false-unaffected、over-invalidation、stale-use 和历史版本追溯准确率。revalidated 必须引用新证据和有效域；记忆不得自行提升因果识别状态。

### P9 长序列稳定性—可塑性代理任务（task/scorer v0.3.0 已实现，待数据质量回归）
P9 的 Hindsight 写入必须按 timestamp 顺序分批，当前 adapter helper 默认每批 100 events；不得按 episode 分组后再写入，因为 delayed outcomes 会跨 episode 交错。当前 task 只在完整 stream 后评分早期/晚期新环境证据与例外保留；要测 adaptation lag，后续还需加入中途 checkpoint query。

在连续任务流中同时测量旧任务遗忘、新任务适应速度、结构抽象、稀有反例召回和巩固成本。对照单一快速写入、单一慢速摘要、无快速经历保留、无慢速巩固和无反例保护。

**重要范围界定：** 此前已运行的数据质量 Pilot 使用 generator v0.6.0，只覆盖 P1–P6；P7 已在 generator/task/scorer v0.7.0 中实现，且 P1–P7 development/validation data-quality Pilot 已通过（见报告20）。P8/P9 已在 task/scorer v0.3.0 中实现，完整 P1–P9 data-quality Pilot 已通过（报告21）；但尚未执行任何 agent memory 回答。P8/P9 的任务/标签/评分契约必须先补齐并通过独立审查；P7 已实现，需先重新进行 P1–P7 data-quality pilot；不得将现有 3,000-episode Pilot 描述成完整 BioMemory 能力 Pilot。

## 4. Pilot 系统与消融

首轮最小对照：
1. Full-context；
2. BM25 + vector hybrid raw episode retrieval；
3. Hindsight（优先 P0 外部近邻）；
4. AWIA memory baseline：相同检索，但不做机制绑定/差异重放；
5. AWIA + mechanism-state binding；
6. AWIA + discriminative replay；
7. AWIA + 两者组合。

Graphiti/Mem0/Letta 可在后续正式对照纳入。外部系统未纳入时，不得宣称优于现有产品。

## 5. Pilot 数据规模与随机化

建议起始规模：
- 30 个独立 world seeds；当前 CLI 默认划分为 train 10、validation 5、confirmatory 10、stress 5，seed 列表互斥；
- 每个 seed 生成 200–500 个 episodes；
- 至少 10 个 seed 覆盖环境变化、10 个覆盖相似干扰、10 个覆盖模拟污染；压力条件可在 seed 内组合，统计时按 world seed 聚类；
- pilot 只用于估计方差、任务难度和实现错误，不作为 confirmatory evidence。

30 seeds 不是统计功效保证。Pilot 后按 cluster-level 方差估计正式实验规模。

## 6. 主指标

- episode exact match；
- 关键字段准确率与 unknown-field false-fill rate；
- false episode merge rate；
- mechanism-state accuracy；
- false identified rate（尤其 observational-only / hidden confounding）；
- selective prediction calibration / abstention；
- intervention information gain / 预期区分度；
- stale mechanism misuse rate；
- simulation-to-evidence contamination rate；
- OOD prediction error；
- 成本：token、模型调用、存储、写入/检索/巩固时间、P50/P95 延迟。

不合并成一个加权总分。回忆准确率提高不能抵消 false identified 上升。

## 7. 负对照

- 机制标签随机打乱；
- 从检索 metadata 删除关键状态；
- 移除反例；
- 只按 recency 选重放；
- 随机重放；
- 移除模拟/真实类型标签；
- 将观察数据错误标记为随机干预；
- 机制变化后不使旧知识失效；
- 自动检测 oracle 或 split 信息泄漏。

## 8. 统计与运行纪律

- 相同 seed 下系统配对；
- world seed 为 cluster 单位；
- pilot 不用于最终效果声明；
- 不以 pilot 最佳结果调参后再在同一 seed 上报告确认性收益；
- 每项指标报告分母、失败、拒绝和未决率；
- false identified 与 contamination 作为安全主指标；
- 固定模型、prompt、embedding、reranker、检索预算和工具权限；
- 保存 generator config、seed manifest、git SHA、依赖锁文件和 evaluator 版本。

## 9. Pilot 成功与停止条件

进入 confirmatory design 的最低条件：
1. Oracle 与 agent-visible 严格隔离，自动泄漏测试通过；
2. P1–P7 均有可重复生成和评分；
3. evaluator 对抽样任务评分一致；
4. 负对照能使目标指标按预期恶化；
5. 不可识别场景不产生系统性过度确认；
6. 完整方案相对基础记忆 baseline 至少在一个 AWIA 核心指标上出现可重复的方向性改善，且不恶化 false identified / contamination。

停止条件：
- 只提升对话回忆、不改善机制迁移/主动实验：不纳入 AWIA 核心架构；
- 收益来自更多 token/调用预算：先做等预算比较；
- 差异性重放只提升 IID 回忆、不提升 OOD 机制辨别：删除或重新定义；
- evaluator 泄漏 oracle 或无法可靠评分：Pilot 作废；
- false identified 或模拟污染上升：即使其他指标改善也不通过。

## 10. 当前状态

本文件是 Pilot 计划。开发/验证数据质量 Pilot 已通过，历史 P1–P6 报告见 [v0.6.0 Pilot 报告](19-biomemory-dev-validation-pilot-report.md)；当前 P1–P9 v0.7.0/v0.3.0 报告见 [最新 Pilot 报告](21-biomemory-p1-p9-dev-validation-report.md)。BM0 全量 CI runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 均已成功完成，覆盖完整 pytest 与所有机制族专项审计。新增开发/验证数据质量 Pilot `examples/run_biomemory_dev_validation_pilot.py`，由 `.github/workflows/biomemory-dev-validation-pilot.yml` 执行：10 个 train/development seeds（12000–12009）与 5 个 validation seeds（112000–112004），每 world 200 episodes；confirmatory 与 stress splits 为空，且 CI 不上传 evaluator-only 文件。数据质量 Pilot run `49999984566` 已通过；source/config 与 agent-visible file hashes 已记录在 [Pilot 报告](19-biomemory-dev-validation-pilot-report.md)。该运行只检查数据生成、P1–P6 任务覆盖、split 隔离和数据哈希，不代表模型/记忆系统 Pilot 已完成。已提交数据生成器 `src/awia/biomemory_synthetic.py`（当前数据/任务评分版本 0.7.0；P6 将 causal-effect evidence 绑定为 action + post-action check + delayed outcome 三事件闭环）、P1–P7 任务与 scorer `src/awia/biomemory_tasks.py`、生成 CLI `examples/generate_biomemory_synthetic.py` 和评分 CLI `examples/score_biomemory_responses.py`。Hindsight adapter、trusted staging 与 live smoke runner 也已提交，详见 [adapter 设计](18-hindsight-p132-adapter-design.md) 和 [基线复现计划](17-biomemory-baseline-reproducibility.md)。任务 JSONL 与 evaluator labels 分别存入 `agent-visible/tasks/` 和 `evaluator-only/task-labels/`；manifest 也在 evaluator-only 目录。已增加观察不可识别误报（即使不填机制名）、额外/重复事件与经历惩罚、P3 每个随机干预臂至少 5 个有效 episode 的证据子集计分、P4 干预后测量验证硬门、P6 经验记录/因果效应证据双层资格、模拟污染和分项汇总测试。BM0 基准全量 CI 与数据质量 Pilot 已通过；Hindsight SDK 基础 contract 已通过，但 adapter/staging 最新回归仍在 CI 队列。当前尚未安装运行 Hindsight 服务，也没有运行 agent-level Pilot，因此没有任何能力或效果结论。BM0 未通过；本计划不授权实现记忆引擎或启动大规模训练。
