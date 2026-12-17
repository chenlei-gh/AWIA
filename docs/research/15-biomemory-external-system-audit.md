# BM0 外部系统文献与代码审计（第一轮）

版本 0.1｜审计日期 2026-12-17｜公开仓库与文档快照审查

## 0. 审计范围

本轮审计官方 GitHub README、公开源代码入口、项目文档、包元数据和许可证。属于架构/接口级审查，不等于在 AWIA 环境中安装运行，也没有复现各项目的 benchmark 分数。正式复现时必须固定 release/tag、commit SHA、依赖锁文件、模型和运行配置。

证据等级：A=官方源代码/文档直接支持；B=项目方公开性能声明；C=基于公开材料的研究解释，仍需实验验证。

## 0.1 固定代码快照（本轮）

以下是本轮在官方仓库读取关键文件时使用的 main HEAD commit：

| 项目 | 仓库 | 审计 commit |
|---|---|---|
| Hindsight | https://github.com/hindsightai/hindsight | c48e03cb5a40892b520a85688cea0569a357c4c8 |
| Mem0 | https://github.com/mem0ai/mem0 | 01e71093f862b7a76d83384433f7be3a955da06e |
| Graphiti | https://github.com/getzep/graphiti | 7a8efd5b27a24be9f9e9201568b7d3a09a67a6bf |
| Letta Code | https://github.com/letta-ai/letta-code | a8565e61cb1d898aaf8140c194dce697049b9b65 |

本轮关键文件：Hindsight README.md；Mem0 mem0/memory/main.py；Graphiti graphiti_core/graphiti.py；Letta Code src/agent/prompts/letta.md。注意这些是滚动 main 分支快照，不是稳定 release。正式实验仍须优先选择稳定 tag 并固定其 commit；若没有合适 tag，才以这些 SHA 作为临时可复现版本。

## 0.2 稳定版本固定（2026-12-17）

本轮进一步确认了各项目官方 release/tag，并固定源码 commit。后续复现优先使用以下版本，而不是浮动 main：

| 项目 | 版本/tag | commit SHA | 说明 |
|---|---|---|---|
| Hindsight | v1.3.2 | a37f1f3bc7541195ffbb1492b34d957198475698 | 官方最新 release；MIT |
| Mem0 Python SDK | v2.2.1 | 94c3fe9f238f3dbf29c9ce98643bd71eb13077cd | 官方 Python SDK release；Apache-2.0 |
| Graphiti | v1.0.0 | 7a8efd5b27a24be9f9e9201568b7d3a09a67a6bf | 官方 1.0 release；Apache-2.0 |
| Letta Code | v0.34.103 | 86cedd7f68e9d6e2d7ec4cf448e38f08ac8afce1 | 官方 release；Apache-2.0 |

已在上述 release commit 读取：
- Hindsight v1.3.2：README.md；
- Mem0 v2.2.1：mem0/memory/main.py、pyproject.toml；
- Graphiti v1.0.0：graphiti_core/graphiti.py、pyproject.toml；
- Letta Code v0.34.103：README.md、src/agent/prompts/letta.md。

**版本元数据注意：** Graphiti v1.0.0 release 的 pyproject.toml 在该 tag 下仍声明 package version 1.0.0rc1。正式安装比较时应检查 PyPI 分发包版本与源码 tag 是否一致，不可只依据 Git tag 推断安装包元数据。

以上完成了稳定版本与关键文件固定，但不代表四个系统已成功安装或通过端到端运行测试。下一阶段必须在同一 AWIA 环境、同一模型/embedding、同一预算下运行基线。

## 1. 核心结论

**重大修正：此前 BM0 对 Hindsight 的定位低估了其能力。**

Hindsight 已明确提供 world facts、experiences、observations、mental models 多层记忆；Retain、Recall、Reflect 操作；语义、BM25、图关系和时间四路召回；由多条记忆巩固的 evidence-backed observations。官方文档还描述新证据到来时对 observation refine，而不是简单覆盖。

因此，“多类型记忆 + 经历/事实分流 + 反思巩固 + 关联检索 + mental models”本身不能作为 AWIA 的原创点。AWIA 必须把差异收窄到可证伪的世界机制学习、因果识别、主动实验与机制版本有效性。

## 2. 系统逐项审计

### 2.1 Hindsight — 最强直接近邻

