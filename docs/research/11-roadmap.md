# AWIA 研究路线图与阶段门

版本 1.3｜更新日期：2026-12-17｜双主线 + 认知控制横向研究基线

## 总体原则

先识别问题，再证明能力；先小规模可证伪实验，再扩大模型与任务。阶段门未通过，不进入下一阶段的工程扩张。文献阅读和数学推导可以并行，但后续主张不得越过逻辑前提。

| 阶段 | 名称 | 核心交付 | 阶段门 |
|---|---|---|---|
| R0 | 问题与研究基线 | 问题总表、术语、文献矩阵、指标规范 | G0：主张可操作化且有最近邻对照 |
| R1 | 因果识别与归因边界 | 观察等价、干预语义、噪声/混杂/非线性负对照 | G1：识别条件下可恢复；不可识别时能拒绝过度断言 |
| R2 | 机制细胞核心 | 竞争机制、参数/结构/有效域分离、不确定性 | G2：相对强基线有净收益且误报受控 |
| R3 | 主动实验闭环 | 受成本/风险约束的干预选择 | G3：相同预算下优于随机策略 |
| R4 | 证据与知识有效性 | 机制版本、依赖追踪、失效与重验证 | G4：优于普通依赖图/TMS，且成本可量化 |
| R5 | 机制表达进化 EML | 新变量/算子/程序提出、验证、复用 | G5：独立任务复用收益超过搜索成本 |
| R6 | 张量网络与 ATG/GMC | 语义映射、命题/反例、成本对照 | G6：严格数学桥接成立，否则缩小/终止 GMC |
| R7 | 强基线与真实任务 | Transformer/JEPA/因果模型公平比较 | G7：至少两个任务族重复出现核心收益 |
| R8 | 规模化系统 | 多模态、长时程、规模、安全 | G8：真实任务持续有效且安全边界清楚 |



## 双主线总体布局

AWIA 从本版本起采用两条相互协作、但阶段门独立的研究主线：

| 主线 | 目标 | 与另一主线的关系 |
|---|---|---|
| **W — 世界机制学习主线（R0–R8）** | 世界表示、候选机制、因果识别、主动实验、机制修订和知识有效性 | 保持 AWIA 原始研究核心，不因记忆研究而降级或改名 |
| **BM — 生物启发记忆主线（BM0–BM5）** | 经历编码、联想检索、结构抽象、重放巩固、选择性访问和长期学习 | 为世界机制学习提供可追溯的经验基础；不能替代因果识别和机制验证 |

两条主线允许在理论和基准设计阶段并行；实现层面的深度融合必须等待各自主线通过阶段门。BM 不是一个独立聊天记忆产品，也不是完整大脑仿真项目。

**设计立场：** 借鉴生物记忆的功能原理，而不是声称复制海马体、新皮层或神经元的真实生物实现。研究目标是实现快速经历记忆与慢速结构学习的互补、情境关联、重放巩固、受控更新和适应性遗忘，并证明它们对世界理解和机制学习有可测量的帮助。

## 横向目标：自主能力生成（ACF）

从本版本起，将**自主能力生成（Autonomous Capability Formation, ACF）**列为 W 与 BM 共同服务的横向研究目标，而不是新增第三条模块线。ACF 的可证伪规格见 [自主能力生成研究框架](22-autonomous-capability-formation.md)。

ACF 要求系统从有限经验中形成可审计的方法/策略，显式记录前提与适用域，经独立验证后迁移到隐藏任务；当前提被破坏时能够拒绝、校准、修订或撤销，并在干扰后保持有效能力。它需要 W 的机制识别、主动实验和知识有效性，也需要 BM 的经历来源、重放与长期保持。

