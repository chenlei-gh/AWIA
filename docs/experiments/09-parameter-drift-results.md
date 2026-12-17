# 参数漂移负对照：初始结果记录

**日期：** 2026-12-17  
**代码提交：** `79d02dc48f1d23ef21bdbeb2f5e7ef151ffd45f0`  
**CI：** [GitHub Actions run #24](https://github.com/chenlei-gh/AWIA/actions/runs/49944231069)  
**状态：** 30 seeds; tests and benchmark smoke runs passed

## 1. 结果

| seeds | fixed-parent MSE | candidate-revision MSE | final B selection rate | decisive false structure rate |
|---:|---:|---:|---:|---:|
| 30 | 0.1722 | 0.1722 | 1.00 | 0.00 |

“Decisive false structure”指最终选择 A 且 A/B 两候选 BIC gap ≥ 2.0。该阈值仅为本实验的操作阈值。

## 2. 解释

在真实父变量始终为 B、只有系数从 3 变为 2 的场景中：
- 参数-only 模型通过更新系数适应变化；
- 候选修订模型在 30 个 seeds 中均保留 B；
- 没有出现达到预设证据阈值的错误结构切换；
- 两者变化后预测误差相同。

这是一个必要的负对照：当前候选机制比较器至少没有在这个简单参数漂移设置中把变化误判为结构变化。

## 3. 限制

该结果不能证明结构变化分类器普遍可靠。候选集合仅含 A/B，变量已知，模型为线性，且使用随机 do(B)。还没有覆盖隐藏混杂、非线性、测量噪声变化、突变与渐变混合、候选集遗漏等困难情况。

下一步应加入观测过程变化和隐藏混杂，重点测量错误结构修订率及不确定性校准。
