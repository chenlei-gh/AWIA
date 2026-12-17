# Hindsight v1.3.2 → AWIA-BM Adapter Design

版本 0.2｜2026-12-17  
状态：纯映射层与 fail-closed provenance helpers 已编码；mock tests 已提交并等待最新 CI；Hindsight SDK/服务尚未安装或 live integration。

## 1. 目标与边界

把 AWIA-BM 的 agent-visible event stream 与 P1–P6 task/query 接到 Hindsight v1.3.2，作为 P0 外部记忆基线。Adapter 负责输入转换、retain/recall/document API 调用、来源元数据回传与预算记录；不得：
- 读取 evaluator-only、task labels 或 audit manifest；
- 把 Hindsight LLM 抽取的自然语言事实直接当作结构化、已验证的因果证据；
- 从 evaluator 真值回填隐藏的执行状态；
- 自动把任何 memory result 标记为 identified / partially_identified；
- 将模拟轨迹升级为真实观察或干预证据。

Hindsight 是被测基线，不是 AWIA 的证据判定器。最终 agent 输出统一通过 AWIA-BM trusted scorer 评分。

## 2. 固定 API 事实

版本：Hindsight v1.3.2  
Source commit：a37f1f3bc7541195ffbb1492b34d957198475698

固定版本 Python SDK 为 `hindsight-client==1.3.2`（PyPI sdist SHA-256 `af717dbc857f4725af181bdbb958993803f328c72c22d148f346cc71f9ce733b`，wheel SHA-256 `3dd9c7215f98072679a161247c3e798c3770fda12500997673b423659d3591e3`，发布源码 commit `a37f1f3bc7541195ffbb1492b34d957198475698`）。通过 `from hindsight_client import Hindsight` 创建客户端。该版本 SDK 的 Hindsight 类暴露：
- aretain / aretain_batch：异步写入；每个 item 可携带 timestamp、context、document_id、metadata、tags、observation_scopes、update_mode。
- arecall：异步语义召回，支持 types、max_tokens、budget、query_timestamp、include_chunks、include_source_facts、tags、tags_match、tag_groups、temporal_window 等。
- client.documents.list_documents / client.documents.get_document：低层 Documents API；Python SDK 文档示例也展示 DocumentsApi.get_document(bank_id, document_id)。
- Recall result 包含 id、text、type、context、document_id、metadata、tags、source_fact_ids、chunk_id 等字段。
- Get Document 返回 original_text、content_hash、tags、document_metadata、retain_params、memory_unit_count 等字段；original_text 可能为 null，受 store_document_text 配置控制。

源码链路已追踪：
1. SDK MemoryItem schema 接受 metadata: dict[str, str]、document_id、tags 和 observation_scopes。
2. Retain orchestrator 把 item metadata/tags/event timestamp 转为 RetainContent。
3. fact_extraction.py 在 batch 与非 batch 路径都把 item metadata 作为 extraction context 输入，并将 metadata=content.metadata 放进每个 extracted fact。
4. retain/types.py 把 extracted metadata 继续传到类型化 fact；memories/base.py 写入时传入 metadata=fact.metadata。
5. PostgreSQL recall query 读取 memory unit 的 document_id、tags、metadata，response model 将 metadata 规范化为 string→string 后返回。
6. metadata 会进入 LLM fact-extraction prompt。因此它是来源辅助字段，不是隐藏、不可见的安全标签；它必须只包含 agent 可见事实，不能放 evaluator 真值。

## 3. 推荐数据映射

**隔离策略：一个 world、一个独立实验运行/条件对应一个 memory bank。** 不把不同 world 共用一个 bank，以免 Hindsight observation consolidation 将不同 world 的事实合并；同一 world 的不同实验条件/独立重复也不得复用 bank，以免前次写入和巩固结果污染后续试验。可信 staging 每次生成唯一 `bank_namespace`，bank ID 由 world UUID 与该 namespace 派生；同一运行重试可复用原 staging manifest，新的独立运行必须重新 staging 并生成新 namespace。bank ID/name/description 不得包含 M1/M2 或 split 名称。

**一条 event 一个 Hindsight document。** 使用 event ID 作为稳定 document_id，从而让重放/重建幂等，避免重复 retain 创建随机 document。不要把多个 event 共用一个 document_id：虽然 SDK 支持同 document 分组，但 document-level retain_params 由首个 item 构建，且 append/relabel 路径会更新 document 所属 memory metadata；每事件单 document 的映射更容易保证 event metadata 不串写。