**阶段约束：** 当前只冻结 CF0 规格与任务协议，不提前实现新的 runtime 模块；不跳过 R2-C2 的时间依赖噪声诊断，也不绕过 G-BM0。CF1–CF5 的确认实验须使用独立任务、强基线、预注册阈值、成本核算和安全负对照。即使 CF0–CF5 在有限任务族通过，也只能证明对应范围内的能力形成与迁移，不等同于 AGI。


## 横向研究方向：认知注意力与控制（AC）

本版本将认知注意力与控制（Attention & Cognitive Control, AC）纳入 AWIA 总体研究框架。它不是把 Transformer Attention 改名为认知注意力，也不是新增一个未经验证的“大脑式模块”。

**技术分层：**
- 神经网络 Attention 是基础计算算子，优先复用成熟开源实现；标准 Attention/SDPA 作为正确性与兼容性基线。
- DeepSeek MLA/DSA 进入候选技术池；MLA 需要匹配的模型结构与训练权重，DSA 的索引器与稀疏选择需要训练和任务评测。
- FlashMLA 作为硬件/模型/版本严格绑定的 kernel 后端，不作为通用认知模块；目标硬件未确定前不锁定。
- AWIA 自主研究的是认知控制：目标驱动选择、刺激驱动选择、内部记忆注意、信息路由、工作记忆更新、推理预算和停止控制。

**阶段门：** AC0 先冻结任务协议、状态定义、资源预算、强基线和负对照；AC1 验证成熟注意力后端的数值/兼容/性能；AC2 验证目标与不确定性驱动路由；AC3 验证内部记忆与外部输入注意的协同；AC4 验证动态预算、停止和长时程安全控制。AC1 的算子适配成功不等于 AC2–AC4 的认知能力成立。

**当前状态：** 仅完成架构定位和候选技术选择原则；AC0 尚未通过，未锁定基础模型、硬件、MLA/DSA 或 FlashMLA 版本，未实现认知控制 runtime。

**工作边界：** 不把情绪、人格、意识或神经元级仿真列入当前核心范围；不把语言模型生成的补全内容写成真实经历；不把记忆中的相关规律直接升级为已识别因果机制。


**横向研究方向：** 在 W 与 BM 之外，增加认知注意力与控制（AC）研究方向。AC 不是第三条平行模块线，而是为 W、BM 和 ACF 提供目标选择、内部/外部信息路由、工作记忆调度和计算预算控制的横向机制。完整分层架构见 [AWIA 统一认知计算架构](23-unified-cognitive-architecture.md)。

## R0 — 研究问题冻结（当前）

建立 P-01 至 P-30 问题登记表；分别定义机制发现、因果识别、机制修订、世界模型和智能；补齐在线因果发现、因果表示学习、变化点检测、主动实验、符号回归/程序合成、TMS 和世界模型的最近邻工作。统一实验记录格式和证据等级。

## R1 — 因果识别与变化归因

顺序执行：
1. 测量噪声变化：潜在世界机制不变，只改变观测层噪声。
2. 隐藏混杂：引入未观测共同原因，模型只能看到观测变量。
3. 非线性错设：真实机制形式变化，检验线性候选集是否误判结构。
4. 环境变化与干预非依从：区分采集过程、实验执行和真实机制变化。
5. 汇总归因混淆矩阵，报告误报、漏报、未决率和校准。

G1：在可识别条件下恢复受限真值；在不可识别/隐藏混杂设置下拒绝过度因果断言；观测噪声变化不能简单触发结构修订；公开全部失败场景。

## R1-F — 因果状态保护层（新增门槛）

**阶段门结果：** R1-F 在当前合成基准的限定条件下通过。CI #90 全部通过。FCI/PAG 30/30 保留观察数据 A o-o C，do(A) 数据 30/30 删除 A-C；PAG 状态 30/30 为 partially_identified，BIC-only 状态 30/30 为 unidentified。有效 do(B) 正对照在 P(do(B))=0.5/1.0 时 30/30 标记 identified；观察等价时 30/30 标记 partially_identified。非线性二次参考明确拒绝线性函数族后，30/30 标记 model_misspecified。

