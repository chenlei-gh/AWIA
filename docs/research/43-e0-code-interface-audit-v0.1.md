# E0 代码与接口审计 V0.1

日期：2026-12-20
范围：PR #3 中的 E0 Python 原型及对应规格/测试。
状态：静态代码审计；不是安全认证、完整测试报告或 E0 阶段门结论。

## 1. 总结

E0 已有可读、可测试的确定性有限状态环境原型，但当前接口不能作为 agent/evaluator 安全边界。AgentView 是数据结构上的字段分离，不是权限隔离。环境对象仍持有并暴露规则、隐藏状态和 evaluator 查询能力。

正式 E0 之前还必须明确三个语义问题：干预动作直接覆写隐藏状态；交互预算只做展示/记账，没有真正的成本约束；episode 结束时未交付延迟奖励没有定义处理策略。这些问题需要修订环境合同、实现和测试。

## 2. 阻断性问题

### E0-AUD-01：Agent/evaluator 没有真实隔离

代码证据（src/awia/e0.py）：
- E0Environment.__init__ 把规则存入公开属性 self.rule。
- 环境对象持有 _schedule、_rng、_latent_state、_evaluator_records 等隐藏状态。
- evaluator_records() 和 evaluator_change_labels() 是可直接调用的公开方法。
- Python 下划线前缀只是约定，不是安全机制；持有环境对象的 agent 可访问上述属性/方法。

因此，测试 AgentView 字段不含 latent state 或 evaluator record，只能证明返回的数据对象未直接包含这些字段，不能证明 agent 不能读取环境对象。当前不能把 G1 标记通过，也不能把环境对象传入 agent 代码。

要求：
1. evaluator 进程独占环境实例、规则、seed、schedule、隐藏状态、奖励队列、evaluator records 和 oracle。
2. agent 进程只接收经白名单序列化的观测/已到达反馈/公开任务条件，并只返回经过 schema 验证的动作。
3. 两进程之间不共享 Python 对象、可变内存或可反向访问的 callback。
4. 增加主动泄漏测试：属性遍历、反射、异常栈/日志泄漏、序列化字段污染、动作回显和跨 episode 状态残留。
5. 不能仅靠命名 private 或开发者自律。

### E0-AUD-02：InterveneAction 的含义是直接改写隐藏状态

代码证据：
- InterveneAction.target_state 是隐藏状态编号。
- compliance 成功时，E0Environment.step() 直接执行 self._latent_state = action.target_state。

这不是一般意义上对可控因果变量实施 do-intervention，而是把整个环境隐藏状态直接设为指定编号。它可能把状态空间内部编码暴露成可操纵接口，也会让干预能力过强，改变任务难度和可识别性。

要求：
- 先定义可操纵变量 u_t、其取值域、结构方程以及干预后哪些变量保持不变。
- 干预动作应设置 u_t，由环境结构方程决定后续状态/观测，而不是直接传入隐藏状态编号；若研究目标确实是状态重置，应另命名 StateResetAction 并作为独立任务条件。
- 明确 assignment、执行/依从、实际变量值、结果和成本的 evaluator 记录。
- 构造 observationally equivalent、干预后可区分的手工案例，并验证干预没有隐式泄漏真实规则。

## 3. 重要语义缺口

### E0-AUD-03：交互预算目前不是约束

_initial_budget() 以 max_steps * max(task_action_cost, probe_cost, intervention_cost) 初始化预算。每步仅扣除所选动作成本；没有在动作前检查成本是否超过剩余预算，也没有基于预算终止 episode。由于初始预算按每一步最高成本设置，任意不超过 max_steps 的动作序列都不会因成本超支而被拒绝。

因此 remaining_interaction_budget 当前是一个宽松上界记账字段，不是能迫使 agent 在探测/任务动作之间进行资源权衡的真实预算。若研究问题要检验成本敏感主动性，当前实现不足。

要求：区分 step horizon 与 cost budget；显式配置总成本预算，动作前验证可支付性，定义拒绝/终止语义；测试边界值、零成本动作、成本不等动作和预算耗尽。若仅想记录成本，则改名并避免声称存在预算约束。

