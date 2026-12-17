# R1-D：环境变化与干预非依从结果

**CI：** GitHub Actions run #90  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49946527709  
**测试提交：** 0b8438d979ba0fb0cbdc8e6003cca5e7eab1c637  
**状态：** PASS

## 子实验 A：环境分布变化、机制不变

A 的分布均值从 0 变化为 3；B 的自然方程仍为 B=2A；C 的真实机制始终为 C=3B。

| seeds | 最终选择 B 比率 | 平均父变量切换次数 | 固定 B latent MSE | 修订模型 latent MSE |
|---:|---:|---:|---:|---:|
| 30 | 1.00 | 0.00 | 0.0026 | 0.0026 |

**结论：** 在该线性、高斯、100% 依从的受控设置下，纯 A 分布均值变化没有触发错误父集修订，两个模型预测误差相同。

## 子实验 B：随机分配与实际执行非依从

随机分配概率 0.5；分配组中实际执行干预的概率 0.6；实际执行时 B 从 Normal(2,1) 抽取，结果机制仍为 C=3B。

| seeds | assignment rate | compliance among assigned | actual intervention rate | first stage | reduced form | Wald estimate | 错误假设完全依从的估计 | B-parent selection rate |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | 0.50 | 0.596 | 0.298 | 1.204 | 3.611 | 2.999 | 1.805 | 1.00 |

其中：
- first stage = E[B|Z=1] − E[B|Z=0]；
- reduced form = E[C|Z=1] − E[C|Z=0]；
- Wald estimate = reduced form / first stage；
- 最后一列中的朴素估计 = reduced form / 目标处理均值差 2.0，错误假设所有分配者都实际接受了处理。

**结论：** 约 50% 的样本收到分配，但实际执行的总比例只有 29.9%。Wald 估计约 2.999，恢复了生成器设定的处理斜率 3；把 assignment 当成完全执行会得到约 1.796 的偏差估计。模型在这一数据设置下均选择 B，但这不表示当前模型已经具备工具变量估计能力；IV 指标由实验脚本作为协议诊断计算。

## 架构决策影响

数据记录必须拆分：
- assignment：被随机分配的处理；
- received/compliance：实际接受的处理；
- treatment value：实际处理值；
- environment/context：数据生成环境；
- mechanism：生成结果的真实机制及其版本。

如果实验协议只记录 assignment，系统可能把未执行的实验当作有效干预，进而高估识别证据。若实际处理值可测量，则还必须区分分配效应、处理接受效应及其识别假设。

## 有效性边界

- 环境子实验只改变 A 的均值；
- 非依从子实验是连续处理、随机分配、部分依从的线性设置；
- Wald 解释依赖随机分配、排除限制、单调性、第一阶段相关性等假设；
- 未测试排除限制违背、干预溢出、选择偏差和依从者效应异质性；
- 30 seeds 是受控重复，不构成一般实验设计保证。

## 阶段状态

R1-D 执行和语义测试通过。该实验不抵消 R1-B 的隐藏混杂失败或 R1-C 的函数错设失败；R1 整体阶段门仍需按 R1-E 统一矩阵评估。
