# R2-C：候选函数族覆盖与模型错设诊断

## 问题

当前候选空间只有 A/B 父变量和 linear/quadratic 函数族。候选中的最优模型并不自动证明候选空间足以解释数据。R2-C 第一项工作是用独立验证样本测试最大候选函数族是否仍留下可系统改善的误差。

## 方法

在最近 100 个样本中按时间切分：前 70% 用于拟合，后 30% 只用于验证。训练段分别拟合 degree-2 基准和 degree-3 诊断 probe；验证段计算逐样本平方损失差，并进行 500 次 paired bootstrap。

若相对验证 MSE 改善的 bootstrap 95% 下界超过 10%，标记 `misspecified`；若上界低于 10%，标记 `not_detected`；其余标记 `inconclusive`。

三次 probe 不进入当前候选搜索，只作为诊断探针。此项检查的是“在当前候选父变量上是否需要三次多项式项”，不能证明其他函数、交互、变量或潜变量都不存在。

## 实验设计

30 seeds 分别运行：
1. quadratic covered：真实机制为 B→C 二次函数，候选空间包含该机制；
2. cubic outside grid：真实机制为 B→C 三次函数，候选空间不包含该机制。

模型先在 A/B × linear/quadratic 中选择父变量，再对所选父变量执行二次基准 vs 三次 probe 的 held-out audit。明确 misspecified 的 audit 被映射到 causal status 的 model_misspecified。

## 既有方法基础

Ramsey RESET 是已有的函数形式错设检验，通过在回归中加入拟合值高次项检查遗漏非线性；它不会自动指出缺失的具体函数，也不能单独识别新的因果变量。AWIA 此处采用 degree-3 probe、时间留出验证及 paired bootstrap，属于诊断流程组合，不宣称原创 RESET 原理。

参考：
- Statsmodels RESET API：https://www.statsmodels.org/stable/generated/statsmodels.stats.diagnostic.linear_reset.html
- Statsmodels 回归诊断概述：https://www.statsmodels.org/stable/diagnostic.html
- RESET 的局限说明：https://panelbox.readthedocs.io/en/latest/diagnostics/specification/reset/

## 边界

仅一个 cubic probe、一个目标变量、A/B 两个父候选及线性高斯噪声。未测试遗漏变量、交互项、异方差、非高斯噪声、时滞、反馈、多变量父集或潜变量。not_detected 只代表当前 probe 未检测到超过阈值的改善，并非普遍模型充分性证明。


## CI #106 结果

- quadratic covered：30 seeds 中 misspecified rate 0.00，not_detected 0.87，inconclusive 0.13；平均相对 MSE 改善 -0.118，平均区间 [-0.316, 0.062]。
- cubic outside current grid：30 seeds 中 misspecified rate 1.00；平均二次基准验证 MSE 55.8158，三次 probe MSE 0.0031；平均相对改善 1.000，平均区间 [0.999, 1.000]。
- 脚本已增加 parent consensus guard；若父变量未决，不会默认选 B 做覆盖审计，而是保留 inconclusive/unidentified。
完整数字见实验 28。


## 状态语义保护

覆盖审计只在 raw parent consensus 唯一时执行。若候选父变量未决，则不做隐式 tie-break，不默认选 B，而是返回 inconclusive/unidentified。这避免用候选枚举顺序制造诊断前提。