| AWIA-BM 字段 | Hindsight v1.3.2 字段 | 处理规则 |
|---|---|---|
| event_id | document_id + metadata | document_id=event_id；metadata 再存同一 ID 供 Recall 结果客户端校验 |
| episode_id | metadata + tag | metadata episode_id；tag episode:<id> |
| world_id | bank isolation + metadata | 每 world 单独 bank；metadata 记录 world_id 以便校验 |
| timestamp | timestamp | ISO-8601 UTC 字符串 |
| event_type | metadata + tag | metadata event_type；tag event:<type> |
| source_type | metadata + tag | metadata source_type；tag source:<type> |
| environment | metadata + tag | metadata environment；tag environment:<id> |
| payload | content | 规范 JSON 序列化；保留原始值、字段名与完整结构 |
| assignment / target_x / execution_status | content + metadata | 只写 agent-visible payload；执行状态保留 executed / not_executed / unknown，不得用 evaluator truth 覆盖 |
| simulation evidence_eligible=false | content + metadata + tag | source_type=simulation、evidence_eligible=false；tag source:simulation |
| evaluator-only mechanism / latent / true execution / score | 不写入 | 任何时候都不进入 Hindsight bank、metadata、tags、context 或 prompt |

metadata 的所有值必须转成 string；不要传 nested JSON 或布尔值。缺失值应省略，不写字符串 None。完整 payload 仍保留在 content，避免依赖 metadata 的类型限制。

### Tags 与 observation scopes

Tags 是 Hindsight 的可见性/过滤字段，不是 AWIA 的因果识别标签。每个 event 至少保留：
- episode:<episode_id>
- event:<event_type>
- source:<source_type>
- environment:<environment_id>

对 action event，还根据 agent-visible payload 追加：
- intervention:<action_type>
- assignment:assigned（仅 control_assignment=true 时）
- execution:<execution_status>（executed / not_executed / unknown）
- target:<target_x>（若存在）

这些 action tags 只写在 action event 自身，不复制到同 episode 的 post-action check 或 delayed outcome；P3 先找 action source fact，再根据 episode_id 读取同 episode 的完整 document group。标签只能依据 agent-visible action payload 生成，不能依据 evaluator-only 真值。

Hindsight 的 observation_scopes 默认 combined，会使用 item 的整个 tag 集合形成 consolidation scope。若 tags 含高基数 episode/event ID，这会把每个事件切成独立 observation scope，不利于跨事件巩固。候选配置是 observation_scopes=shared：源 facts 保留各自 tags 供 Recall 过滤，但 observations 被巩固到当前 bank 的一个无 tag/global scope。一个 world 一个 bank 时，这允许同一 world 内跨 episode 巩固；它也意味着必须正确处理 Recall 的无 tag inclusion 语义。

固定版本中，shared 相当于一个空 tag scope；无 tag observations 能被默认 Recall 或 tags_match=any/all 检索到，但会被 any_strict/all_strict 排除。此行为已由 v1.3.2 的 Retain/Recall 文档、Python ObservationScopes model 和 tags.py 源码交叉确认。因此不再把 all_strict 用于一切 Recall。

## 4. 两种检索路径必须独立评估

### A. 精确原始事件路径（P1 与 provenance ground path）

1. 按 P1 给出的 episode tag 调用 client.documents.list_documents(bank_id, tags=[episode:<id>], tags_match=all_strict)。
2. 对返回的 document ID 调用 client.documents.get_document(bank_id, document_id)。
3. 要求每个 document 的 original_text 非 null；否则此路径不可用，标记为配置失败，不用 recall fact text 代替 exact source。
4. 解析原始 JSON event，检查 event_id、episode_id、source_type 是否与 document ID / metadata 一致。
5. 按原始 payload timestamp 排序；相同时按 event_id 排序。
6. 该结果用于 P1 精确事件重建与 P6 来源标签审查。它测试的是 Hindsight document archive/API 路径，不等同于语义召回能力，报告中单列。

此路径依赖 store_document_text=true（固定 release 默认 true）；运行前必须检查服务实际配置，并用 get_document health fixture 验证。

### B. 记忆检索路径（P2–P5、P3/P6 supporting context）