- 仓库：https://github.com/hindsightai/hindsight
- 仓库声明 MIT。
- 已确认能力：world facts / experiences / observations / mental models；Retain 抽取事实、时间、实体和关系并归一化；Recall 并行执行语义、BM25、图/实体/时间/因果链接与时间范围检索，再融合和 rerank；Reflect 进行更深层的记忆综合；observations 可由多条证据巩固。
- 官方最佳实践文档称 raw content 不逐字存储，而由 LLM 抽取 facts/entities/relationships；这与 AWIA 的追加式原始 EventTrace 不同。
- 研究判断：Hindsight 的 causal-link retrieval 和 evidence-backed observations 不等于已证明具有因果可识别性保证。公开资料尚不足以确认它是否对 hidden confounding、intervention validity、mechanism misspecification、identified/partially-identified 状态校准提供形式化保证。不能断言没有，必须进一步追代码和实测。
- 决策：升级为 P0 第一外部基线。检查原始来源保留、支持证据追溯、模拟/反事实隔离、mental model 版本和有效域。

来源：
- https://github.com/hindsightai/hindsight
- https://github.com/hindsightai/hindsight/blob/main/hindsight-docs/src/pages/best-practices.mdx

### 2.2 Mem0 — 事实抽取、增量写入与多信号检索

- 仓库：https://github.com/mem0ai/mem0
- 仓库声明 Apache-2.0。
- OSS 源码 Memory.add 接受 user/agent/run scope、metadata、expiration、infer、memory_type 等参数。infer=True 路径由 LLM 抽取事实并决定相关记忆的 add/update/delete；infer=False 可将消息原样作为 raw memory 写入。
- 2026 年官方 README 描述新算法为 ADD-only 写入、多信号 semantic + BM25 + entity retrieval。官方明确说明所列 benchmark 分数来自 managed platform，含 OSS SDK 不具备的 proprietary optimizations，OSS 结果不应视为相同成绩。
- 研究判断：Mem0 是高质量事实/对话记忆基线；事实抽取、实体关联和混合检索不是 AWIA 创新。需区分 OSS 与托管版。
- 决策：P1 外部基线；固定 OSS tag，分别测试 infer 与 raw 两条路径。

来源：
- https://github.com/mem0ai/mem0
- https://github.com/mem0ai/mem0/blob/main/mem0/memory/main.py
- https://github.com/mem0ai/mem0/blob/main/docs/core-concepts/memory-operations/add.mdx

### 2.3 Graphiti — 时间知识图谱与事件来源链

- 仓库：https://github.com/getzep/graphiti
- graphiti-core 包元数据声明 Apache-2.0。
- 已确认能力：episode ingestion；从 episode 抽取并解析实体节点/关系边；事实有效时间与历史变化；事实可追溯到来源 episodes；semantic + keyword + graph traversal 混合检索；增量集成。
- 官方 README 明确说明 Graphiti 是框架，服务端认证、授权、租户隔离和输入控制需由宿主服务负责。
- 研究判断：时间化关系图不等于因果机制，图边不能自动证明干预效应。版本/API/driver 变化也会增加复现成本。
- 决策：P0 时间/关系记忆基线；固定 release 和单一 graph backend，评估历史查询、provenance 和 group 隔离。

来源：
- https://github.com/getzep/graphiti
- https://github.com/getzep/graphiti/blob/main/graphiti_core/graphiti.py
- https://github.com/getzep/graphiti/blob/main/pyproject.toml
- https://github.com/getzep/graphiti/blob/main/MIGRATION.md

### 2.4 Letta / Letta Code — 持久 Agent 状态、经历与程序性学习

- 当前 Letta 主仓库 README 指出活跃源代码已迁至 https://github.com/letta-ai/letta-code；旧 letta 仓库 V1 API server 已退役，archive 分支仅供历史复现。
- Letta Code 声明 Apache-2.0；品牌资产不包含在软件许可内。
- 当前公开架构描述：消息历史作为不可变 recall/experience memory；近期对话进入 context，旧消息可通过 recall 检索；memory blocks 和 external memory 由 Agent 管理；MemFS 将 prompts、memory、skills 映射为 git 跟踪文件；项目支持 sleep-time compute/dreaming 和 skill learning。
- 研究判断：长期经历、可编辑长期记忆、程序性技能和 dreaming 已被覆盖，不能作为 AWIA 独有功能。AWIA 差异应在可证伪机制知识和主动实验，而不是“更像人”。
- 决策：P1 架构对照；固定 Letta Code release，系统级对照时记录 harness、工具调用、上下文改写和 skill mutation。

来源：
- https://github.com/letta-ai/letta
- https://github.com/letta-ai/letta-code
- https://github.com/letta-ai/letta-code/blob/main/src/agent/prompts/letta.md

## 3. 初步比较矩阵

