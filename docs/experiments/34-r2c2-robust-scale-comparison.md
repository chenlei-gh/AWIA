# R2-C2：Gaussian 与稳健尺度噪声探针配对比较

**专项 CI：** r2c2-robust-scale-comparison run #6  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49962522902  
**代码提交：** 4c5723458b2d3dc53f98218714755acfc7494d35  
**状态：** PASS；47 项单元测试通过；五场景 × 30 seeds 完成。

## 1. 比较对象

- **Gaussian log-square**：当前方案；拟合 log(residual²)，使用 Gaussian log-chi-square 偏差常数，并以 Gaussian quasi-NLL 做验证集配对比较。
- **Robust log-absolute**：候选方案；拟合 log|residual| 的尺度形状，将训练尺度归一到训练残差的 mean absolute value，再用 Laplace 型绝对残差评分验证。平方残差不进入验证损失，因此对 Student-t(3) 的极端残差更不敏感。

两个方法使用同一组 seeds、相同 post-change 600 样本、相同 70/30 时间切分、相同 mean-probe gate 和相同 300 次 paired bootstrap。四类探针的置信水平统一为 1-0.05/4；最小验证改善门槛均为 0.02。

## 2. 配对结果

表格中比例的分母均为 30 seeds。噪声探针只有在三个均值层诊断全部通过后才运行；未运行的比例由 gate/run rate 表示。

| 场景 | gate/run rate | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | Robust misspecified | Robust not-detected | Robust inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gaussian homoskedastic | 1.00 | 0.00 | 0.73 | 0.27 | 0.00 | 0.97 | 0.03 |
| Gaussian heteroscedastic | 0.80 | 0.70 | 0.00 | 0.10 | 0.67 | 0.00 | 0.13 |
| Laplace homoskedastic | 1.00 | 0.00 | 0.33 | 0.67 | 0.00 | 0.90 | 0.10 |
| Student-t(3) homoskedastic | 1.00 | 0.00 | 0.20 | 0.80 | 0.00 | 0.90 | 0.10 |
| Student-t(3) heteroscedastic | 0.97 | 0.27 | 0.00 | 0.70 | 0.60 | 0.00 | 0.37 |

## 3. 解释

**稳健尺度候选的优势：**
- Student-t(3) 异方差明确检出从 0.27 提升到 0.60，即 8/30 提升到 18/30；
- Laplace 同方差明确标记 not_detected 从 0.33 提升到 0.90；
- Student-t(3) 同方差 not_detected 从 0.20 提升到 0.90；
- 五个测试场景中，两种方法均没有把同方差控制标记为 misspecified（0/30 false-positive）。

**不能忽略的代价：**
- Gaussian 异方差下原方法检出 0.70，稳健方法 0.67，稳健方法少检出 1/30；该方法不是所有分布下都更强。
- Student-t(3) 异方差仍有 0.37 未决，且 0.03 因均值探针未通过而 not_run。
- 结果依赖当前线性均值模型、单一父变量尺度函数和独立验证样本；绝不构成分布无关定理。

## 4. 决策

**保留 robust log-absolute 作为并行候选，不替换现有 Gaussian 版本。** 在当前五场景中，它显著降低重尾同方差场景的未决率并提高 Student-t(3) 异方差检出，同时保持本轮控制场景 false-positive 为 0/30；但 Gaussian 异方差性能略低，Student-t(3) 异方差仍有较高未决。

下一步应做独立随机种子复验、更多重尾/偏态/污染分布、尺度函数变化、时间相关和跨环境测试；并比较二者计算成本。只有在独立复验中没有牺牲高斯任务的同时稳定改善重尾表现，才考虑默认采用稳健版本。


## 独立种子复验

首轮使用 seeds 0–29。下一步专项工作流固定使用 seeds 30–59；不改变噪声生成器、训练/验证切分、均值层 gate、bootstrap 次数和判定门槛。只有在独立 cohort 中同样表现出较低误报和较高重尾异方差检出，才进一步考虑默认路由。


## 独立复验（seeds 30–59）

独立复验由 [CI run #7](https://github.com/chenlei-gh/AWIA/actions/runs/49963578596) 执行，配对结果见 [实验 35](35-r2c2-robust-scale-replication.md)。Student-t(3) 异方差稳健检出率为 0.63、Gaussian baseline 为 0.20；Gaussian 异方差稳健检出略低（0.70 对 0.77）。因此稳健方法进入后续偏态/污染/时序测试，但不立即替代 Gaussian baseline。


## 新噪声家族验证

seeds 60–89 对 skewed-exponential 和 contaminated-Gaussian 噪声的同/异方差对照见 [实验 36](36-r2c2-skewed-contaminated-noise.md)。稳健方法在本轮四个新场景均无 false-positive；但污染高斯异方差仍有 0.40 未决，不可宣称问题已解决。
