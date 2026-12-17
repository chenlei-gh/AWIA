# R2-C2：非高斯噪声稳健性压力测试

**专项 CI：** r2c2-noise-robustness-audit run #5  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49961733732  
**代码提交：** 66bb7a6699dd46ca723499324b0800b1b5ea02de  
**状态：** PASS；45 项单元测试通过；8 个场景 × 30 seeds。

## 1. 新增噪声生成器

支持三类机制噪声：
- Gaussian：标准正态；
- Laplace：以目标标准差缩放，峰度约为 6；
- Student-t(3)：标准化为单位方差，重尾且第四阶矩不存在。

传感器测量噪声仍独立保持 Gaussian；本轮压力测试只改变潜在机制噪声分布。噪声分布是生成器真值，不会作为字段传给诊断探针。30-seed 流中所有审计段仍严格使用 post-change regime。

## 2. 结果矩阵

| 场景 | seeds | noise probe run | noise misspecified | overall misspecified | overall inconclusive |
|---|---:|---:|---:|---:|---:|
| Gaussian homoskedastic | 30 | 1.00 | 0.00 | 0.00 | 0.23 |
| Gaussian heteroscedastic | 30 | 0.80 | 0.70 | 0.70 | 0.30 |
| Laplace homoskedastic | 30 | 1.00 | 0.00 | 0.00 | 0.77 |
| Student-t(3) homoskedastic | 30 | 1.00 | 0.00 | 0.00 | 0.80 |
| Student-t(3) heteroscedastic | 30 | 0.97 | 0.30 | 0.30 | 0.70 |

前五项高斯结果来自同一四探针审计基线；后两项和 Student-t(3) heteroscedastic 为新增压力测试。

## 3. 结论

1. **重尾同方差误报低，但未决很高。** Laplace 与 Student-t(3) 同方差控制没有被 overall 标成 misspecified（0/30），但 77%/80% 的样本仍处于 inconclusive。这不是通过：模型没有足够证据判断噪声机制。
2. **重尾异方差检出不足。** Student-t(3) 异方差场景中噪声探针执行率 0.97，但 overall 明确检出率仅 0.30，未决率 0.70。
3. **当前噪声探针依赖分布假设。** 它在 log(residual²) 空间做回归，并使用 Gaussian log-square 偏差修正，再以 Gaussian quasi-NLL 比较方差模型。不能把它描述为分布无关诊断。

## 4. 当前状态

R2-C2 的“已观测父变量遗漏”探针在指定的线性高斯合成场景得到 30/30 检出；但噪声诊断只在高斯异方差场景获得 0.70 overall 检出，而且重尾异方差仅 0.30。R2-C2 整体仍为**部分支持**，噪声稳健性门未通过。

## 5. 下一步

比较两类噪声估计器：
- 现有 Gaussian log-square residual variance；
- log-absolute residual / robust scale shape estimator。

必须在相同随机种子、相同训练/验证切分和相同噪声场景下配对评估；报告检测率、假阳性、未决、not_run、验证损失与计算成本。若稳健估计器提高检出但显著增加高斯控制误报，不接受该改进。


## 后续稳健估计器比较

当前 log-square/Gaussian NLL 与 robust log-absolute/Laplace score 的五场景配对结果见 [实验 34](34-r2c2-robust-scale-comparison.md)。后者在本轮 Student-t(3) 异方差检出提高到 0.60，但 Gaussian 异方差略降至 0.67；保留为并行候选，尚不作为默认算法。
