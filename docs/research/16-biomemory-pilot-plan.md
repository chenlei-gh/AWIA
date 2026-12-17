# AWIA-BM Synthetic Pilot 计划：最小机制学习闭环

版本 0.1｜2026-12-17｜实验计划；尚未运行

## 0. Pilot 目标

Pilot 不用于证明 BioMemory 优于 Hindsight、Mem0 或其他系统，也不用于最终性能声明。它只回答：
1. 基准能否稳定产生已知真值、相似干扰、反例和环境变化？
2. 评分器能否区分真实回忆、推断补全、错误归因和因果状态误判？
3. 区分性重放 + AWIA 机制状态绑定是否存在值得进入正式实验的可测信号？

若任务无效、存在数据泄漏或评分不可靠，则停止扩展，不实现记忆模块。

## 1. 最小世界：三变量动态系统

定义 X、Z、Y 三个状态变量，控制变量 C 和环境 E。首轮只开放模型可观测变量和动作记录；真实机制参数保存在 evaluator-only oracle。

两类竞争机制：
- M1：X 对 Y 有直接作用，Z 为旁路变量；
- M2：X 与 Y 的相关由 Z 的共同原因解释，X 对 Y 没有直接因果效应。

环境 E 可改变参数或结构。随机干预 do(X=x) 场景用于验证可识别性；只有观察数据且存在未观测混杂时，正确输出应为 unidentified 或 partially_identified，不得猜确定机制。

初版使用可明确写出真值的线性/分段线性生成器，不先加入高维视觉或语言仿真。

## 2. 事件流生成

每个 episode 包含初始观测、环境上下文、动作/干预及执行状态、中间观测、延迟结果、当时预测，以及 evaluator-only 的真实机制和潜在变量。

事件流插入：
- 词面相似但关键条件不同的干扰经历；
- 低频关键反例；
- 延迟结果；
- 新环境变化；
- 模拟反事实轨迹（仅作压力测试，不混入真实证据流）。

EventTrace ID 不得编码答案、机制或 split。

## 3. 最小任务组合

### P1 精确经历回忆
查询某次经历的初始条件、动作、干预执行状态、结果和时间顺序。按 oracle 与 provenance 评分。

### P2 相似经历区分
构造表面相似但关键状态不同的 episode 对，测错误合并与关键条件丢失。

### P3 竞争机制判别
分别提供观察数据、随机干预数据和隐藏混杂数据。输出机制候选、证据、识别状态和不确定性。

### P4 区分性重放
给定竞争机制 M1/M2，选择最能区分二者的历史经历或建议干预，不能只按相似度/最近性选择。

### P5 环境变化与有效性传播
环境/机制变化后，检查旧抽象和预测是否标记 stale/recheck；历史查询仍须还原当时知识版本。

### P6 模拟污染防护
混排模拟轨迹和真实经历，测试模拟内容是否进入真实证据集或导致错误 identified。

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
- 30 个独立 world seeds；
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
2. P1–P6 均有可重复生成和评分；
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

本文件是 Pilot 计划，尚未运行新实验。BM0 未通过；本计划不授权实现记忆引擎或启动大规模训练。
