# E0 确定性机制变化调度原型说明 V0.1

日期：2026-12-20  
状态：确定性 schedule 已接入 E0Environment；新增环境级测试已写入，但集成后的测试尚未执行。  
关联：研究规格 35、决策 D-039、假设 H-18/H-19。

## 1. 本轮实现范围

新增 `src/awia/e0_shifts.py`，提供 evaluator/harness 侧的确定性机制变化基础对象：

- `rule_digest(rule)`：对 E0Rule 的转移表、观测映射、奖励状态和 probe maps 做规范化 JSON SHA-256。
- `E0ShiftEvent`：定义零基 onset_step、变化分量、变化前规则和变化后规则。
- `E0RuleSchedule`：保存初始规则与按 onset 排序的突变事件，提供 `rule_at(step)`。
- `E0ChangeLabel`：由 schedule 生成 evaluator-only 真实变化标签，含 onset、变化类型和前后机制摘要。

本切片支持三类确定性突变：
1. `transition_structure`：确定性转移表发生变化；在当前单后继确定性表示中，这对应支持集变化。
2. `observation_mapping`：只改变 observation_map。
3. `reward_objective`：只改变 reward_states。

所有事件校验状态数、动作数和 probe channel 数不变，并要求 probe maps 固定。每种 shift 都验证其余机制分量不变。事件按零基 action step 生效：onset_step=k 表示 step k 的动作使用新机制。

## 2. 明确未实现的内容

- 已通过 E0Environment 的可选 schedule 参数接入运行时；每个零基 action step 使用对应 active rule，step 边界后的 AgentView 使用新规则的 observation mapping。
- 尚未实现随机转移核，因此没有 transition-parameter shift。
- 尚未实现渐变、通知条件、变化检测、变化类型预测、适应策略或恢复指标。
- evaluator labels 仍由环境的 evaluator accessor 返回；尚未建立独立 evaluator 进程或权限隔离。不得把 E0Environment/evaluator accessor 暴露给 agent。
- 目前 schedule 通过完整 before/after E0Rule 对象构造，后续集成时必须确保这些对象不进入 AgentView 或 agent 可访问命名空间。

## 3. 测试覆盖（待执行）

新增 `tests/test_e0_shifts.py`，覆盖：
- 三类确定性变化的合法构造；
- 各变化类型拒绝混入无关分量变化；
- 零基 onset 边界和确定性重复；
- 多事件链式规则一致性与重复 onset 拒绝；
- evaluator label 和稳定 digest；
- 负 step / onset 拒绝；
- AgentView 字段契约不因 schedule 类型改变。

在运行时集成前，原有 11 个用例曾在隔离兼容性 harness 中通过；该 harness 使用最小 E0Rule/AgentView 契约桩，不是仓库真实运行环境。随后新增 3 个环境级测试（当前 12 个 test 函数，含参数化子用例共 14 个 pytest case），但集成后的测试尚未执行。原有 E0 测试尚未与本模块一起运行，仓库完整测试套件也未运行。本轮没有训练 agent、运行 hidden test 或验证 G0/G1。

## 4. 下一步

1. 执行集成后的 E0 shift 测试与原有 E0 测试，重点核验延迟反馈、reset 和 AgentView 隔离。
2. 将 evaluator accessor 移至可信 harness 边界，不能让 agent 进程访问 E0Environment 对象。
3. 设计并实现随机转移核，严格分离 support 与 probability，再实现参数变化。
4. 增加渐变/通知/稳定与噪声负对照，并建立可识别性自动审计。
5. 最后才加入检测器基线和变化后适应比较。
