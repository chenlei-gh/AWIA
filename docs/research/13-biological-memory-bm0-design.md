# AWIA-BioMemory BM0：研究设计、对象模型与基准冻结

版本 0.1｜建立日期：2026-12-17｜研究规格，不是实现或验证声明

## 0. BM0 的任务与非目标

BM0 要回答一个问题：**是否存在一组可实现、可证伪的记忆计算机制，能在相同模型与资源预算下，比现有记忆系统更好地支持长期经历保真、结构学习、经验迁移和 AWIA 机制学习？**

BM0 不开发记忆引擎，不训练新基础模型，不把脑区名称映射成软件服务，也不宣称已经实现人类式理解。交付是可审查的理论规格、对象契约、基准协议、基线矩阵、预注册阈值和阶段门决策。

AWIA 的主目标仍是世界机制学习、因果识别、主动实验、机制修订和知识有效性。BioMemory 只有在能够改善这些能力时才有架构价值。

## 1. 生物科学依据：借鉴功能，不照搬脑区

### 1.1 互补学习系统与稳定性—可塑性问题

互补学习系统（Complementary Learning Systems, CLS）提出快速、稀疏/模式分离的经历学习与慢速、重叠的结构学习之间的分工，以缓解快速学习新经历与稳定保留既有知识之间的冲突。