**重要边界：** 这些状态由显式传入的诊断和实验假设触发；状态层本身不从原始数据自动发现隐藏变量或函数族错设。R1-F 通过的是“证据门控语义和受控对照”，不是一般因果发现能力。进入 R2-A，下一任务是把这些诊断证据结构化地纳入机制细胞。

R1-E 统一矩阵显示 G1 不通过：当前模型在隐藏混杂下 30/30 次错误选择直接父变量，在非线性机制错设下 20% 错误选 A 且平均切换 14.27 次。进入 R2 前必须先完成最小补救：将预测拟合与因果识别状态分离；支持 partially_identified、unidentified、model_misspecified；父集与函数族分别建模；比较 FCI/PAG；重新运行整个 R1 矩阵。通过条件见 [R1 统一矩阵报告](../experiments/18-r1-attribution-matrix.md)。

**R1-F 已通过限定条件门槛；允许进入 R2-A 数据结构与规格实现。**

## R2 — 机制细胞核心

**R2-A 状态：** 机制候选、预测评分、证据引用和因果状态分离的数据结构已实现；本轮补齐对象不变量、证据引用完整性、候选目标一致性和评分可比性测试。首次 CI #91 已通过。

**R2-B 状态：** 首轮受限基准显示非线性变化下 latent MSE 从 85.7624 降到 6.5385，30/30 最终保留 B 并选择 quadratic；真实结构变化下 30/30 找到 A；观察等价下 30/30 保留父集未决。函数族抖动仍存在。

**R2-B1 状态：** CI #99 的 delta∈{2,4,8} 敏感性分析显示，delta=2 保留最多函数族识别；放宽至 8 虽将修订次数降为 0，却令变化前和结构变化后的 linear consensus 率均为 0。保留 delta=2。

**R2-B2 状态：** CI #103 已完成 20-seed paired persistence sweep。patience=5 将真实结构变化下 confirmed 函数族修订从 2.40 降至 1.40，父集确认延迟只增加 4 个样本；patience=10 降至 1.10，但延迟增加 9 个样本。非线性变化场景下 patience=5 仅从 1.70 降至 1.55，未根治抖动。当前暂用 patience=5，R2-B2 部分支持。下一阶段进入 R2-C：自动模型适配性/错设诊断。

把当前两个已知父变量的 BIC 比较器升级为显式候选集合。分别表示父集、函数族、参数、噪声、环境条件和有效域；引入候选后验/置信度、证据来源和未决状态。比较参数-only、变化点检测、贝叶斯模型选择、适用条件下的 CD-NOD 类方法和 oracle 上界。计入搜索成本。

G2：结构变化下有可复现净收益；参数漂移、噪声、混杂和错设不引发不可接受误报；不确定性校准合格。

## R3 — 主动实验闭环

把候选机制差异转化为可执行实验；联合估算信息增益、成本、风险和可达性；比较随机干预、贪心信息增益、贝叶斯实验设计和适用的主动因果发现基线；处理干预失败与非依从；允许系统报告没有可区分的安全实验。

G3：相同预算下识别质量或样本效率稳定优于随机策略，且不泄漏真值、不忽略风险。

## R4 — 证据账本与下游有效性

保存机制版本、数据来源、环境、时间、实验设计、估计和反证；追踪预测/计划/结论依赖；变化时分类 unaffected、stale、invalidated、revalidated；与普通依赖图、增量计算和 TMS 对照。

G4：降低 stale claim rate；失效精度/召回和误失效率可量化；重算成本低于全量重算；不把 TMS 既有能力包装成原创。

## R5 — 机制表达空间进化 EML

研究何时现有变量/函数族不足；提出新变量、算子、机制程序和组合规则；以复杂度惩罚/MDL 控制搜索；通过独立环境、干预和组合任务验证。

