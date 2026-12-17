# R2-C2：稳健噪声尺度估计器独立种子复验

**专项 CI：** r2c2-robust-scale-comparison run #7  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49963578596  
**代码提交：** 3794c00670e5e5a64d829a05883348c5cac60a89  
**独立随机种子：** 30–59（每场景 30 seeds）

本轮固定算法、噪声生成器、样本量、均值层 gate、训练/验证切分、300 次 paired bootstrap 和阈值，只改变随机种子区间。CI 专项工作流在此之前重新运行了 8 场景噪声基线，单元测试及脚本均成功。

## 1. 复验结果

| 场景 | gate/run rate | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | Robust misspecified | Robust not-detected | Robust inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gaussian homoskedastic | 1.00 | 0.00 | 0.73 | 0.27 | 0.00 | 0.97 | 0.03 |
| Gaussian heteroscedastic | 0.80 | 0.77 | 0.00 | 0.03 | 0.70 | 0.00 | 0.10 |
| Laplace homoskedastic | 1.00 | 0.00 | 0.33 | 0.67 | 0.00 | 0.93 | 0.07 |
| Student-t(3) homoskedastic | 1.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.83 | 0.17 |
| Student-t(3) heteroscedastic | 0.87 | 0.20 | 0.00 | 0.67 | 0.63 | 0.00 | 0.23 |

## 2. 与首轮 seeds 0–29 的对照

| 指标 | 首轮 0–29 | 独立复验 30–59 |
|---|---:|---:|
| Student-t(3) hetero：Gaussian probe 检出 | 0.27 | 0.20 |
| Student-t(3) hetero：Robust probe 检出 | 0.60 | 0.63 |
| Laplace homo：Robust not-detected | 0.90 | 0.93 |
| Student-t(3) homo：Robust not-detected | 0.90 | 0.83 |
| Gaussian hetero：Gaussian probe 检出 | 0.70 | 0.77 |
| Gaussian hetero：Robust probe 检出 | 0.67 | 0.70 |

Student-t(3) 异方差提升重复出现：稳健方法分别检出 18/30 和 19/30；Gaussian 方法分别检出 8/30 和 6/30。重尾同方差下，稳健方法的 not-detected 比例也在两个独立 cohort 中明显高于 Gaussian baseline。

## 3. 判断

1. **重尾收益可复现。** Student-t(3) 异方差检出提升在两个不重叠 seed cohort 中重复，不是首轮 0–29 的偶然现象。
2. **稳健方法不是全面更优。** Gaussian heteroscedastic 下 robust 检出率仍比 Gaussian baseline 低 0.03–0.07。
3. **无误报仍需保留样本边界。** 两轮的同方差控制均未见 misspecified，但当前只有 60 个 seed/噪声家族，不能声称总体假阳性概率已被严格控制。
4. **not_run 与 inconclusive 必须分开。** Gaussian/Student-t 异方差在 gate 未通过的样本不进入噪声探针，不能把这些样本解释成噪声探针检测结果。

## 4. 阶段决策

稳健 log-absolute estimator 进入下一轮偏态、污染/混合噪声和时间相关测试，作为优先候选；Gaussian log-square estimator 继续保留为对照。暂不宣布最终默认算法。


## 新噪声家族扩展

独立种子复验后，生成器和比较脚本增加两类误差：
- skewed_exponential：中心化指数噪声（正偏、单位方差）；
- contaminated_gaussian：95% 小方差核心 + 5% 大方差污染成分，总方差标准化为 1。

专项 CI #8 将用 seeds 60–89 对两种分布的同方差和异方差场景做 Gaussian/robust 配对比较。它们不属于独立种子 30–59 的既有结果，必须单独报告。


## 追加：偏态与污染噪声结果（seeds 60–89）

见 [实验 36](36-r2c2-skewed-contaminated-noise.md)。新增两种噪声家族后，稳健方法在偏态指数和污染高斯的异方差场景均高于 Gaussian log-square baseline；在同方差场景也减少了未决状态。本轮 49 项测试全部通过。
