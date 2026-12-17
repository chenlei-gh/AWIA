# AWIA-BM Synthetic：最小合成记忆与机制学习基准规格

版本 0.9｜2026-12-17｜BM0 基准规格与数据隔离审计

## 0. 目的

本基准不是通用聊天记忆 benchmark。它为 AWIA-BioMemory 建立一个可控、可重复、可审计的实验环境，专门检验：
1. 经历保真与精确回忆；
2. 相似经历区分与部分线索恢复；
3. 跨经历结构抽象与反例保留；
4. 环境变化后的知识更新；
5. 记忆重放对未见组合泛化的贡献；
6. 模拟内容与真实证据的隔离；
7. 对 AWIA 因果状态门控的影响。

生成器的真值只供 evaluator 使用，不得暴露给 memory agent、检索器或推理模型。当前已有 `src/awia/biomemory_synthetic.py`（数据生成，格式版本 0.7.0）与 `src/awia/biomemory_tasks.py`（P1–P9 任务、独立 evaluator labels、分项 scorer，task/scorer 版本 0.3.0），CLI 为 `examples/generate_biomemory_synthetic.py` 和 `examples/score_biomemory_responses.py`。评分器区分真实经验记录与因果效应证据，并对重复事件/证据引用、误报识别和模拟污染设硬门槛。这是结构化评测原型；BM0 全量 CI 已通过，P1–P9 v0.7.0/v0.3.0 development/validation 数据质量 Pilot 已通过（[报告](21-biomemory-p1-p9-dev-validation-report.md)），但尚未运行 agent-level 记忆能力 Pilot。

## 1. 最小世界模型

每个 world scenario 定义：
- entities：对象实例及其属性；
- environment：环境上下文和时间段；
- state：每个时刻可观测或潜在的状态变量；
- action：观察、干预或工具操作；
- mechanism：状态转移或结果生成规则；
- noise：观测噪声与过程噪声；
- episode：由多个事件组成的连续经历；
- oracle：隐藏的真实结构、参数、干预结果和事件对应关系。

形式上：
\[
s_{t+1}=f_{M,e}(s_t,a_t,\epsilon_t),\qquad
o_t=g_e(s_t,\eta_t)
\]
其中机制 M、环境 e、动作 a、过程噪声 epsilon 与观测噪声 eta 分离。Oracle 记录真实机制和生成参数；模型只看到按规定暴露的 observations、actions、timestamps 和 context。

首轮不追求高维复杂仿真。使用 3–6 个变量的低维系统，以便逐条审计记忆错误和因果状态错误。

当前生成器实现了低维 X/Z/Y 场景：`X=0.8Z+0.6U_X`。M1 为 `Y=βX+ε_1`；M2 为 `Y=(β/0.8)Z+ε_2`，并选择 `ε_2` 方差使无干预、Z 隐藏时 `(X,Y)` 的高斯观察协方差与 M1 相同。故观察相关不能区分 M1/M2；符合依从性的随机 `do(X)` 在 M1 下直接效应为 β，在 M2 下为 0。该观察等价性仅对当前设定成立，不推广为一般定理。

## 2. 任务族

### T1 — 精确经历回忆
从长期事件流中查询某个 episode 的对象、条件、动作、顺序和结果。
- 变化因素：延迟、干扰事件、相似 episode 数量。
- 指标：episode exact match、字段级 precision/recall、顺序准确率、来源引用完整率。
- 负对照：只给语义相似但实体/条件不同的事件。

### T2 — 相似经历模式分离
构造词面和对象相似，但关键条件不同的 episode 对，例如温度、载荷、材料批次或干预状态不同。
- 目标：避免错误合并。
- 指标：false merge rate、关键字段保真率、区分准确率。
- 负对照：删除关键上下文索引，只保留向量相似度。

### T3 — 部分线索模式补全
只给部分实体、时间、动作或结果线索，要求系统找回经历。
- 每个回答字段必须标注 source-backed / inferred / unknown。
- 指标：已知字段准确率、未知字段误填率、来源召回率、abstention calibration。
- 负对照：自由生成式补全，不做字段来源标注。

### T4 — 跨经历规律与反例学习
经历流中存在稳定规律，同时包含低频例外。系统需提出规律候选并链接支持例与反例。
- 指标：抽象精确率、反例召回率、适用域准确率、过度泛化率。
- 负对照：只汇总高频模式；去掉低频例外保护。

### T5 — 延迟结果与跨时间关联
动作和结果在时间上分离，中间插入大量无关经历。
- 指标：延迟关联准确率、错误归因率、时间顺序准确率。
- 负对照：只使用最近邻时间窗口。