G5：新表达可跨独立任务复用，收益超过搜索、验证、存储和执行成本；具备拒绝与回滚机制。

## R6 — 张量网络与 ATG/GMC

1. 定义三变量最小因果机制张量化示例，明确状态索引、机制张量、噪声和干预算子。
2. 区分因果图、计算图、张量网络图和物理布局图。
3. 构造反例证明共享索引不等于因果边。
4. 明确 ATG 有限维索引、共享索引集合、张量限制、误差和布局假设。
5. 证明或否定几何成本与表示/通信成本的联系。
6. 比较高阶张量、低阶 wire 分解、混合网络的误差、秩、FLOPs、内存、通信和更新成本。
7. 分析连续变量离散化误差。

G6：得到可审查命题及证明，或明确反例/不适用结论。若 ATG 假设不适用，缩小或终止 GMC，不为保留名称而牵强解释。

## R7 — 强基线与真实任务

统一观测、行动、数据量、计算预算和训练信息，对比 Transformer 世界模型、JEPA 类模型、非平稳因果模型、贝叶斯机制模型和主动实验基线。选择至少一个有可审计真值或可重复干预的真实任务；做跨环境、跨实体、组合泛化、长期变化和模块消融。

G7：至少两个任务族重复出现核心收益；公平预算、统计不确定性和成本完整披露。

## R8 — 规模化与系统验证

多模态感知、对象/状态发现、长时程交互、变量和候选规模扩展、安全故障注入、与基础模型协作/替代边界。G8：规模曲线可预测，真实任务持续成立，安全失败可控，具备独立复现实证。

## BM — 生物启发记忆研究线（并行主线）

BM0 研究规格见 [BM0 研究设计](13-biological-memory-bm0-design.md)，合成基准见 [AWIA-BM Synthetic 规格](14-biological-memory-benchmark-spec.md)，外部系统审计见 [竞品架构与代码审计](15-biomemory-external-system-audit.md)，可行性实验方案见 [Pilot 计划](16-biomemory-pilot-plan.md)。Hindsight 已覆盖多层记忆、原文可选留存、基于来源 ID 的派生知识 retraction、mental models、反思巩固和混合召回；Graphiti 已覆盖事实边双时间有效性与矛盾边失效；Mem0 v2.2.1 OSS 自动写入为 ADD-only 并具备独立 update/delete API；Letta Code 已覆盖长期经历、技能学习和后台 reflection/dreaming。BM 差异假设已收窄为识别状态约束的机制绑定、等预算区分性重放、证据来源类型隔离、机制版本/有效域语义的下游重验证和主动实验反馈。

| 阶段 | 名称 | 核心交付 | 阶段门 |
|---|---|---|---|
| BM0 | 原理、对象模型与基准冻结 | 生物功能原则映射、记忆对象、先前工作矩阵、评测协议 | G-BM0：每项设计原则都有可测假设、负对照和停止条件 |
| BM1 | 经历编码与双时间尺度记忆 | 不可变经历记录、工作记忆、快速情景记忆、渐进结构记忆 | G-BM1：经历可精确追溯，抽象不会覆盖原始经历 |
| BM2 | 联想索引与情境重建 | 模式分离、模式补全、多索引召回和来源标注 | G-BM2：减少相似经历混淆，补全不编造事实 |
| BM3 | 重放、巩固与受控更新 | 原始/对比/抽象/模拟重放、版本化知识、选择性访问 | G-BM3：改善泛化且不造成不可接受的灾难性遗忘或证据污染 |
| BM4 | 记忆能力基准与强基线比较 | 长程任务集、消融、成本和失败分析 | G-BM4：同模型、同预算下有可复现的净收益 |
| BM5 | 与 AWIA 世界机制学习融合 | 记忆到候选机制、实验选择、机制修订和下游有效性的闭环 | G-BM5：提升机制学习/迁移效率，且不增加虚假因果断言 |

