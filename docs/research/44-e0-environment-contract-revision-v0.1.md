# E0 环境合同修订 V0.1

日期：2026-12-20  
状态：设计合同；待实现与测试。  
适用范围：E0 有限状态、部分可观测、隐藏机制原型。  
本文件修订 E0 环境/交互语义，不宣称一般 POMDP、完整 SCM 或对抗性安全沙箱已经实现。

## 1. 目标与边界

E0 首先必须成为可审计、可复现、不会把 evaluator 真值泄漏给 agent 的实验环境。环境合同先于模型训练。以下合同只定义最小确定性转移版本；随机转移核、概率参数漂移、观测噪声、探测噪声和多变量结构因果模型均不属于本版本已实现能力。

环境状态、规则、随机种子、机制切换计划、奖励队列、真实标签和 oracle 归 evaluator 所有。Agent 只获得公开观测、已经到达的反馈、公开任务条件和剩余资源摘要。

## 2. 因果干预：变量赋值，不是隐藏状态重置

### 2.1 最小结构方程

E0 v0.2 定义一个显式可控外生变量 U_t，其有限值域为 U，指定自然输入 u0。状态转移为：

S_(t+1) = T_theta(S_t, A_t, U_t)。

普通任务动作使用 U_t=u0。干预动作请求对 U_t 赋值 u，再由同一结构方程计算 S_(t+1)。禁止将干预参数解释为隐藏状态编号，禁止在干预成功时直接执行 latent_state = target_state。

最小实现可以将转移表表示为自然输入表 transitions[state][action] 与干预输入表 intervention_transitions[value][state][action]。所有表必须具有一致的状态/动作维度；每个转移目标必须在状态域内。该表示只对应一个有限值域可控变量，不得描述为一般多变量 SCM。

### 2.2 动作合同

- TaskAction(action)：使用自然输入 u0，执行 T_theta(s,a,u0)。
- InterveneAction(action, value)：请求 assignment do(U_t=value)，再执行 T_theta(s,action,value)。
- ProbeAction(channel)：只读取已定义探测通道，不改变状态；若后续实验需要探测也改变环境，须另立合同。

干预依从由 evaluator 根据公开配置生成。依从成功时实际输入为请求值；依从失败时实际输入回退到自然输入 u0。请求 assignment、是否依从、实际输入值、动作成本、干预前后状态和奖励结果必须分别记录。Agent 不得获得 evaluator 生成的真实依从标签，除非某个任务明确定义该反馈为可观测结果。

若研究需要“把系统重置到某个状态”，应另设 StateResetAction 并作为独立任务族/能力条件；不得复用因果干预接口。

### 2.3 干预可识别性

观察等价任务必须在相同公开历史下构造不同候选机制；干预输入应只改变预先指定的 U_t，其余机制组件保持不变。Evaluator 记录 assignment 与 received/compliance 两类事实。任务规格必须说明 agent 能否观察实际输入；默认不可见，只能从后续观测/反馈推断。

## 3. 硬交互成本预算

### 3.1 区分时域与预算

max_steps 是最大决策次数。新增显式 interaction_budget，二者独立。预算和动作成本使用非负整数 token 单位，避免浮点容差造成边界歧义。拒绝 bool、负数、浮点数、NaN、Infinity 和超出实现范围的值。

动作成本定义：

| 动作 | 成本 |
|---|---:|
| TaskAction | task_action_cost |
| ProbeAction | probe_cost |
| InterveneAction | task_action_cost + intervention_cost |

配置必须明确总预算，不得从 max_steps × max(action_cost) 自动推导。若实验不需要成本约束，可以把成本作为统计量另行记录，但不能把它称为硬预算。

### 3.2 执行前检查与耗尽语义

动作执行前先验证 schema、动作参数和可支付性。若 cost > remaining_budget：

1. 不执行动作；
2. 不推进隐藏状态或决策步；
3. 不生成新奖励或反馈；
4. 不扣减预算；
5. episode 以 interaction_budget_exhausted 终止；
6. 之前已经生成的 pending feedback 仍按第 4 节结算。

若预算恰好等于动作成本，允许执行并将余额置零。零成本动作在零预算下允许执行，直到时域终止或后续动作无法支付。记录 requested action、cost、remaining budget before/after、terminal reason。

## 4. 终止后的延迟反馈 drain

### 4.1 两阶段 episode 生命周期

Episode 分为决策阶段与终止结算阶段：

- 决策阶段：允许 agent 提交动作，直到 max_steps 或成本预算耗尽。
- 终止结算阶段：不再接受任何新动作；反馈时钟继续推进，直到所有已生成反馈到达。

