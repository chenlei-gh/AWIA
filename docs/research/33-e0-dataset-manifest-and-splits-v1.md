# E0 数据集清单与 IID/OOD 拆分规范 V1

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

`src/awia/e0_manifest.py` 生成 harness-side 清单。每个实例记录拆分名、规则家族、seed、状态/动作/观测维度和规范化规则 SHA-256；完整清单使用排序键和紧凑 JSON 编码计算 SHA-256。重复规则指纹会被拒绝。

清单包含 seed 和规则指纹，属于评估器数据，不应传给 agent。agent-facing 输入仍只应来自 E0Environment 的 AgentView。该设计目前只是数据结构与调用约定，不能替代独立进程、权限隔离或隐藏测试托管。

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