**BM 与 R 阶段的关系：**
1. BM0 的理论、文献和测试规范工作可与 R2-C2 的结果复核并行；在 BM0 通过前不启动记忆模块实现。
2. BM1–BM4 可在 R 主线继续推进时独立验证，但必须使用相同且可审计的模型、数据和计算预算。
3. BM5 才允许将记忆正式接入 Mechanism Cell、Active Experiment、Revision & Evidence Ledger 和 Knowledge Validity。
4. 记忆可以生成候选、提供上下文和推荐重放对象；它不能单独把相关性变成因果性，也不能绕过 identified / partially_identified / unidentified / model_misspecified 状态门控。
5. 如果 BM 的单项能力不优于简单 RAG、时间图、现有记忆系统或全上下文基线，保留有效的工程组件，但不宣称生物启发机制带来架构优势。

**当前状态：** BM 是已批准纳入路线图的研究方向。BM0 理论/对象模型、合成基准、第一轮外部系统审计和 Pilot 计划初稿已形成；G-BM0 尚未通过。四个外部系统的官方 release/tag 与 commit SHA 已固定（Hindsight v1.3.2、Mem0 Python v2.2.1、Graphiti v1.0.0、Letta Code v0.34.103），第二轮已追踪其关键写入/存储/检索/失效或反思路径，详见 [第二轮源码审计](15-biomemory-external-system-audit.md)；尚未完成安装运行、端到端行为复现和公平比较。没有记忆模块实现或实验优势声明。BM0 规格与 pilot 可继续，BM1 实现必须等待 G-BM0 评审和单独阶段决策。


## 统一实验质量门

所有实验必须使用随机/隐藏变化点；训练测试环境隔离；多个独立 seeds 和不确定区间；明确观察与干预数据；生成器真值不得泄漏；同时报告预测、机制识别、校准、成本和拒绝率；包含正对照、负对照、消融和失败案例；代码、配置和结果绑定 commit。概念性基线不得伪装成忠实复现。

## 近期执行队列

**现有主线状态：** R2-C2 的 AR(1) 专项复核已按修正后的比较设计重新运行。修正代码提交 `c89bbf8` 的专项 workflow 成功（53 项测试通过）；完整测试 workflow #131 也已成功完成，包括 multi-probe adequacy audit。新实验报告已记录在 `37-r2c2-temporal-noise-audit.md`。当前 BioMemory 数据生成器 v0.7.0、P1–P7 task/scorer、双层证据资格、数据分区、生成 CLI、评分 CLI 和 Hindsight P0 本地预检方案已写入仓库。P1–P7 最新代码的全量 pytest/专项 CI 仍以最新 Actions run 为准；历史 run 不得冒充当前 HEAD 的验证。新报告已记录在 [R2-C2 时间相关噪声审计](../experiments/37-r2c2-temporal-noise-audit.md)。修正后各 bootstrap 方法使用完全相同的 seed cohort，状态比例以实际执行探针的 seed 为分母。MBB 对点估计没有影响；区间宽度方向不一致，部分场景反而缩窄，故不宣称 MBB 改善了校准，也不升级为默认 bootstrap。AR(1) 动态尺度过程揭示静态当前值尺度模型可能错设，时间依赖子问题仍未通过可靠性门槛。

**BM0 全量 CI 完成与 Pilot 执行（2026-12-17）：** 最新代码 `439a88f0` 及后续文档提交触发的 runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 均已成功完成完整 `pytest -q` 和全部专项审计（机制族持久性、候选族覆盖/错设、多探针模型适配性均通过）。因此 BM0 schema/任务/机制专项的 CI 阻塞已解除。随后新增开发/验证数据质量 Pilot workflow `49999984566` 已通过；只使用 train seeds 12000–12009 与 validation seeds 112000–112004，每 world 200 episodes，confirmatory/stress 为空，且 evaluator-only 数据不上传。此 Pilot 只验证数据集和任务生成，不验证任何 agent 记忆能力。source/config 与 agent-visible hashes 已记录在 `19-biomemory-dev-validation-pilot-report.md`。

