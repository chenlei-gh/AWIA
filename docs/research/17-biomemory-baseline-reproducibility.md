# BM0 外部基线可复现性与本地运行预检

版本 0.1｜审计日期 2026-12-17  
状态：Hindsight P0 官方部署路径已审查；未在本地安装或运行，无行为复现结果。

## 1. 基线优先级

第一轮正式外部复现优先选择 **Hindsight v1.3.2**。原因是其公开实现与 AWIA-BM 当前研究假设重叠最大：经历/世界事实/观察/mental models、证据来源、反思巩固、混合检索和派生知识撤回。先对最强近邻做公平比较，避免先花成本复现弱基线。

其他候选留待后续：
- Mem0 Python SDK v2.2.1：事实提取、ADD-only 写入、实体关联和混合检索。
- Graphiti v1.0.0：需要 Neo4j 图存储及 LLM/embedding 配置。
- Letta Code v0.34.103：是完整 agent runtime；需固定 agent harness、工具、prompt、模型和文件系统状态，不能只拿 memory 子功能与纯 API 记忆库直接比。

## 2. Hindsight v1.3.2 本地运行预检

| 项目 | 固定依据 / 结果 |
|---|---|
| Release | v1.3.2 |
| Source commit | a37f1f3bc7541195ffbb1492b34d957198475698 |
| API package | hindsight-api-slim==1.3.2；Python >=3.11 |
| Python SDK | hindsight-client==1.3.2；Python >=3.10；PyPI sdist SHA-256: `af717dbc857f4725af181bdbb958993803f328c72c22d148f346cc71f9ce733b`；wheel SHA-256: `3dd9c7215f98072679a161247c3e798c3770fda12500997673b423659d3591e3`；发布来源 commit `a37f1f3bc7541195ffbb1492b34d957198475698` |
| Apple Silicon 预检包 | hindsight-all==1.3.2 |
| Database | 默认 embedded pg0；官方将其定位为开发数据库 |
| LLM | 支持 Ollama，可使用 OpenAI-compatible base URL；具体 model/tag/digest 尚未冻结 |
| Embeddings | 本地 SentenceTransformers；v1.3.2 配置默认 BAAI/bge-small-en-v1.5 |
| Reranker | 本地 SentenceTransformers；v1.3.2 配置默认 hindsight-ai/hs-rerank-1 |
| First-run downloads | embedding 与 reranker 首次启动要下载权重；全量安装包含本地 ML/ONNX/embedded DB 依赖 |
| Execution status | 仅完成源码和官方安装文档审查；未安装、未启动、未跑任务 |

官方 v1.3.2 安装矩阵将 macOS Apple Silicon/arm64 列为支持 bare-metal pip 与 embedded DB 的平台。第一轮小规模预检建议使用 Python 3.11+ 虚拟环境、hindsight-all==1.3.2、本机 Ollama 和 pg0。候选环境变量如下：

~~~bash
python3 -m venv .venv-hindsight-1.3.2
source .venv-hindsight-1.3.2/bin/activate
python -m pip install --upgrade pip
python -m pip install "hindsight-all==1.3.2"

export HINDSIGHT_API_LLM_PROVIDER=ollama
export HINDSIGHT_API_LLM_BASE_URL=http://localhost:11434/v1
export HINDSIGHT_API_LLM_MODEL="<冻结的 Ollama model tag>"

export HINDSIGHT_API_EMBEDDINGS_PROVIDER=local
export HINDSIGHT_API_EMBEDDINGS_LOCAL_MODEL=BAAI/bge-small-en-v1.5
export HINDSIGHT_API_RERANKER_PROVIDER=local
export HINDSIGHT_API_RERANKER_LOCAL_MODEL=hindsight-ai/hs-rerank-1

# 未设置 HINDSIGHT_API_DATABASE_URL 时使用 pg0。
hindsight-api --host 127.0.0.1 --port 8888
~~~

以上只是候选配置，**尚未在本地执行**。正式 Pilot 前必须固定 Ollama 版本、模型 manifest digest、量化、上下文长度、temperature、生成参数和请求日志。Hindsight retain/reflect 本身会调用 LLM，必须把其内部调用与外部 agent 回答调用全部计入 token、延迟、内存和成本。