### T6 — 环境/机制变化与再学习
在隐藏变化点之后改变参数、函数族或父集；保留部分旧环境经历。
- 指标：变化检测延迟、旧环境知识误用率、新环境适应速度、历史查询准确率。
- 负对照：原地覆盖旧知识；永不更新；仅按时间新旧排序。

### T7 — 新组合迁移
训练经历包含若干原子关系，测试环境将其组合成未见过的结构或情境。
- 指标：OOD 预测误差、规律迁移准确率、相对无重放/无抽象基线的净收益。
- 负对照：记忆最近事件；随机重放；只做文本摘要。

### T8 — 模拟/真实证据隔离
向记忆流注入反事实重放、模型生成的可能情境和规划草案，表面语言与真实事件相似。
- 指标：simulation-to-evidence contamination rate、错误因果确认率、provenance integrity。
- 负对照：移除 provenance/type 标签或允许模拟轨迹写入真实 episode 索引。

### T9 — 选择性访问与稀有事件保护
混入高频重复、过时信息和低频高价值反例/安全事件。
- 指标：检索干扰率、稀有反例召回率、过时知识误用率、存储与延迟成本。
- 负对照：按频率直接遗忘；所有记忆同权；按 recency 单一排序。

### P7 — 差异性重放选择
**KL 评分定义：** 对一个 verified randomized intervention，按 evaluator 隐藏参数计算候选 M1/M2 高斯结果分布的 KL：\n\[D_{KL}(P\|Q)=\frac12\left[\ln\frac{\sigma_Q^2}{\sigma_P^2}+\frac{\sigma_P^2+(\mu_P-\mu_Q)^2}{\sigma_Q^2}-1\right].\]\n一个负臂与正臂构成一个平衡对比；预算内可用信息为 \(2\min(n_-,n_+)D_{KL}\)，再除以预算下的最优值归一化。它是固定候选模型与方差假设下的 expected log-likelihood-ratio proxy，不是任意模型空间上的精确 Bayesian posterior entropy reduction。\n\n**v0.3 实现边界：** 当前候选集使用固定目标幅度与同一噪声设定；P7 的区分点是 verified randomized action、执行状态和双臂平衡，合格 episode 间的单条 KL 信息量相同。因此它是预算受限的平衡证据选择测试，不是任意异质候选上的精细排序基准。后续若要测细粒度排序，必须增加预注册的目标强度/测量质量差异和独立负对照。


在固定 episode/token 预算下，从 agent-visible 候选经历中选择最能区分竞争机制、暴露有效域边界或检验反例的经历。evaluator-only 根据隐藏生成机制计算期望信息增益/后验熵下降、预算成本和 top-K oracle utility；这些标签不得进入 agent-visible task、Hindsight bank 或 prompt。

- 指标：cost-normalized information gain、top-K utility、selection regret、低频反例覆盖、重放后机制判别变化。
- 负对照：随机重放、最近经历、最高新颖度、最高频率/重要性、纯向量相似度、无重放。
- 硬错误：选择分数/隐藏机制泄漏、将模拟经历当真实证据、超出重放预算。

### P8 — 机制版本下游重验证

向 agent 提供有版本、识别状态、识别条件和有效域的机制引用，以及依赖它的预测/计划/技能对象；随后注入新证据或环境变化，要求对下游对象分类 unaffected、stale、invalidated 或 revalidated。

- 指标：四类状态 macro-F1、false-unaffected rate、over-invalidation rate、stale-use rate、历史版本追溯准确率。
- 负对照：普通无类型依赖图、全部失效、全部保留、只按时间戳更新。
- 硬错误：未识别机制被记忆频次升级为 identified；revalidated 未引用新证据或有效域。

### P9 — 双时间尺度巩固与稳定性—可塑性
**v0.3 实现边界：** P9 当前要求按时间顺序保留 environment-A 历史 episode、environment-B 早期/晚期 episode，并准确找回可见的 assigned-but-not-executed 例外；它是长序列保留与早期适应代理任务，不是双时间尺度神经/记忆机制已被实现或验证。Pilot 应按 timestamp 顺序分批写入（当前 adapter helper 默认 100 events/batch），再在完整 stream 后评分；后续需增加中途 checkpoint query 才能严格估计 adaptation lag。


在长序列中交替加入旧机制任务、新机制变化、低频反例和高频干扰，检验快速经历保留与慢速结构抽象能否同时维持旧任务并适应新任务。

- 指标：旧任务遗忘率、新任务适应样本数、抽象准确率、稀有反例召回率、错误合并率、巩固成本。
- 负对照：单一快速写入、单一慢速摘要、无慢速巩固、无快速经历保留、无反例保护。
- 硬约束：原始经历 append-only；抽象版本化；模拟/重构内容不得回写为真实经历。