**BM0 第二轮 schema/完整性补强（2026-12-17）：** 在 a7706fac / f80b733 的字段 allowlist 基础上，新增事件 UUID/时间戳/数值/事件顺序/episode 完整性检查，Task 顶层 schema、递归嵌套泄漏、task_family/task_type 一致性检查，并将实际生成 JSONL 数据文件 SHA-256 写入 evaluator-only manifest；事件流校验还要求一个数据包只能包含一个 world_id。相关提交：事件与数据哈希 ab843715、修正时间戳模式 3c840f90；Task validator 8342e73c、任务族名称对齐 a6063e12；新增测试 ea3f0e5d、76fc4d6d。上述代码的全量 CI 已由 runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 完整验证通过；每个 run 均通过 pytest 与所有机制族专项审计。最新全量 CI runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 均已完成并成功，包含 mechanism-family persistence sweep、candidate-family coverage/misspecification audit 和 multi-probe model adequacy audit。后续加入的 P1–P6 v0.6.0 数据质量 Pilot workflow `49999984566` 已通过；P1–P7 v0.7.0 数据质量 Pilot workflow `50002791041` 也已通过：10 train/development + 5 validation worlds，每 world 200 episodes，P1–P7 每 world 全覆盖，confirmatory/stress 未生成；source/config 与 agent-visible file hashes 已记录在 `20-biomemory-p1-p7-dev-validation-report.md`。

**BM0 数据隔离补强（2026-12-17）：** 已将 agent-visible validator 从 evaluator-key denylist 收紧为事件顶层字段、事件类型/来源类型对应关系及 payload allowlist，并新增未知 oracle alias 注入测试。代码提交 `a7706fac`，测试提交 `f80b733`，规格提交 `2d97ef2`。这些 schema/完整性补强已由全量 Actions runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 的 pytest 与专项审计验证通过。

**认知注意力/控制（AC）新增队列：** 先完成 AC0 研究协议与开源后端适配审计；确认实际模型调用方式和目标硬件后，再选择 SDPA、FlashAttention、MLA/DSA 或专用 kernel。不得为追逐 DeepSeek 技术名词而提前改写 AWIA 核心模型。

**路线图更新后的研究顺序：**