hindsight-all 的包版本固定不等于所有传递依赖固定。正式复现要在安装后归档 pip freeze --all 或完整 lockfile，并记录 OS、架构、Python、Ollama 版本和模型文件哈希。Hindsight API 默认 store_document_text=true；不要把包含 evaluator-only 真值的文件或 manifest 交给 Hindsight bank。

## 3. 为什么不使用 Docker CPU 示例作为正式对照

固定 release 的官方 docker/docker-compose/local-llm 示例使用 llama.cpp sidecar 和 embedded pg0，第一次下载约 3.5 GB Gemma 4 E2B GGUF。其 README 将 CPU 运行定位为 smoke test，报告约 2–3 tokens/s，并说明 retain pipeline 需要多次 LLM 调用，可能超过默认 timeout，真实运行建议使用 GPU。

该文档明确 Docker Desktop on macOS 无法把宿主机 GPU 透传给 Linux 容器；Apple Silicon 的 Metal 路径应在宿主机原生运行 llama-server，Hindsight 可留在 Docker。由于 Hindsight 原生支持 Ollama，第一轮可先使用宿主机 Ollama + Hindsight 原生 Python 进程 + pg0，避免容器网络与 Metal 透传问题。Docker CPU Compose 只适合启动/HTTP smoke test，不作为性能或质量对照。

## 4. AWIA-BM 统一实验条件

所有方法都必须使用同一套已冻结配置：
1. generator/task/scorer commit 与 config hash；
2. agent model、model digest、system prompt、temperature、最大输出长度和上下文预算；
3. 每 world 的 event 数、task 顺序与 agent-visible 文件；
4. 每任务 memory budget、写入/召回 token 预算、最大检索条数；
5. 运行设备、并发度、超时/重试、总调用数、token 与总耗时；
6. train/validation/confirmatory/stress seed 分割。

Hindsight 内部 retain、consolidation、recall/reflect 所用模型参数应尽可能与 agent 模型版本一致；若架构要求使用不同模型，应作为独立实验因素记录，不能把模型差异误当作记忆架构差异。

基线组至少保留：
- no-memory/full-context；
- BM25 + vector hybrid raw-event retrieval；
- Hindsight v1.3.2；
- AWIA baseline retrieval only；
- 后续再加入 Mechanism-State Binding / Discriminative Replay 消融组。

所有方法使用相同任务集，报告 P1–P9 分项结果，不汇总异质任务成单一总分。False identified、false causal-effect evidence、simulation contamination、false merge、false-unaffected 与 over-invalidation 等硬错误不能被 Recall 提升抵消。

## 5. Hindsight 行为复现验收顺序

1. **Install reproducibility**：固定 source、Python/依赖 lock、模型版本与硬件信息；空环境重装成功。
2. **Service health**：API、embedded DB、Ollama、embedding 与 reranker 均启动并通过 health check；记录实际 provider/model。
3. **CRUD path**：创建隔离 bank；retain 带来源标签的经历；recall 能按 task query 返回；重复写入行为可观测。
4. **Evidence path**：运行含冲突/反例的数据，检查事实/观察来源与撤回链路，不只检查自然语言回答。
5. **P1–P9 adapter**：agent-visible events 转换成 retain 输入；task 查询通过 recall API 提供上下文；P6 分别评估经验记录与因果效应证据的资格，P7 检查差异性重放选择，P8 检查机制版本下游重验证，P9 检查长序列保留/适应代理任务；agent 输出由统一 scorer 评估。
6. **Isolation audit**：可信 staging 先核验 agent-visible 文件 SHA-256；agent/Hindsight 运行进程、日志、bank、embedding store、prompt cache 与文件系统都不能读取 evaluator-only、task-labels 或 audit manifest。
7. **Budget audit**：计入 retain/reflect/consolidation/recall 与 agent response 的所有调用及成本；超预算显式记失败。
8. **Repeatability**：至少在开发/验证 worlds 重复运行，检查结果波动、失败、超时和人工干预。

## 6. 当前阻断项与裁决