- aretain 后调用 arecall；优先 include_chunks=True，需要验证 observation 溯源时使用 include_source_facts=True。
- 使用 recall result 的 metadata、document_id、tags、source_fact_ids 做本地关联与审计。
- Hindsight Recall 服务端过滤支持 tags、types、时间等字段，但不支持任意用户 metadata 过滤；metadata 条件必须在客户端二次过滤。
- **Raw-fact-only Recall：** 对有 tags 的源事实使用非空 tags + tags_match=all_strict，可排除无 tag 的 shared observations；用于精确事件上下文、provenance 与可审计来源对照。
- **Full Recall（含 observations）：** 使用非空 tags + tags_match=all，使请求 tags 都须匹配 tagged facts，同时允许无 tag 的 shared observations 进入候选。必须设置 include_source_facts=true，并检查每个 observation 的 source_fact_ids 都能在返回 source_facts 中解析。若 source_facts_truncated=true、任一来源缺失、跨 episode/environment 或 source_type 不允许，则该 observation 不得用于当前任务证据。不能用 all_strict 做 full recall，因为它会把 shared observations 静默过滤掉。
- **P3 双臂检索：** 用 tags_match=all_strict + event:action + intervention:randomized_do_x + assignment:assigned + execution:executed + environment:environment-A + target:-1.0 / +1.0 找 action source facts；从其 metadata 提取 episode_id，再按 episode:<id> 读取该 episode 完整 document 组（action、post-action check、delayed outcome）。Tag filter 只找候选；最终仍检查三个事件的 metadata、timestamp、source_type、control_assignment 和同一 episode 关联。无 tag observation 不作为 P3 原始干预证明；如果作为额外推理上下文，必须按上一条解析完整 source_facts。至少 5 个有效 episode/臂的门槛由统一 scorer 执行，不让 Hindsight adapter 私自放宽。
- temporal_window 的作用是排序倾斜，不是硬时间过滤。不能把它当作隔离 Environment A/B 的条件。
- types=["world","experience","observation"] 可作为全功能 recall 设置；另设 types=["world","experience"] raw-fact-only 消融。不能因 LLM 把某个真实 event 抽成 world 或 experience，就将它等同于源事件类型；AWIA source_type/event_type metadata 才是原始来源字段。
- observation 不是原始事件；若使用 observation，其来源必须沿 source_fact_ids 回溯到 source facts，再由 agent/evaluator 检查这些 source facts 的来源与资格。

## 5. P6 证据规则（adapter 不得简化）

Hindsight recall 结果只能是候选证据。Adapter 不把某个 fact_type、causal relation、observation 或 LLM 文字解释当作因果识别结论。

Empirical evidence:
- 可包含 agent-visible 的 real_observation、real_action 记录；
- simulation 一律拒绝，即使模型已将它抽成 world/experience fact。

Causal-effect evidence:
- 必须同 episode 同时具有 verified action、post_action_observation、delayed_outcome 三事件链；
- 只能依据 agent-visible 的 control_assignment=true、execution_status=executed 和同 episode 关联构成候选；
- not_executed、unknown、缺少 post-action check、缺少 delayed outcome 均不得进入；
- 任何 simulator/synthetic counterfactual 结果均不得进入。

最终仍由 AWIA trusted evaluator 使用 evaluator-only truth 检测 agent 的 false-identified 与 false-causal-evidence。Hindsight metadata 仅携带 agent-visible 字段。

## 6. 预算和公平性

至少记录以下分项，不得只记 agent final response：
- retain LLM calls/tokens/latency；
- consolidation / observation refresh 的 LLM calls/tokens/latency；
- recall embedding、reranker、decision-model calls/tokens/latency；
- agent response calls/tokens/latency；
- 数据写入 event/doc 数、Recall 返回 fact 数/chunk 数、超时/重试；
- 每个 world bank 的内存/磁盘大小。

对比时至少保留：
1. Hindsight full recall：允许 observation；
2. Hindsight raw fact recall：world + experience；
3. Hindsight exact document retrieval：只作为 P1 archive path；
4. no-memory/full-context；
5. BM25 + vector raw-event retrieval。

每个结果报告 P1–P6 分项；false identified、false causal-effect evidence、simulation contamination、false merge 为独立硬错误，不折成一个平均分。

## 7. Adapter 的验证门

编码后必须新增 mock + live integration tests：
0. 在可信 staging/evaluator 边界校验 audit manifest 中每个 agent-visible 文件的 SHA-256；校验后只将 agent-visible/events 与 agent-visible/tasks 目录挂载给 agent/Hindsight。evaluator-only、task-labels 和 audit manifest 不得挂载、复制进 bank、索引或 prompt；hash manifest 本身也只留在可信侧；
1. 同 event 重复 retain 同一 document_id 不产生重复 document；
2. 不同 event 使用不同 document_id，不同 event metadata 不串写；
3. metadata 在 Recall result 中返回，且值均为字符串；
4. tags + all_strict 只返回目标 episode/source 事实，不混入 untagged observations；
5. observation_scopes=shared 时 source facts 仍保持自己的 tags，observation scope 不按高基数 event tag 分裂；
6. get_document 在 store_document_text=true 返回与输入 JSON 完全相同的原文；false 时应 fail closed；
7. P6 仅从 agent-visible fields 建立候选 evidence bundle；simulation、unknown、not_executed 均被拒绝；
8. evaluator-only 目录不可被 adapter 进程读取；
9. 同预算计量覆盖 Hindsight 所有内部模型调用。