1. **R2-C2 复核：** 已完成。下一步不继续盲调 block length，转向残差自相关诊断、AR(1) 误差显式建模/预白化与动态条件方差探针；先做覆盖率校准与误报/未决评估，再决定 R2-D 强基线比较时机。
2. **BM0 研究设计与任务/评分原型：** 四个固定 release 的第二轮源码审计已完成；事件生成器 v0.7.0、P1–P7 结构化 task/query、隔离 evaluator labels、分项 scorer、生成/评分 CLI 已提交并接入 JSONL 数据集。P3 证据引用接受满足每臂至少 5 个的有效子集并分别记录 precision/recall；P4 要求明确 post-action manipulation check，assignment-only 计划计入硬错误。全量 CI 已通过，历史 P1–P6 数据生成质量 Pilot 已通过。P7 差异性重放任务已进入 generator/task/scorer v0.7.0，采用 Gaussian KL 期望信息增益和双干预臂平衡评分；P1–P7 data-quality Pilot 已通过。P8 下游机制版本重验证与 P9 长序列稳定性—可塑性代理任务已在 task/scorer v0.3.0 实现；完整 P1–P9 data-quality Pilot workflow `50004373033` 已通过，报告见 `21-biomemory-p1-p9-dev-validation-report.md`。P9 仍不代表双时间尺度记忆引擎已实现。并行完成 Hindsight adapter/staging 最新 CI，再做 live integration。P1–P7 Pilot 哈希已记录，但完整 BM0 基准尚未冻结；Confirmatory seeds 保持封存。
3. **Hindsight P0 外部基线：** v1.3.2 的安装预检与字段级 adapter 设计已完成静态审查，详见 [基线可复现性计划](17-biomemory-baseline-reproducibility.md) 和 [adapter 设计](18-hindsight-p132-adapter-design.md)。确定采用一个 world 一个 bank、一条 event 一个稳定 document_id；metadata 保留 agent-visible provenance；P1 exact document retrieval 与 P2–P6 memory recall 分开测量。最近完成 observation_scopes=shared / Recall tags_match 交互的 v1.3.2 源码复核：raw-fact-only 用 all_strict；含 shared observations 的 full recall 必须用 all 并完整校验 source_fact_ids，不能误用 all_strict 将 observations 漏掉。Hindsight adapter 已扩展至 `src/awia/hindsight_adapter.py`，包括单 world bank、一 event 一 document、agent-visible metadata/tags、shared observation scope、raw/full recall 分流、source-fact provenance 校验、candidate-only causal chain、world bank 创建与 exact Documents API 回读。可信 staging boundary 位于 `src/awia/biomemory_staging.py`，CLI 为 `examples/stage_biomemory_agent_visible.py`，live smoke runner 为 `examples/run_hindsight_live_smoke.py`；staging 只输出单一 world 的 events/tasks 与安全哈希清单，不泄露 split 身份或 evaluator hashes；split 含多个 world 时必须显式指定 world_id，否则 fail closed。Hindsight SDK `hindsight-client==1.3.2` 的基础 async API 合约已通过，完整签名检查与最新 adapter/staging/provenance 回归仍在 CI 队列。Hindsight 服务尚未启动；CI 通过后按 `17-biomemory-baseline-reproducibility.md` 的隔离流程运行 live smoke。
4. **BM1–BM4：** 仅在 BM0 阶段门通过并明确实施授权后，逐项验证经历编码、联想检索、重放巩固和记忆基准；不与 R2/R3 的因果识别任务混用指标。
5. **R3/R4/R5：** 继续主动实验、证据账本/知识有效性和机制表达进化；在 BM5 通过前，记忆仅作为外部研究原型或实验输入，不改变核心机制语义。
6. **R6 ATG/GMC：** 继续独立数学桥接，不预设它适用于记忆架构。
7. **R7/R8：** 只有前述阶段有稳定证据后，才开展跨任务强基线、大规模与真实环境融合验证。

所有阶段均服从各自的阶段门；新增 BM 研究线不构成跳过 R2 因果诊断的理由。

## 停止/回退规则

R1 不能区分混杂或测量噪声时，先修订识别逻辑，不堆更大模型。R2 无净收益时，停止扩张机制细胞并重审假设。R3 收益被成本/风险抵消时，不宣称主动实验优势。R4 不优于 TMS/依赖图时，保留工程能力但不宣称原创。R5 无独立复用则停止开放式扩展。R6 无严格桥接则不把 GMC 作为核心。R7 无公平稳定优势则不宣称超越 Transformer/JEPA。


## BM 专项停止/回退规则

- BM0 无法把生物启发原则转成可操作、可证伪的计算假设时，停止架构扩张，保留文献综述即可。
- BM1 若经历记录与抽象知识无法隔离，或来源无法追溯，不进入联想检索。
- BM2 若模式补全产生不可控的虚构细节，或相似经历混淆未优于简单检索基线，回退对象模型和索引设计。
- BM3 若重放只改善训练内回忆、不改善独立任务迁移，或造成证据污染/灾难性遗忘，停止该重放策略。
- BM4 若优势在相同预算、不同随机种子或消融后消失，不宣称架构优势。
- BM5 若记忆融合提高了预测表现，却降低因果状态校准或增加错误因果断言，不允许并入 AWIA 核心运行时。