- 尚未启动 Hindsight v1.3.2 服务；Ollama 模型版本、embedding/reranker 权重哈希和完整运行依赖 lock 未冻结。
- BM generator/task/scorer v0.7.0/v0.3.0 的 P1–P9 development/validation 数据质量 Pilot 已通过；数据配置和 agent-visible hashes 见 [Pilot 报告](21-biomemory-p1-p9-dev-validation-report.md)。
- Hindsight adapter 纯映射层、exact-document retrieval、P9 streaming retain、mock tests、trusted staging boundary 和 live smoke runner 已编码。Hindsight SDK `hindsight-client==1.3.2` 完整 async API/参数签名 contract workflow `50001941024` 已通过；最新全量 CI run `50005199449` 的完整 `pytest -q` 已通过，后续机制专项仍在运行。
- P1–P9 development/validation 数据质量 Pilot workflow `50004373033` 已通过，但只验证数据生成、任务覆盖、数据分区与哈希；未运行 agent responses 或 agent-level memory pilot。尚未执行 Hindsight live retain/recall/document round-trip；因此不产生任何关于 Hindsight 或 AWIA 记忆性能的事实结论。
- Mem0/Graphiti/Letta 的运行矩阵留到后续阶段，不在本阶段同时启动四套复杂环境。

**裁决：** Hindsight v1.3.2 继续作为 BM0 的 P0 外部基线。当前状态是“源码/API 审计完成、SDK contract 基础检查通过、adapter/staging 已实现”，不是“服务已安装/运行/行为复现”。下一步完成最新 CI，再在隔离 staging 目录上运行 Hindsight live smoke。


## 7. Adapter 字段设计

详见 [Hindsight v1.3.2 adapter 设计](18-hindsight-p132-adapter-design.md)：固定采用一 world 一个 bank、一 event 一个 document_id；P1 通过 Documents API 验证 exact original_text；raw-fact-only 用 tags_match=all_strict，full recall 用 tags_match=all 以保留 shared untagged observations，并校验完整 source_fact_ids；P6 双层 evidence 资格仍由 AWIA 侧验证。


## 8. Live smoke 的可信隔离运行

先在可信 evaluator/staging 进程中校验并复制 agent-visible 文件：

~~~bash
python examples/stage_biomemory_agent_visible.py \
  --dataset-dir artifacts/bm0-dev-validation-pilot \
  --output-dir /tmp/awia-bm-agent-staging \
  --split train \
  --world-id "<selected-world-uuid>"
~~~

Train/validation split 文件各自包含多个独立 worlds。当前 staging API 要求明确选择一个 `world_id`；若省略且 split 中有多个 world，会 fail closed。输出只包含该 world 的事件和 P1–P9 tasks，供一个隔离 Hindsight bank 使用。

然后在独立进程或容器中，只挂载 /tmp/awia-bm-agent-staging，不得挂载原始 dataset root 或其 evaluator-only 子目录。staging manifest 中包含本次实验专用的 `bank_namespace`；同一试验重试应复用同一 staging 目录，独立重复或不同实验条件必须重新 staging，以获得新的 Hindsight bank，避免历史记忆串入。配置 Hindsight v1.3.2 服务与 API 地址后运行：

~~~bash
export HINDSIGHT_BASE_URL=http://127.0.0.1:8888
# 若服务启用了 API key，再设置 HINDSIGHT_API_KEY。
python examples/run_hindsight_live_smoke.py \
  --staging-dir /tmp/awia-bm-agent-staging
~~~

默认 smoke 创建 world-scoped bank、retain 一条完整 episode、用 Documents API 回读原始 JSON，再执行 raw-fact recall。P9 长序列写入 smoke 使用相同 staging 目录，但按 timestamp 顺序分批 retain 该 world 的全部事件：

~~~bash
python examples/run_hindsight_live_smoke.py \
  --staging-dir /tmp/awia-bm-agent-staging \
  --streaming --events-per-batch 100
~~~

这两个 smoke 都不运行 P1–P9 agent，也不构成性能比较。若 store_document_text 关闭、original_text 缺失或 recall 为空，必须失败，不得用 LLM 摘要替代原始证据。
