# BM0 外部系统文献与代码审计

版本 0.2｜审计日期 2026-12-17｜稳定版本源码路径审计（第二轮）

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
- Hindsight v1.3.2：README.md、`models.py`、retain/fact extraction/fact storage/link creation、recall/link expansion、reflect/retractions、observations 与 Retain API 文档；
- Mem0 v2.2.1：`mem0/memory/main.py`、`mem0/utils/entity_extraction.py`、`pyproject.toml`；
- Graphiti v1.0.0：`graphiti_core/graphiti.py`、`edges.py`、`nodes.py`、maintenance/edge_operations、search/search.py、`MIGRATION.md`、`pyproject.toml`；
- Letta Code v0.34.103：README.md、`src/agent/prompts/letta.md`、reflection subagent、deferred-memory skill、`/sleeptime` 与 `/dream` 命令入口。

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
- **原始内容并非必然不保存。** v1.3.2 的 `Document.original_text` 有原文列；`store_document_text` 默认值在配置中为 `true`，bank 可显式设为 `false`，关闭时 document/chunk 原文不存，但仍保留基于原文计算的 content hash。Retain 文档中“content is never stored verbatim”的表述与当前代码/配置不一致，不能据此判定原始材料不保留。
- 新增代码证据：Hindsight 的 `reflect/retractions.py` 已根据 mental model/derived document 的 `based_on` 来源 ID，检测其引用的 world/experience/observation 是否不再 live，并把失去来源的事实作为 retraction 输入；retain 重入也会删除由旧事实派生的 stale observations 并触发后续重建。这已经是来源失效检测和派生知识撤回的直接先前工作。AWIA 不能把泛化的“证据失效传播”作为原创点。更窄的待测差异只能是：Mechanism Cell 的版本、识别状态、适用域/识别条件，以及其依赖的预测/干预策略/技能在机制修订后的类型化 stale/recheck/revalidated 语义，并需要和 Hindsight retraction + 普通依赖图/TMS 对照。
- 研究判断：Hindsight 的 causal-link retrieval 和 observations 中的因果文本/关系不等于已证明具有因果可识别性保证。代码能抽取并存储 causes/caused_by/enables/prevents 关系供召回扩展；公开路径仍未显示由干预设计、识别假设、潜在混杂处理和误识别校准共同构成的形式化因果识别门控。这里仍应写“尚未证明/待实测”，不写“没有”。
- 决策：升级为 P0 第一外部基线。检查原始来源保留、支持证据追溯、模拟/反事实隔离、mental model 版本和有效域。

来源：
- https://github.com/hindsightai/hindsight
- https://github.com/hindsightai/hindsight/blob/main/hindsight-docs/src/pages/best-practices.mdx

### 2.2 Mem0 — 事实抽取、增量写入与多信号检索

- 仓库：https://github.com/mem0ai/mem0
- 仓库声明 Apache-2.0。
- OSS 源码 Memory.add 接受 user/agent/run scope、metadata、expiration、infer、memory_type 等参数。infer=True 路径由 LLM 抽取事实并决定相关记忆的 add/update/delete；infer=False 可将消息原样作为 raw memory 写入。
- 2026 年官方 README 描述新算法为 ADD-only 写入、多信号 semantic + BM25 + entity retrieval。官方明确说明所列 benchmark 分数来自 managed platform，含 OSS SDK 不具备的 proprietary optimizations，OSS 结果不应视为相同成绩。
- 第二轮源码细节：在固定 v2.2.1 的 `Memory.add(infer=True)` 写入路径中，`_add_to_vector_store` 使用 `ADDITIVE_EXTRACTION_PROMPT`，分阶段做上下文检索、一次 LLM 抽取、批量 embedding、hash 去重、ADD-only 批量持久化和实体关联；这个写入分支没有把现存记忆自动 UPDATE/DELETE。`infer=False` 则逐消息按原文写入。方法 docstring 仍描述 infer=True 会决定 add/update/delete，与当前这条实现路径不完全一致；应以固定 SHA 的可执行代码为准。`update()`/`delete()` 仍作为独立显式 API 存在。
- 代码检索侧实际结合语义向量候选、keyword/BM25 分数和实体 boost；不是简单的单路向量 recall。
- 研究判断：Mem0 是高质量事实/对话记忆基线；事实抽取、ADD-only 去重、实体关联和混合检索不是 AWIA 创新。需区分 OSS 与托管版。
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
- 第二轮源码细节：`add_episode()` 的数据路径由 LLM 抽取实体节点，再抽取/解析实体关系边，做重复与矛盾候选判断，处理边失效并写入图；`EntityEdge` 区分 `valid_at`/`invalid_at`（事实有效时间）与 `expired_at`（系统记录失效操作的时间），并保留 episode reference time。搜索可配置 BM25、cosine similarity 和 BFS 图遍历；Graphiti 1.0 对每次读写/删除都要求明确非空 group_id(s)。
- 研究判断：Graphiti 不只是时间字段图谱，还实现基于 LLM 候选判断的重复/矛盾边管理；但时间有效性与边矛盾处理仍不等于由随机干预、识别假设和统计检验支撑的因果机制识别。图边不能自动证明干预效应。版本/API/driver 变化也会增加复现成本。
- 决策：P0 时间/关系记忆基线；固定 release 和单一 graph backend，评估历史查询、provenance 和 group 隔离。