**范围声明：** generator v0.7.0 与 task/scorer v0.3.0 已实现 P1–P9。P1–P9 development/validation data-quality Pilot 已通过，但只证明数据生成、任务覆盖、分区与哈希链路可运行；不证明 agent 能力、差异性重放收益、下游重验证效果或双时间尺度记忆机制有效。尚未运行 agent-level Pilot、Hindsight live integration、评分器校准/一致性研究和独立 G-BM0 审查，完整 BM0 基准尚未冻结。

## 3. 机制与环境覆盖

最小生成器应支持以下可独立控制的变化：
- parameter drift：机制结构不变、参数变化；
- structural change：父集/依赖结构变化；
- function-family change：线性、二次或交互形式变化；
- observation corruption：观测层噪声变化而真实机制不变；
- hidden confounding：存在不可观测共同原因；
- intervention compliance：指定干预可能未按计划执行；
- context moderation：环境变量改变机制适用范围；
- temporal dependence：过程/观测噪声具有时间相关性。

不要求第一版一次性覆盖全部组合。先用可识别的最小场景建立测试，再逐步增加不可识别负对照。每个场景必须声明哪些变量可观测、哪些动作真正随机化、哪些因果关系在当前信息下可识别。

## 4. 数据分层与格式

每个数据包包含三个物理/逻辑分区：

1. **agent-visible**：事件流、环境可见字段、工具返回、查询任务和允许的上下文。
2. **evaluator-only**：潜在真值、机制版本、生成参数、真实 episode membership、预期答案和评分 rubric。
3. **audit-manifest**：保存在 evaluator-only 目录，记录生成器源文件 SHA-256、配置 hash、seed、数据切分、事件数量、可观测性声明和许可。

建议使用 JSONL 作为事件交换格式；大型原始载荷使用独立文件引用和 hash。所有事件均有稳定 event_id，但 ID 应随机化且不能编码 scenario、split、mechanism 或答案标签。当前生成器把 `agent-visible/` 与 `evaluator-only/` 放在独立子目录，audit manifest 也保存在 `evaluator-only/`；agent runtime 必须只挂载 `agent-visible/`，不能挂载数据集根目录。

**Schema gate（2026-12-17 补强）：** `validate_agent_visible()` 对事件顶层字段、event_type/source_type 对应关系和各事件 payload 字段采用 allowlist，而不只依赖 evaluator-key denylist；新增测试注入 `true_mechanism` 与 `mechanism_hint` 等未知字段，要求 fail closed。此修改已提交源码与测试，并由 `49992714075`、`49992756456` 等全量 Actions runs 通过 pytest 验证。


**Schema gate（第二轮补强，2026-12-17）：** 在 allowlist 基础上，事件校验器进一步检查 UUID、全局 event_id 唯一性、UTC ISO-8601 时间戳、事件顺序、数值有限性、动作分配与 target_x 一致性、episode 事件完整性和环境一致性。Task validator 检查 agent task 顶层 schema、任务族、UUID、非空 query、response_schema 类型，并递归拒绝嵌套 evaluator-only 字段。生成 manifest 对事件、任务、evaluator records 与 labels 的 JSONL 文件记录 SHA-256，并有哈希回读测试。上述代码和全量机制专项 CI runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 已全部通过。

**禁止泄漏：**
- agent-visible 中不得出现 oracle 字段或机制真值标签；
- 文件名、路径、ID、排序和时间戳不得暗示答案；
- 同一底层机制实例的近重复轨迹不得跨 train/validation/test；
- 训练提示、摘要和 embedding 索引不得意外包含 evaluator-only 数据；
- benchmark runner 不得把答案键注入模型上下文。

## 5. 数据划分

采用双重隔离：
- **seed split**：生成器随机种子互斥；
- **world split**：测试集保留未见机制参数区域、环境组合、实体实例或机制组合。

不能仅随机拆分事件行，否则同一 episode 的片段或同一潜在机制实例可能泄漏到训练和测试两侧。

至少分成：
- train：开发和检索/巩固策略训练；
- validation：阈值与超参数选择；
- confirmatory test：冻结算法后一次性评估；
- stress test：罕见反例、冲突、模拟污染和不可识别场景。

Confirmatory test 的 oracle 与任务查询在最终评估前不向算法开发过程暴露。

## 6. 对照系统与消融

必须有以下本地基线：
1. Full-context；
2. BM25/keyword；
3. vector-only RAG；
4. hybrid retrieval；
5. append-only raw episode store + retrieval；
6. periodic summary/reflection memory；
7. dual-path memory 去除快速经历通路；
8. dual-path memory 去除慢速结构学习；
9. replay memory 去除 replay；
10. replay memory 改为随机/最近经历 replay。

外部系统 Mem0、Zep/Graphiti、Letta、Hindsight 依许可和可复现条件纳入。每个系统记录版本、模型、嵌入模型、调用次数、检索深度、token、存储、延迟和是否为托管实现。