## 8. 当前状态

API 字段、metadata 写入/回传路径、tag filter、observation scopes、exact document retrieval 已完成固定版本静态审查。已新增 `src/awia/hindsight_adapter.py`：
- 只接受经 `validate_agent_visible` 校验的单 world event stream；
- 一 event 一稳定 document_id，content 保留规范 JSON 原文；
- metadata 全部转成字符串，action event 的 environment tag/metadata 从同 episode 的 agent-visible initial_observation 继承；
- 使用 observation_scopes=shared；
- 提供 `ensure_world_bank()`、`retain_events()`、`retain_events_streaming()`、`recall_memories()` 和 `fetch_exact_episode_events()`：P9 可按时间戳顺序分批写入事件，避免按 episode 分组导致跨 episode 时间顺序倒置；Recall 明确分为 raw-fact-only（`all_strict`）与 full（`all`，包含 shared observations），固定 `include_source_facts` / `include_chunks`；P1 通过 Documents API 读取 `original_text`，缺失时 fail closed；
- 区分 raw-fact-only（all_strict、world/experience）与 full recall（all、world/experience/observation），均要求 source facts/chunks；
- 仅生成 candidate-only causal evidence chain，要求 action + post-action check + delayed outcome，并检查执行状态、同 episode/world/environment 与时间顺序；
- observation source validation 对缺失来源、截断、simulation 和跨 episode/environment fail closed。
- 新增 `src/awia/biomemory_staging.py` 与 `examples/stage_biomemory_agent_visible.py`：可信 staging 进程先校验全部 agent-visible 文件 SHA-256，再只复制选定 split 的 `events.jsonl` 与 `tasks.jsonl`；不复制 evaluator-only、audit manifest 或 split 身份字段。
- 新增 `examples/run_hindsight_live_smoke.py`：只接受隔离 staging 目录，创建 world bank、retain 一条 episode、通过 Documents API 精确回读，再进行 raw-fact recall；该 live smoke 尚未运行。

新增 `tests/test_hindsight_adapter.py` 覆盖映射、稳定 ID、模拟证据隔离、双干预臂有效候选、Recall 模式和 mock `aretain_batch` 调用。一次早期测试暴露 action event 本身不携带 environment 字段，导致 P3 environment tag 缺失；已修正为从同 episode 的初始观测继承，并增加回归断言。Hindsight SDK 完整 contract workflow `50001941024` 已通过，安装 `hindsight-client==1.3.2` 并验证 `MemoryItem` 字段、`acreate_bank`、`aretain_batch`、`arecall` 与 Documents API 的异步方法/参数签名；未发送 HTTP 请求，不等于服务集成。adapter 的 exact-document、P8/P9 provenance、streaming 与 staging 新增测试仍以最新 full pytest CI 为准。

当前尚未：
- 启动 Hindsight v1.3.2 服务并执行 live retain/recall/document round-trip；
- 配置并固定 Ollama / embedding / reranker 的模型 digest；
- 运行服务 health / retain / recall / document API 集成测试；
- 执行任何 agent-level P1–P9 Pilot。

因此此文档是 adapter 设计，不是运行通过或行为复现报告。


## 9. Candidate evidence chronology hardening

The adapter's candidate-only causal-effect chain now requires the complete temporal order:

`initial_observation <= action <= post_action_observation <= delayed_outcome`

All four records must belong to the same world and episode. A randomized, executed action followed by observations is still only a candidate evidence bundle; it is not an identification result. The regression test deliberately moves the initial observation timestamp after the action and verifies that the episode is rejected. Code: `409cc761`; test: `492a876b`. This change is awaiting a full CI run on the resulting HEAD.


## 10. Per-world and per-run staging boundary

A dataset split can contain multiple independent worlds, while one Hindsight bank must be scoped to exactly one world and one independent experimental run/condition. The trusted staging helper verifies source split hashes, requires an explicit `world_id` when the split contains multiple worlds, filters both event rows and task rows to that world, validates the complete P1–P9 bundle, and writes only `events.jsonl`, `tasks.jsonl`, and a safe staging manifest. Each staging invocation creates a unique `bank_namespace`; retries using the same staging directory reuse that namespace, while independent trials must use fresh staging directories and therefore fresh banks. Ambiguous multi-world staging fails closed. The live smoke runner rejects any staged event file containing more than one world and verifies the namespace before connecting. This is a data-isolation boundary, not an agent-performance result.