来源：
- https://github.com/getzep/graphiti
- https://github.com/getzep/graphiti/blob/main/graphiti_core/graphiti.py
- https://github.com/getzep/graphiti/blob/main/pyproject.toml
- https://github.com/getzep/graphiti/blob/main/MIGRATION.md

### 2.4 Letta / Letta Code — 持久 Agent 状态、经历与程序性学习

- 当前 Letta 主仓库 README 指出活跃源代码已迁至 https://github.com/letta-ai/letta-code；旧 letta 仓库 V1 API server 已退役，archive 分支仅供历史复现。
- Letta Code 声明 Apache-2.0；品牌资产不包含在软件许可内。
- 第二轮源码细节：固定版本的 Agent prompt 明确将各 conversation 的消息历史作为不可变 recall/experience memory，近期消息进入 context，旧消息由 recall subagent 搜索；memory blocks 可由 Agent 编辑以改变未来 prompt，外部 Markdown/文件/skills 通过 git-backed MemFS 管理；reflection subagent 在后台审查近期对话并更新 memory，只有出现可复用多步骤流程时才生成/维护 skill。README/命令注册提供 `/dream`/`/reflect` 与 `/sleeptime` 设置入口。
- 研究判断：这些能力已经覆盖经历保留、长期自我编辑、程序性技能学习和周期性反思/“dreaming”产品机制。它们主要通过 prompt/文件/技能改变未来 agent 行为；不能据此推断它已具备 AWIA 所需的可校准机制识别。
- 研究判断：长期经历、可编辑长期记忆、程序性技能和 dreaming 已被覆盖，不能作为 AWIA 独有功能。AWIA 差异应在可证伪机制知识和主动实验，而不是“更像人”。
- 决策：P1 架构对照；固定 Letta Code release，系统级对照时记录 harness、工具调用、上下文改写和 skill mutation。

来源：
- https://github.com/letta-ai/letta
- https://github.com/letta-ai/letta-code
- https://github.com/letta-ai/letta-code/blob/main/src/agent/prompts/letta.md

## 3. 初步比较矩阵

| 能力 | Hindsight | Mem0 OSS | Graphiti | Letta Code | AWIA 目标 |
|---|---|---|---|---|---|
| 经历保留 | experience pathway；默认保留原始文档文本，可按 bank 关闭 | raw `infer=False` 可存原文；`infer=True` 抽取事实 | episodes 作为来源记录 | message history/recall memory | 追加式、可校验 EventTrace |
| 多层记忆 | world/experience/observation/mental model | facts、memory types、entity links | episodes/entities/facts/temporal graph | experience/memory blocks/external memory/skills | 记忆对象与机制对象分离 |
| 时间历史 | temporal retrieval | metadata/expiration，平台能力有差异 | temporal validity/history | conversation history/MemFS | valid time + recorded time + mechanism validity |
| 巩固学习 | observations + reflect + mental models | LLM extraction/add pipeline | episode-to-graph extraction | dreaming/skill learning | 证据约束差异重放与机制更新 |
| 关联检索 | semantic/BM25/graph/temporal | semantic/BM25/entity | semantic/keyword/graph | recall/search/subagents | 情境线索 + 机制结构检索 |
| 因果识别门控 | 未核实形式化保证 | 未核实 | temporal graph 不是因果识别证明 | 未核实 | identified/partial/unidentified/misspecified |
| 主动区分实验 | 尚未发现正式识别/设计保证；待实测 | 不是该 OSS SDK 的主要功能 | 不是该图框架的主要功能 | 不是其记忆基线的已证实能力 | 选择区分竞争机制的干预 |
| 模拟/真实隔离 | 尚待针对具体来源类型与重放路径实测 | 尚待实测 | 尚待实测 | 需针对合成/推演写回路径实测 | 来源类型硬隔离 |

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
- 已完成 Hindsight Retain→存储→链接→Recall 图扩展→Reflect retraction 的关键代码路径审查；仍需运行端到端来源撤回/重建测试；
- 已完成 Letta Code 经历/记忆文件/后台 reflection 与 skill 更新入口审查；仍需运行端到端触发、合并、版本历史测试；
- 尚未做同模型、同 token、同任务流预算的公平成本比较。