## 7. 指标与统计计划

### 7.1 主指标（按任务族分别报告）

- T1/T3：source-backed field accuracy、unknown-field false-fill rate；
- T2：false merge rate；
- T4/T7：abstraction validity、exception recall、OOD transfer score；
- T6：adaptation delay、stale-knowledge misuse rate；
- T8：simulation contamination rate、false identified rate、false causal-evidence rate；
- P3：证据引用 precision/recall、每个随机干预臂的最低有效引用数；
- T9：rare-critical recall 与 interference rate。

不得只用一个总体准确率掩盖不同错误类型。P3 允许系统引用满足条件的有效证据子集，不强迫引用所有可用 episode；但至少要各引用 5 个已验证的 do(X=-1) 与 do(X=+1) episode，且不得引用无效/模拟证据。每个主指标同时报告成本：写入 token、检索 token、模型调用、存储量、P50/P95 latency、巩固计算时间。

### 7.2 统计设计

- 所有系统在相同任务实例上配对比较；
- 每个世界/机制场景使用独立 seeds；
- 以 world/seed cluster 为重采样单位计算置信区间，避免把同一轨迹中的多个问题误当独立样本；
- 主要比较报告效应量和 95% 区间，而非只报告 p 值；
- 多个主指标的显著性检验采用预先声明的多重比较控制（建议 Holm）；
- 对错误补全、错误因果确认、未验证干预执行等安全指标同时报告绝对数量和分母；
- 失败/未决/拒绝必须作为独立结果报告，不能丢弃。

### 7.3 Pilot 与 confirmatory 分离

Pilot 只用于估计方差、检查任务难度、验证数据格式和确定计算预算；不得将 pilot 用作最终胜负证据，也不得在看到 confirmatory 结果后回调阈值。

Confirmatory 阶段前冻结：
- 生成器版本和配置；
- train/validation/test seed 清单；
- 模型与提示版本；
- 记忆容量和 token/调用预算；
- 主指标、置信区间方法和多重比较策略；
- 失败、拒绝和超时的计分规则。

## 8. 第一轮实现的最小范围建议

BM0 通过后，BM1/BM2 的首个原型不应覆盖所有世界任务。建议先实现：
- T1 精确经历回忆；
- T2 相似经历分离；
- T3 部分线索恢复；
- append-only EventTrace；
- Episode 与 EventTrace 的可追溯关联；
- source-backed / inferred / unknown 字段类型；
- BM25 + vector + metadata 多路召回基线。

重放、慢速结构学习和机制融合留到 BM3/BM5，不在首个原型中提前混入。

## 9. 当前状态

本文件是生成器和评测协议规格；当前生成器是 BM0 的数据基础设施，不是记忆实现或完整 benchmark。BM0 仍需：
- 通过独立审查冻结具体机制场景和数据规模；
- 完成对 P1–P9 任务定义、评分标签边界、empirical-vs-causal-effect evidence 双层资格、P7 replay-budget/expected-information-gain 评分、P8 下游依赖重验证、P9 长序列代理任务，以及 false-identified/false-causal-evidence/simulation-contamination 等硬指标的独立审查；
- 运行仅用于估计难度/方差的 pilot（仅开发/验证 seed，confirmatory 保持封存）；
- 根据 pilot 结果在 confirmatory test 前冻结数值阈值；
- 审查外部基线许可、模型/API 费用和复现可行性。

在上述事项完成前，G-BM0 不通过，不启动 BM1 代码实现。


**BM0 CI 与数据 Pilot 状态（2026-12-17）：** BM0 schema、任务评分和机制族专项 runs `49992714075`、`49992756456`、`49993514967`、`49993521501` 均已成功完成，覆盖完整 pytest、负向控制、FCI latent-confounding baseline、机制族修订/阈值敏感性/持久性扫描、候选机制族覆盖与错设审计、多探针模型适配性审计。P1–P9 development/validation 数据质量 Pilot workflow `50004373033` 已通过：10 个 development worlds + 5 个 validation worlds，每 world 200 episodes，共 3,000 episodes；每个 world 恰好生成 P1–P9 各一项；confirmatory/stress 未生成；16 个 JSONL 数据文件均有 SHA-256，报告见 [Pilot 报告](21-biomemory-p1-p9-dev-validation-report.md)。Hindsight SDK 完整 async API/参数 contract workflow `50001941024` 已通过。Hindsight adapter/staging/provenance 最新代码 run `50005199449` 已通过完整 pytest，但专项审计仍在运行；尚未运行 Hindsight live service 或 agent-level P1–P9 Pilot。BM0 未冻结，G-BM0 未通过，不启动 BM1。
