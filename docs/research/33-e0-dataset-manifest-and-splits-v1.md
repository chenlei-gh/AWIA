# E0 数据集清单与 IID/OOD 拆分规范 V2

日期：2026-12-20  
状态：实现规格与最小原型；不是已冻结的正式隐藏基准。

## 目标

把“同一规则家族内的新实例泛化”和“未见规则家族泛化”分开，避免单一 hidden-test 分数混合两种不同能力。

## 四个数据拆分

- `train`：训练使用的规则实例，包含一个或多个训练规则家族。
- `validation`：来自训练规则家族、但实例种子不同的验证实例。
- `hidden_test_iid`：来自训练规则家族、但实例身份和种子均未出现在训练/验证中的隐藏实例。
- `hidden_test_ood`：来自训练、验证和 IID 隐藏测试均未出现的规则家族。

数据计划验证全局 instance_id 唯一、同一 family/seed/config 不跨拆分重复、验证和 IID 隐藏测试只使用训练家族、OOD 家族完全隔离。

## 冻结与哈希

`src/awia/e0_manifest.py` 生成 harness-side 清单。每个实例记录拆分名、规则家族、seed、状态/动作/观测维度、探测通道数量和规范化规则 SHA-256。规则摘要覆盖转移表、观测映射、奖励状态、探测映射、干预转移表及所有有限输出域基数；完整清单使用排序键和紧凑 JSON 编码计算 SHA-256。重复规则指纹会被拒绝。

Manifest schema 为 `awia-e0-manifest-v2`。探测通道数量纳入规则配置身份、规则摘要和 manifest entry，避免不同探测配置被错误视为同一实验实例。

清单包含 seed 和规则指纹，属于评估器数据，不应传给 agent。agent-facing 输入仍只应来自 E0Environment 的 AgentView。该设计目前只是数据结构与调用约定，不能替代独立进程、权限隔离或隐藏测试托管。

## API 治理

正式入口为 `E0DatasetPlan`，统一管理 train、validation、hidden_test_iid 和 hidden_test_ood。旧的 `E0SeedSplits` 与 `E0FamilySplits` 仅作为迁移期兼容接口，并在调用时发出 `DeprecationWarning`；新实验、正式 manifest 和评估代码不得依赖这两个旧接口。待全仓引用迁移完成后，再单独移除旧接口。

## 结构不可变性与隔离边界

E0Rule 的嵌套规则表要求使用 tuple/tuple-of-tuples，奖励状态要求使用 frozenset；E0RuleSchedule 的事件序列和 E0DatasetPlan 的拆分序列也要求使用 tuple。这样可以避免冻结 dataclass 仅冻结外层、内部 list/dict 仍可被原地修改，从而使构造时的一次性验证失效。

这只是进程内数据结构约束，不是安全隔离。当前 E0Environment 仍持有公开规则对象、调度对象和评估器方法；同一 Python 进程内的恶意 Agent 仍可能通过对象反射或引用访问评估器状态。G0/G1 仍不得通过，直到 Agent 与 evaluator 的执行边界、序列化协议和泄漏测试完成。

## 当前限制

1. 仅有三个合成规则模板，OOD 结果不能代表广泛的组合泛化。
2. 哈希保证内容可核验，不保证任务难度匹配或规则族代表性。
3. 尚未实现正式 benchmark release/version lifecycle、签名和不可变存储。
4. 尚未加入 abstain 评分、任务可解性校准和 episode 内机制变化。
5. 清单测试验证生成和拆分规则，不是模型能力实验。

## 通过标准建议

- 对同一计划重复构建得到字节级一致的 JSON 和 manifest hash。
- 修改任意规则参数、实例归属或拆分后 hash 改变。
- IID/OOD 拆分满足预注册的家族边界。
- agent 进程无法读取 manifest、seed、rule fingerprint 或 evaluator records。
- 多随机种子覆盖和任务可解性审计完成后，才冻结正式 E0 benchmark。