## 8. 审计裁决

第二轮已在四个固定 release SHA 上完成关键数据路径追踪。Hindsight 是 P0 最强近邻：它不仅有多层记忆、观察巩固和混合检索，还具有可选原文留存、证据引用和失去来源后的 retraction。Graphiti 有更完整的双时间/事实有效区间和矛盾边失效管理。Mem0 v2.2.1 的 OSS 代码路径与 README/documentation 的泛化描述存在细节差异，尤其需以固定实现区分 ADD-only 自动写入与显式 update/delete。Letta Code 已实现经历 recall、Git-backed memory、后台 reflection 和 skill learning。

**审计裁决：** 原本的六项差异假设中，单纯的“证据有效性传播”必须降级为先前工作；“原始经历追加保存”不再是系统层的空白（但 AWIA 对 EventTrace 的不可变数据契约仍可作为自身质量要求）；“多层记忆/巩固/重放/技能学习”也不应单独声称创新。当前最需要实验验证的差异缩为：
1. 由机制识别状态、识别假设、适用域和机制版本联合约束的 Mechanism-State Binding；
2. 对能够区分竞争机制的反例/经历执行 Discriminative Replay，并在相同计算预算下提升 OOD 机制辨别；
3. 将观测、随机干预、非随机行动、模拟轨迹严格分层，防止记忆检索/重放导致 false identified 或模拟污染；
4. 在前述约束下，将干预选择、真实结果、机制后验/状态更新形成 Intervention-to-Memory Loop。

上述差异仍全部是可证伪假设。四个 release 已完成关键源码路径审计，但尚未安装运行、完成端到端测试或公平预算比较；G-BM0 不通过。


## 8. 本地外部基线运行预检

Hindsight v1.3.2 的 Python/Apple Silicon 安装路径、Ollama provider、pg0 与本地 embedding/reranker 配置已单独记录于 [BM0 外部基线可复现性预检](17-biomemory-baseline-reproducibility.md)。审计确认固定 release 的官方文档支持 macOS arm64 bare-metal pip，并明确 Docker CPU llama.cpp 示例只适合 smoke test；尚未安装或运行，也没有执行 retain/recall 行为复现。该状态不能记为基线通过。


## 9. Hindsight adapter 字段级审查

固定 release 的 Python SDK、retain/recall models、RecallResult、DocumentResponse 与 Retain/Recall 源码路径已进一步审查。写入 metadata 会参与 fact-extraction prompt，并被附加到每个 extracted fact；Recall result 返回 metadata、document_id、tags、source_fact_ids。Document API 可按 bank_id+document_id 返回 original_text（需 store_document_text=true）。对应数据映射、tag scope、P1 exact document retrieval 与 P6 双层资格要求见 [Hindsight v1.3.2 adapter 设计](18-hindsight-p132-adapter-design.md)。尚未做 live API round-trip。


## 10. Shared observation 与 tag-filter 交互修正

v1.3.2 源码与文档明确：observation_scopes=shared 把 observations 写入空 tag scope；Recall 的 all / any 包含无 tag observations，all_strict / any_strict 排除无 tag observations。故 adapter 将 raw-fact-only 严格过滤与含 observation 的 Recall 分开，并对 full recall 中 observation 的 source_fact_ids 做完整解析与 provenance 校验。详见 [Hindsight adapter 设计](18-hindsight-p132-adapter-design.md)。这一项是静态源码核实，不代表 live API 行为验证。