反馈不得因为 episode 终止而被静默丢弃，也不得把原 due time 改写为 terminal step。每条反馈至少记录 generated_at、scheduled_due_at、actual_delivered_at、terminal_drain_delay。

### 4.2 Agent 可见性与资源计量

Agent 可以在 drain 阶段接收已经到达的反馈并更新跨 episode 状态，但不得对已终止 episode 再行动。协议应显式发送终止事件和后续反馈事件，避免把 drain 伪装成新的决策 step。反馈等待时间、交互消息数量和计算开销计入资源账本；若反馈时钟只模拟逻辑时间，必须与 wall-clock 训练/推理成本分开报告。

## 5. Agent/Evaluator 隔离与威胁模型

### 5.1 最低进程边界

Evaluator 进程独占 E0Rule、seed、schedule、隐藏状态、随机数生成器、reward queue、真实奖励、真实干预依从/执行状态、evaluator records、split membership、hidden labels、exact analyzer、belief-tree oracle 和 witness ground truth。

Agent 进程不得持有 E0Environment、rule 或 evaluator 对象引用。两者通过窄、版本化、白名单 JSONL/等价序列化协议通信。Evaluator 输入消息只包含观测、已到达反馈、公开任务条件、剩余 step/cost budget 和终止状态；Agent 输出必须经过严格 schema 验证。未知字段、超长消息、无效类型、越界动作和重复/过期 episode token 均拒绝。

### 5.2 威胁模型边界

独立进程可防止普通 Python 对象引用/属性遍历造成的直接泄漏，但不是完整安全沙箱。若允许不可信或恶意 agent 代码，运行器还必须采用 OS/container sandbox，限制网络、文件系统、环境变量、进程派生、CPU/内存和系统调用，并审计 stdout/stderr、异常、日志、时间与资源侧信道。未完成这些限制前，只能声称“进程隔离原型”，不能声称 adversarially secure。

### 5.3 必测泄漏负对照

至少包括对象/模块属性遍历、反射、异常栈与日志、环境变量/文件系统、序列化额外字段、动作/观测回显、跨 episode 残留、并发 episode 交叉污染、超时/崩溃恢复、恶意超长或畸形消息。测试应验证 agent 无法取得规则、seed、latent state、未来反馈、hidden split、真实干预执行标签或 oracle 输出。

## 6. 规则与配置验证

- E0Rule 显式定义 observation symbol cardinality 与每个 probe channel 的 output cardinality；每个输出值必须落在对应有限域内。
- 规则表必须矩形；转移表、干预转移表和 probe maps 的状态维度一致；所有目标状态在合法范围内。
- 所有整数参数必须拒绝 bool（Python 中 bool 是 int 子类），并拒绝非整数类型。
- 所有成本/预算为非负整数；延迟范围为有序非负整数；compliance 为有限数且在 [0,1]；discount 等数值必须 finite 并在定义域内。
- 对 initial_state、动作 index、schedule onset、split size 和 manifest 参数进行范围验证。
- E0RuleSchedule 在构造/工厂入口验证一次并保存不可变已验证状态；rule_at() 不应每次重新遍历并完整验证全部事件。

## 7. Dataset API 治理

E0DatasetPlan 是唯一正式 dataset manifest/split 入口，负责 instance/family/seed/config 身份、train/validation/hidden IID/hidden OOD 隔离和 manifest digest。旧 E0SeedSplits 与 E0FamilySplits 暂时保留以免无引用审查前破坏历史调用，但标记 deprecated；完成全仓引用检查和迁移测试后再移除。Manifest digest 只证明规范化内容一致，不证明保密、签名、不可变发布、任务代表性或 OOD 难度匹配。

## 8. 实施顺序与阶段门

1. 按第 2–7 节修改数据结构、运行时和测试。
2. 先实现单进程 evaluator/agent API 分离，再迁移到窄消息的独立进程协议；不得把对象字段分离误称为权限边界。
3. 增加真实成本预算、干预 compliance、terminal drain 和恶意输入边界测试。
4. 检查所有旧 split API 引用，迁移正式实验入口到 E0DatasetPlan。
5. 在真实仓库执行完整 pytest、E0 专项测试、负对照和 CI；记录精确 commit/run。
6. 重新审查 G0/G1；任一阻断项未通过则保持 blocked。G2–G5 仍不得提前启动能力结论或宣称通过。

当前证据状态：本文是设计合同。PR #4 和 PR #5 当前 head 的 CI 均成功，但现有测试没有覆盖本合同的全部要求。本文未实现任何代码，不表示隔离、干预、预算或反馈 drain 已经修复。G0/G1 仍 blocked/not passed。
