# R2-B：父集与函数族正交修订模型

## 研究目的

将 R1-C 暴露的函数族错设与父集变化混淆问题，转化为可验证的修订能力。当前候选空间限定为父变量 A/B、函数族 linear/quadratic；每个候选独立拟合参数，并基于同一个滚动窗口上的 BIC 比较。

BIC 差值不超过 2.0 的模型全部保留为 supported candidates。该阈值仅为工程诊断设定，不是普适显著性界限或后验概率。

## 核心状态

MechanismFit 保存父变量、函数族、系数、RSS、BIC 和样本数。MechanismFamilyRevisionModel 分别维护 parent_consensus、function_consensus、supported_fits、parent_revision_count 和 function_revision_count。

Consensus 是有界候选空间内的预测候选共识，不是因果识别结论。若 A/B 在观察数据中等价，parent_consensus 保持 None，而不是强制 tie-break。

## 实验

每个子实验 30 seeds，窗口 100，最小拟合样本 20：

1. 非线性函数变化：B 父集保持不变，C 从线性变为二次。
2. 真实结构变化：C 从 B 父集切换为 A 父集，函数仍线性，且存在 do(B) 随机干预。
3. 观察等价：无 do(B)，B=2A，父变量身份不可由观察数据区分。

## 通过标准

- 非线性变化：最终 parent consensus 仍为 B，function consensus 为 quadratic；父集修订次数显著少于 R1-C 线性候选控制。
- 结构变化：最终 parent consensus 为 A，function consensus 为 linear。
- 观察等价：parent consensus 必须保持 None，不能用模型枚举顺序制造因果方向结论。

## 边界

该模型不是开放式因果发现器。它不含潜变量、不学习新变量，函数族只有线性/二次，父候选只有 A/B。它只验证父集与函数族分开建模这一有限计算原则。


## 首轮 CI 结果

GitHub Actions run #98：非线性场景父集 B 保持率 1.00、最终 quadratic 率 1.00、父集修订 0.00、函数族修订 1.67；真实结构变化最终 A-parent 率 1.00、最终 linear 率 0.97、父集修订 1.00、函数族修订 2.73；观察等价父变量未决率 1.00、linear-family consensus 率 0.87。固定线性 B 基线 latent MSE 85.7624，机制族模型 latent MSE 6.5385。

R2-B 当前为部分支持，稳定性仍需阈值敏感性分析。


## R2-B1 阈值敏感性结论

CI #99 比较 delta={2,4,8}，20 paired seeds。delta=2 的变化前 linear consensus 率 0.80，B→A 结构变化后 linear consensus 率 1.00；delta=8 虽将函数族修订次数降为 0，但变化前和结构变化后的 linear consensus 率都降为 0。故保留 delta=2，不以扩大未决区间换取表面稳定。完整矩阵见实验 24。