| 能力 | Hindsight | Mem0 OSS | Graphiti | Letta Code | AWIA 目标 |
|---|---|---|---|---|---|
| 经历保留 | experience pathway；原始内容非逐字保留 | raw add 可存原文；infer 路径抽取 | episodes 作为来源记录 | message history/recall memory | 追加式、可校验 EventTrace |
| 多层记忆 | world/experience/observation/mental model | facts、memory types、entity links | episodes/entities/facts/temporal graph | experience/memory blocks/external memory/skills | 记忆对象与机制对象分离 |
| 时间历史 | temporal retrieval | metadata/expiration，平台能力有差异 | temporal validity/history | conversation history/MemFS | valid time + recorded time + mechanism validity |
| 巩固学习 | observations + reflect + mental models | LLM extraction/add pipeline | episode-to-graph extraction | dreaming/skill learning | 证据约束差异重放与机制更新 |
| 关联检索 | semantic/BM25/graph/temporal | semantic/BM25/entity | semantic/keyword/graph | recall/search/subagents | 情境线索 + 机制结构检索 |
| 因果识别门控 | 未核实形式化保证 | 未核实 | temporal graph 不是因果识别证明 | 未核实 | identified/partial/unidentified/misspecified |
| 主动区分实验 | 未核实 | 未核实 | 非主要定位 | 未核实机制辨别策略 | 选择区分竞争机制的干预 |
| 模拟/真实隔离 | 需实测 | 需实测 | 需实测 | 需实测 | 来源类型硬隔离 |

“未核实”不等于断言没有该能力，而是本轮公开证据不足。

## 4. AWIA 差异化研究问题（修订版）

以下不再作为创新主张：
- 情景/语义记忆分层；
- world/experience/observation/mental model 多类型；
- 向量、BM25、图和时间混合检索；
- 反思、摘要和巩固；
- agent skill/procedural memory；
- 时间知识图谱和记忆版本化的基础实现。

改为检验以下机制是否产生可测收益：

1. **Mechanism-State Binding：** 抽象知识引用 AWIA Mechanism Cell 的版本、识别状态、适用域、识别条件、支持/反对证据；记忆系统不能独立将相关性提升为因果识别。
2. **Discriminative Replay：** 重放优先选择能区分竞争机制、暴露适用域边界或挑战当前机制的经历，而不是只按相关性、近期性或频次。
3. **Prediction-Error-Gated Consolidation：** 根据预先记录的预测与观察差异触发机制复审；不能用语言模型惊讶分数代替统计证据。
4. **Evidence-Validity Propagation：** 机制修订后，将依赖旧机制版本的抽象、预测和技能标记 stale/recheck，而不是静默更新。
5. **Intervention-to-Memory Loop：** 从竞争机制中选择信息量高、成本可接受、可执行的干预；结果回写经历层并更新机制证据。
6. **Counterexample & Simulation Firewall：** 保护低频反例；模拟/反事实/规划内容不能进入真实观察和识别证据集。

这些都是待检验假设，不是已证实优势。Hindsight 已有 causal-link retrieval 与 evidence-backed observations，因此 AWIA 必须证明其在机制识别、干预选择和版本有效性方面有增量收益。

## 5. 基线优先级

| 优先级 | 基线 | 纳入方式 |
|---|---|---|
| P0 | Append-only event store + BM25/vector hybrid | 本地实现 |
| P0 | Hindsight | 固定 OSS release 本地运行 |
| P0 | Graphiti | 固定 release + 单一 graph backend |
| P1 | Mem0 OSS | 固定 tag；infer/raw 两路径 |
| P1 | Letta Code | 固定 release，系统级对照 |
| P2 | Generative Agents | 复现重要性/近期性/相关性和 reflection 机制 |

## 6. 许可与复现注意

- Mem0 OSS：Apache-2.0；托管平台 proprietary optimization 不随 OSS 自动开放。
- Graphiti：graphiti-core 元数据为 Apache-2.0；数据库、模型和 embedding 服务另有许可。
- Hindsight：仓库声明 MIT；模型权重、数据集、云服务另有许可/条款。
- Letta Code：Apache-2.0；品牌资产排除。
- 许可证只是初筛；实际采用必须审查具体 tag 和所有依赖。

## 7. 未完成项

- [x] 已固定四个项目官方 release/tag 与 commit SHA；
- 尚未安装运行外部系统；
- 尚未复现其 benchmark；
- 尚未完成 Hindsight provenance/causal claims 的全链路代码审计；
- 尚未完成 Letta Code dreaming/skill mutation 的全链路审计；
- 尚未做同模型、同 token、同任务流预算的公平成本比较。

## 8. 审计裁决

第一轮架构/接口审计与关键入口代码快照审查已完成，并固定了四个仓库 HEAD commit。Hindsight 升级为 P0 最强近邻。AWIA 的差异化目标从“生物式记忆架构”收窄为“记忆驱动的可验证世界机制学习与主动因果实验”。

**状态：四个稳定 release 已固定，关键入口文件已读取；完整数据流/存储模型追踪、安装运行、端到端测试和公平比较未完成。G-BM0 不通过。**