### E0-AUD-04：终止时延迟反馈未定义

当前环境仅在每次 step() 后交付 due_at <= current_step 的反馈。episode 达到 max_steps 后不再执行 step；仍在队列中的反馈不会交付。实现记录也明确列出终止 flush/truncation 策略尚未实现。

要求：预先选择并写明以下一种语义：终止后允许 evaluator-only drain steps；未到达反馈视为截尾但仍按生成奖励计分；或任务终止时强制结算并区分真实到达时间与评估结算时间。不得静默丢弃。补充延迟超过剩余 horizon 的测试。

### E0-AUD-05：环境覆盖范围窄于完整 E0 规格

当前实现主要是确定性转移表、确定性 observation mapping 与 probe maps、确定性 reward-state membership；随机数主要用于初始状态、延迟和干预依从；shift 仅支持 transition table、observation mapping、reward objective 的确定性替换。

当前没有实现一般随机转移核、转移概率参数变化、观测噪声、探测噪声或一般可控变量结构方程。不能把这些规格层面的任务条件写成已由当前环境支持。

### E0-AUD-06：旧 seed-split 与新 manifest API 并存

e0_data.py 的 E0SeedSplits 只按 seed 划分；e0_tasks.py 的 E0FamilySplits 只按 family ID 划分；e0_manifest.py 的 E0DatasetPlan 才同时记录 instance/family/seed/config 并区分 train、validation、hidden IID、hidden OOD。多套拆分接口容易让实验调用错误入口。

要求：以 E0DatasetPlan 作为正式数据集唯一入口；对旧 seed-only API 做弃用标记，检查仓库引用后再决定移除。保留历史代码时必须明确它不满足当前 OOD 家族隔离合同。

## 4. 次要健壮性检查

- E0Rule.validate() 检查转移表矩形、转移目标范围、观测/探测映射长度和 reward state 范围，但没有完整约束 observation/probe 输出值域；需定义符号域后补充验证。
- E0Config 对数值类型、NaN/Infinity 和成本语义的输入验证仍需加强。
- E0RuleSchedule.rule_at() 每次查询都会重新执行完整 schedule validation；事件数增长时有重复开销。可在构造时验证并保存不可变规范化 schedule，或在 profiling 证明必要时优化。
- E0DatasetPlan 能检查拆分身份、family 隔离和生成规则重复 hash，但目前只有三个合成规则家族；哈希本身不等于签名、保密或不可变 benchmark 发布。
- 当前 exact analyzer 是 evaluator-side 确定性、已知规则、全状态可观测有限时域 MDP 子问题求解器，不覆盖 hidden-rule POMDP、belief update、probe/intervention 或延迟反馈信息状态。

## 5. 建议实施顺序

1. 冻结 E0 干预变量语义、成本预算语义和 terminal feedback 语义；更新规格。
2. 拆分 evaluator runtime 与 agent runtime，定义严格序列化协议和白名单字段。
3. 增加进程隔离与主动泄漏测试；在真实 agent process 中验证不能访问 evaluator state。
4. 将 E0DatasetPlan 定为唯一正式数据集入口，审计旧 API 引用。
5. 补齐环境输入验证、终止反馈测试和预算边界测试。
6. 运行全套 pytest、E0 专项测试与负对照，并在 PR 最新 head 取得最终 CI 结果。
7. 只有上述检查完成后，才评估 G0/G1；之后再构建 belief-tree oracle 和训练基线 agent。

## 6. 阶段门状态

- G0：blocked / not passed。当前环境语义、任务覆盖和终止反馈策略仍有缺口。
- G1：blocked / not passed。agent/evaluator 仅数据结构分离，未建立进程级安全边界。
- G2–G5：not started / not passed。尚无 AWIA agent baseline 训练和正式隐藏测试能力结果。

本审计是静态代码与规格对照，不声称上述问题已修复，不声称测试已运行，也不授权合并 main。