近期关于 C-HORSE 的综述进一步强调，海马体内部也可能同时参与经历分离和跨经历结构学习；不能把“海马体只负责情景记忆、新皮层只负责语义记忆”当成完整生物事实。[C-HORSE 综述](https://pmc.ncbi.nlm.nih.gov/articles/PMC13769426/)

**AWIA 计算假设 H1：** 快速经历写入通路与渐进结构学习通路分离，并通过可追溯证据链接协作，可以降低新经历写入对既有知识的破坏，同时提高跨经历规律学习。

### 1.2 情景—语义交互与重放巩固

Spens 与 Burgess 2026 年发表于 Nature Communications 的计算模型，将压缩经历编码、经历重放、生成式结构学习、记忆重建和未来预测放入同一框架。该工作是计算模型，不是已证实的完整脑机制，也不是现成的通用 AI 记忆产品。[论文](https://www.nature.com/articles/s41467-026-74357-6)

**AWIA 计算假设 H2：** 在预算受限时，选择性重放经历并训练/更新结构模型，可能比只保留静态摘要或每次检索原始记录更有利于未见情境迁移；该收益必须与重放成本和重建错误一起衡量。

### 1.3 联想结构与情境线索

Vector-HaSH 研究提出基于空间支架的高容量联想和情景记忆模型，强调内容存储与稳定状态检索动力学的区分。[Nature 论文记录](https://pubmed.ncbi.nlm.nih.gov/39814883/)

**AWIA 计算假设 H3：** 仅靠语义向量相似度可能不足以恢复经历；实体、时间、状态、动作、结果和上下文的组合线索，可能降低相似经历混淆，并提高部分线索下的情境恢复率。

### 1.4 生物记忆不是无损数据库

生物记忆存在重构、抽象和失真风险。AWIA 不应复制可能造成证据污染的部分。我们采用工程上的加强约束：原始观测与行动记录追加保存；解释和抽象版本化；检索补全显式标记推断字段；模拟内容与真实经历隔离。

**原则：** 生物启发决定研究问题，证据完整性决定工程实现。

## 2. 对现有 AI 记忆系统的定位

| 系统/研究 | 已有贡献 | BM0 需要避免的重复 | 尚需检验的差异空间 |
|---|---|---|---|
| MemGPT / Letta | 工作上下文与外部长期存储的分层管理 | 不把上下文分页包装成新记忆理论 | 经历与结构学习的双通路、可验证重放 |
| Generative Agents | 自然语言经历流、重要性/近期性/相关性召回、反思形成高层记忆 | 不把摘要、反思和向量检索简单重命名 | 反思是否改善可迁移的世界结构，而非仅改善行为连贯性 |
| Mem0 | v2.2.1 OSS `infer=True` 自动写入采用 ADD-only 抽取/去重/实体关联和语义+BM25+实体检索；`infer=False` 可存原文；update/delete 是独立 API | 不把事实抽取、ADD-only 去重、实体关联和混合召回当作原创；托管平台成绩不可直接归属于 OSS | 结构学习、低频反例保护、模拟证据隔离和因果校准 |
| Zep / Graphiti | 事件/实体图与双时间语义，支持事实随时间变化和历史查询 | 不把时间图或关系图当作新机制 | 记忆重放是否形成更好的预测和机制抽象 |
| Hindsight | 多层事实/经历/观察/mental models；原文默认可留存；混合召回；observations 证据巩固；based_on 溯源与来源失效 retraction | 不把多层记忆、原文留存、反思巩固、证据撤回、混合召回当作原创创新 | 不是泛化依赖传播，而是机制版本+识别状态+识别条件+有效域的类型化依赖重验证；再测主动干预和模拟隔离 |
| MemoryAgentBench | 多轮增量场景下测试准确检索、测试时学习、长程理解和选择性遗忘 | 不只测静态问答或单轮召回 | 增加结构迁移、反例学习、因果状态校准和证据污染任务 |

参考：
- [Generative Agents (UIST 2023)](https://research.google/pubs/generative-agents-interactive-simulacra-of-human-behavior/)
- [MemGPT](https://arxiv.org/abs/2310.08560)
- [Mem0 论文](https://arxiv.org/abs/2504.19413)；其 2026 年官方算法和分数属于厂商报告，复现时须核对托管版/开源版差异。
- [Zep temporal graph](https://arxiv.org/abs/2501.13956)
- [Hindsight (ACL 2026 demo)](https://aclanthology.org/2026.acl-demo.27/)
- [MemoryAgentBench (ICLR 2026)](https://proceedings.iclr.cc/paper_files/paper/2026/hash/fd1eff9dd295df50a41f2521942fa31d-Abstract.html)

**BM0 结论（2026-12-17 第二轮源码审计后修订）：** Hindsight 已覆盖多层记忆、mental models、反思巩固、混合召回、原文可选留存，以及基于来源 ID 的派生观察/mental model 证据撤回；Graphiti 已覆盖事实边双时间有效性和矛盾边失效；Mem0 v2.2.1 的 OSS 自动写入是 ADD-only，仍提供显式 update/delete API；Letta Code 已覆盖长期经历、可编辑记忆、技能学习和后台 reflection/dreaming。故不再把这些基础功能或“模仿人类记忆”本身视为差异化创新。AWIA 的候选差异收窄为：识别状态/识别条件约束的机制状态绑定；以区分竞争机制为目标的等预算重放；真实观察/行动/随机干预/模拟轨迹的证据类型隔离；以及带有机制版本、有效域和识别状态语义的下游重验证。均为待检验假设，不是已证实优势。详见 [外部系统审计](15-biomemory-external-system-audit.md)。

## 3. BioMemory 的对象模型契约

所有对象都必须区分来源事实、模型解释和模拟内容。以下是逻辑对象，不意味着必须一对象一张表。

### 3.1 原始经历层

**EventTrace（追加式原始事件）**
- event_id：全局唯一标识；
- source_ref：原始数据、传感器、工具执行或交互记录的可审计引用；
- observed_at / recorded_at：事件发生时间与系统记录时间；
- environment_id：环境/任务/实体范围；
- raw_payload_ref 与 payload_hash：原始载荷位置和完整性校验；
- actor / action / target：若可观测则记录；
- observation_fields：明确标记直接观测字段；
- provenance_type：sensor、tool_result、human_report、external_record 等；
- integrity_status：完整、缺失、校验失败或待核验。

EventTrace 不存放 LLM 对经历的自由改写作为唯一原始记录。原始大文件可外置，记录引用和 hash。

**Episode（情景组织对象）**
- episode_id、起止时间、环境和任务；
- 组成它的 event_id 列表及顺序；
- 初始状态、关键状态变化、动作和结果；
- 当时的预测/假设引用；
- 观察到的结果与未观测字段；
- episode 切分版本和置信度。

Episode 是对事件序列的组织，不得丢弃原始事件或把缺失片段补写成事实。

### 3.2 认知与派生层

**PredictionRecord**
- 预测内容、生成时刻、依据的机制版本；
- 预测概率/区间及不确定性；
- 预测目标与评估窗口；
- 事后结果和误差。

**InterpretationRecord**
- 对经历的解释、抽取的变量/关系；
- 解释模型/提示/算法版本；
- 支持与反对的 event_id / episode_id；
- 未知字段、歧义和置信度。

**AbstractionCandidate**
- 跨经历提出的概念、关系或规律；
- 适用条件与候选有效域；
- 支持 episode、反例 episode；
- 统计证据和独立验证状态；
- 生命周期状态：candidate、supported、stale、rejected。

**MechanismReference**
- 仅引用 AWIA Mechanism Cell 的 ID、版本和因果状态；
- 不在 BioMemory 内复制并独立确认因果机制；
- 必须保存识别条件、证据和有效域引用。

**MemoryVersion**
- 记忆对象版本、前一版本、变更差异、变更原因；
- 新证据引用、审核/验证状态；
- supersedes 关系；
- 创建者（算法/模型/人工）和生成工具版本。

### 3.3 检索与重放层

**RetrievalResult**
- 查询线索、召回对象、使用的索引和打分分项；
- 召回来源、时间范围、缺失字段；
- 置信度与冲突项；
- 明确区分直接证据、派生解释和模拟内容。

**ReplayJob**
- 重放类型：raw、contrastive、abstraction、counterfactual；
- 输入 episode 和对象版本；
- 目标假设、模型版本、预算；
- 输出及其 provenance；
- 迁移评估结果。

反事实重放永远不能写入 EventTrace/真实 Episode。它只能创建带 simulation 标记的独立对象，并引用所使用的模型、假设和输入。

## 4. 不可妥协的数据不变量

1. **来源不可丢：** 每个经历摘要、抽象和机制线索都能回溯到原始事件或明确的外部来源。
2. **原始经历追加式：** 更正通过新事件/版本表达，不静默覆盖旧记录。
3. **事实与推断分离：** 未观测字段必须保持 unknown；模型补全不能伪装成 observation。
4. **真实与模拟隔离：** 反事实、预测和生成式重建有独立类型和来源链。
5. **知识版本化：** 新证据修订旧解释时保留旧版本和差异。
6. **反例一等公民：** 抽象知识必须同时链接支持例和反例；不能只累计正例。
7. **因果门控继承：** 记忆频次、语言模型置信度和相似度都不能直接把机制状态提升为 identified。
8. **访问权重不等于证据效力：** 降低检索优先级不意味着原始证据不存在或不再可审计。
9. **租户/环境隔离：** 不同实体、环境和任务的数据不得因 embedding 相似而无条件混合。
10. **可重建索引：** 向量/图/关键词索引是访问加速结构，不是权威证据源。

## 5. 可证伪研究假设与实验

每个假设必须使用固定数据生成器、训练/测试环境隔离、独立 seeds、明确成本预算、负对照和消融。

| 假设 | 主要实验 | 主要指标 | 关键负对照 |
|---|---|---|---|
| H1 双时间尺度学习减少稳定性—可塑性冲突 | 连续任务流；插入新机制后测试旧任务和新任务 | 新任务学习速度、旧任务遗忘、抽象准确率 | 单一快速写入、单一慢速汇总 |
| H2 模式分离减少相似经历误合并 | 构造表面相似、关键条件不同的 episode 对 | 错误合并率、关键字段保真率 | 仅 embedding 相似度；去掉关键条件字段 |
| H3 模式补全可从部分线索恢复情境且不编造 | 随机遮蔽线索，要求恢复完整 episode | 已知字段准确率、未知字段误填率、来源召回率 | 纯 LLM 自由补全；关键词/向量 RAG |
| H4 差异重放改善规律学习 | 对结果相反但表面相似的经历进行对比重放 | 反例识别、适用域准确率、跨环境迁移 | 随机重放、只重放最近经历、只做摘要 |
| H5 结构重放改善未见组合泛化 | 训练环境中见过原子关系，测试新组合 | OOD 预测误差、机制选择正确率 | 无重放、只记事实、全上下文 |
| H6 版本化更新减少旧知识冲突 | 逐步改变事实/机制并回放历史时点查询 | 当前/历史查询准确率、错误覆盖率、版本追溯率 | 原地覆盖、只追加不更新 |
| H7 访问层选择性遗忘减少干扰且保留关键反例 | 长流中混入重复、过时和低频高价值事件 | 干扰率、稀有反例召回率、存储/检索成本 | 直接删除、完全不降权、仅按频次遗忘 |
| H8 模拟重放隔离可阻断证据泄漏 | 注入大量模拟反事实，测试因果识别和证据审计 | 模拟污染率、错误 identified 率、来源完整率 | 故意移除 provenance/type 门控 |

### 5.0 P1–P9 覆盖审查与任务扩展（2026-12-17）

当前生成器 v0.7.0 与 task/scorer v0.3.0 已覆盖 P1–P9：精确经历、相似经历分离、机制识别/拒绝、干预选择、环境变化有效性、模拟证据隔离、差异性重放选择、机制版本下游重验证、长序列稳定性—可塑性代理。P7 使用候选机制下 verified randomized intervention 的 Gaussian KL 期望信息增益和双臂平衡评分；P8 测试版本/依赖状态传播；P9 测试历史与早期/晚期新环境经历及非执行例外的保留。P1–P9 v0.7.0/v0.3.0 数据质量 Pilot 已通过（报告21），但这不是任何 agent 记忆性能或完整双时间尺度机制的证据。

在 G-BM0 评审前，基准必须覆盖以下三个任务族；P7–P9 已在 task/scorer v0.3.0 实现，P1–P9 数据质量 Pilot 已通过，但仍需 agent-level Pilot 与独立评审：

**P7 — Discriminative Replay Selection（差异性重放选择）**
- 输入：一组 agent-visible episode 候选、当前竞争机制/假设状态、固定重放预算 K；不暴露真实机制标签。
- 任务：在相同重放 token/episode 预算下选择最能区分竞争机制、揭示适用域边界或检验反例的经历。
- evaluator：基于隐藏生成机制计算候选集合的期望信息增益/后验熵下降与预算成本，生成 oracle ranking/utility；agent 只看到候选经历和公开假设。
- 指标：cost-normalized information gain、top-K utility、selection regret、机制判别提升、低频反例覆盖。
- 对照：随机重放、最近经历、最高新颖度、最高频率/重要性、纯向量相似度、无重放。
- 硬约束：不能把 replay selection utility 或隐藏机制写入 agent-visible 文件；模拟经历不能计作真实证据。

**P8 — Mechanism-Version Downstream Revalidation（机制版本下游重验证）**
- 输入：带版本、识别状态、识别条件和有效域的机制引用；依赖该机制的预测、计划、技能/规则；随后到来的新证据或环境变化。
- 任务：对每个下游对象分类为 unaffected、stale、invalidated 或 revalidated，并保留历史版本查询能力。
- evaluator：根据机制版本差异、依赖边、有效域交集和新证据构造隐藏期望状态。
- 指标：四类状态 macro-F1、false-unaffected rate、over-invalidation rate、stale-use rate、历史版本追溯准确率。
- 对照：普通无类型依赖图、全部失效、全部保留、只按时间戳更新。
- 硬约束：记忆不得自行把 unidentified 升级为 identified；revalidated 必须引用新证据和明确适用域。

**P9 — Dual-Timescale Consolidation and Stability–Plasticity（双时间尺度巩固）**
- 输入：长序列经历流，包含旧机制稳定任务、新机制变化、低频反例和高频干扰。
- 任务：在持续吸收新经历时保持旧任务能力，快速适应新环境，同时保留稀有反例和历史查询。
- 指标：旧任务遗忘率、新任务适应样本数、抽象准确率、稀有反例召回率、错误合并率、存储/巩固成本。
- 对照：单一快速写入、单一慢速摘要、无慢速巩固、无快速情景保留、无反例保护。
- 硬约束：抽象可版本化修订，原始经历 append-only；重构/模拟内容不回写为真实事件。

P7–P9 是 BM0 基准规格与数据对象扩展，不是 BM1 记忆引擎实现。当前 P1–P9 任务/隐藏标签/评分契约和数据质量 Pilot 已通过；下一步是 scorer calibration、外部基线 live reproduction 与 agent-level Pilot。P9 仍是长序列保留/早期适应代理任务，不等同于已实现双时间尺度记忆引擎。

### 5.1 测试分布设计

- IID：训练与测试环境同分布。
- 相似干扰：相同实体/词汇但不同关键状态或条件。
- 环境迁移：实体、参数范围或外部条件变化。
- 组合泛化：已知关系的新组合。
- 延迟结果：关键结果在较长时间后出现。
- 反例稀有：关键反例出现频率远低于普通经历。
- 记忆冲突：新证据与旧事实/旧抽象冲突。
- 模拟污染：模拟轨迹与真实轨迹表面相似。
- 遗忘干扰：高频无关信息和低频高价值信息并存。

数据划分以环境、机制和实体为单位，避免相邻窗口泄漏。随机种子和生成器配置在运行前冻结。

## 6. 基线与公平比较协议

### 6.1 必须实现的轻量基线

1. Full-context：在可容纳预算内直接提供历史上下文。
2. Keyword/BM25：关键词召回。
3. Vector RAG：单一向量召回。
4. Hybrid RAG：关键词 + 向量 + 时间/实体过滤。
5. Append-only episode store：原始经历保存 + 普通检索，不做抽象学习。
6. Summary memory：定期摘要/反思，不保留独立情景通路。
7. Dual-path ablation：BioMemory 去掉快速经历或慢速结构通路。
8. Replay ablation：BioMemory 去掉重放、随机重放或只做最近经历重放。

### 6.2 外部系统基线

按可复现性、许可和 API 可用性逐步纳入 Mem0、Zep/Graphiti、Letta、Hindsight、Generative Agents 式反思系统。不能将厂商托管版分数与本地开源版本直接视为同配置。公开成绩只作参考，不用于未经复现的排名。

### 6.3 公平性控制

- 固定同一基础模型与版本；
- 固定输入历史、输出 token、检索 token 和调用次数预算；
- 固定工具权限、温度和提示模板；
- 同一训练/验证/测试划分；
- 记录 embedding、reranker、图构建和后台巩固成本；
- 报告 P50/P95 延迟、存储量、写入成本、检索成本和总 token；
- 同时报告任务质量、事实错误、错误补全、因果状态校准和失败率；
- 对每个系统报告公开可复现部分与不可复现部分。

## 7. 基准来源与边界

- **MemoryAgentBench（ICLR 2026）**：增量多轮交互，覆盖准确检索、测试时学习、长程理解和选择性遗忘。可作为记忆能力外部基准，但不能替代 AWIA 的机制识别与反事实隔离测试。
- **LongMemEval**：多会话长期记忆与时间推理；适合检索/更新任务，不代表世界机制学习。
- **LoCoMo**：长对话记忆和多跳/时间问题；不能单独证明结构抽象能力。
- **BEAM**：用于大规模记忆检索成本和质量测试；必须核对版本、数据规模和评测配置。
- **AWIA-BM Synthetic**：自建可审计合成环境，提供真实事件、潜在机制、环境变化、干预结果和模拟轨迹标签，用于测试迁移、反例和因果状态门控。

外部基准与 AWIA 合成任务分开报告，不把不同 benchmark 的分数直接相加成单一总分。

## 8. 预注册验收原则

BM0 阶段不通过“跑分高”来验收，而通过研究规格完整性验收：

- 所有生物启发原则都映射到明确的计算假设；
- 每个假设都有主实验、负对照、消融、指标和停止条件；
- 数据对象可以区分原始事件、经历组织、预测、解释、抽象、机制引用和模拟；
- 事实/推断/模拟类型边界明确；
- 基线比较预算可执行且可审计；
- 明确记录哪些现有系统已经具备类似功能；
- 不存在将记忆相似度或频次直接升级为因果识别的路径。

BM1 的建议门槛（最终数值应在基准 pilot 后、正式实验前冻结）：
- 原始事件字段级回放准确率目标 ≥ 99.9%，且来源引用完整率 100%；
- 未知字段不得被自动填成事实；任何推断填充必须显式标记；
- 新抽象对原始 EventTrace 零覆盖；
- 任何因果状态变更必须通过 AWIA Identification & Adequacy 的独立证据门控。

这些是工程目标，不是已测结果。正式数值需考虑数据类型和测量误差，不能用不现实的百分比掩盖原始来源本身的不确定性。

## 9. BM0 阶段门 G-BM0

### 必须交付
- [x] 生物功能原则—计算假设映射初稿；
- [x] 现有系统与最近邻功能矩阵初稿；
- [x] EventTrace / Episode / Prediction / Interpretation / Abstraction / MechanismReference / MemoryVersion / ReplayJob 对象契约初稿；
- [x] 可证伪假设、基准任务、负对照和成本维度初稿；
- [x] 外部系统第一轮架构/接口与许可审计（[审计报告](15-biomemory-external-system-audit.md)）；
- [x] 固定四个外部系统的官方 release/tag 与 commit SHA（[审计报告](15-biomemory-external-system-audit.md)）；
- [x] 固定 release 的关键写入/存储/检索/失效/反思代码路径静态审计；
- [ ] Hindsight 安装运行、live API round-trip 与本地复现；
- [x] AWIA-BM Synthetic 数据生成器规格初稿与防泄漏审计设计（[基准规格](14-biological-memory-benchmark-spec.md)）；
- [x] 指标计算与统计分析计划初稿（[基准规格](14-biological-memory-benchmark-spec.md)）；
- [x] P7 差异性重放任务/标签/评分器实现（v0.7.0）；
- [x] P1–P7 v0.7.0 更新后独立 data-quality pilot（历史报告20）；
- [x] P8 机制版本下游重验证与 P9 长序列稳定性—可塑性代理任务/标签/评分器实现（v0.3.0）；
- [x] P1–P9 v0.7.0/v0.3.0 完整 data-quality pilot（报告21）；
- [ ] 外部基线可复现性/许可/运行成本审查；
- [ ] 独立审查并记录 BM0 通过/不通过决定。

### 通过条件

1. 每个核心机制都有可执行实验和失败条件。
2. 证据、推断、模拟、机制状态之间没有类型混淆。
3. 至少一个轻量基线可在本仓库复现，且外部系统对照方案可审计。
4. 数据划分与计算预算在运行前冻结。
5. 研究范围仍服务 AWIA 世界机制学习。

未通过时，只修订规格，不开始 BM1 编码。BM0 通过也不自动授权实现；BM1 需单独阶段决策。

## 10. 当前决定与下一步

**BM0 当前状态：进行中；理论映射、对象契约、基线矩阵、P1–P9 任务/评分协议和完整 development/validation 数据质量 Pilot 已完成。Hindsight adapter、可信 per-world/per-run staging、run-scoped bank namespace 与 live smoke runner 已编码；SDK contract 已通过，但最新 adapter/staging 回归仍以当前 Actions run 为准。尚未完成 Hindsight live reproduction、agent-level P1–P9 Pilot、scorer calibration 与独立 G-BM0 评审；因此 BM0 尚未冻结，G-BM0 尚未通过。**

下一步按顺序：
1. 完成 Hindsight v1.3.2 adapter/staging 全量 CI，并在隔离 per-world/per-run bank 中完成 live health、retain、exact document round-trip、raw/full recall 与 provenance smoke；
2. 固定模型、embedding/reranker、依赖 lock 与硬件预算，执行 agent-level P1–P9 development/validation Pilot 和评分器校准/方差分析；
3. 依据 Pilot 结果冻结 confirmatory 场景、seed split、指标阈值和资源预算；
4. 选择是否需要进一步安装复现 Graphiti、Mem0、Letta，完成公平基线矩阵；
5. 完成独立评审，作出 G-BM0 决策；
6. 只有 G-BM0 通过并另行批准后，才提出 BM1 最小原型设计。

ATG/GMC 仍是独立数学研究，不作为 BM0 的前置条件或记忆算法组件。
