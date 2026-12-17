# R2-C2：偏态与污染噪声下的稳健尺度探针验证

**专项 CI：** r2c2-robust-scale-comparison run #8  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49964376573  
**代码提交：** 7602654bcc6a5a2872b475224aba24dac01f7f6d  
**随机种子：** 60–89（30 seeds/场景）  
**状态：** PASS；49 项测试通过；9 个场景完成配对审计。

## 1. 本轮新增噪声家族

- **Skewed exponential：** 采用 Exp(1)-1，均值为 0、方差为 1，具有正偏；
- **Contaminated Gaussian：** 95% N(0,0.5²) 与 5% N(0,15.25) 混合，总方差标准化为 1，模拟少量大幅异常值。

每种噪声分别测试同方差和随 |B| 变化的异方差；噪声机制仍不向诊断算法泄漏 distribution 标签。

## 2. 配对结果

所有比例分母为 30 seeds。gate/run rate 表示三个均值探针全部通过后实际运行噪声探针的比例；not_run 不计为通过或失败。

| 场景 | gate/run rate | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | Robust misspecified | Robust not-detected | Robust inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gaussian homoskedastic | 1.00 | 0.00 | 0.90 | 0.10 | 0.00 | 1.00 | 0.00 |
| Gaussian heteroscedastic | 0.73 | 0.73 | 0.00 | 0.00 | 0.70 | 0.00 | 0.03 |
| Laplace homoskedastic | 1.00 | 0.00 | 0.47 | 0.53 | 0.00 | 0.90 | 0.10 |
| Student-t(3) homoskedastic | 1.00 | 0.00 | 0.20 | 0.80 | 0.00 | 0.93 | 0.07 |
| Student-t(3) heteroscedastic | 0.80 | 0.23 | 0.00 | 0.57 | 0.63 | 0.00 | 0.17 |
| Skewed exponential homoskedastic | 1.00 | 0.00 | 0.20 | 0.80 | 0.00 | 0.97 | 0.03 |
| Skewed exponential heteroscedastic | 0.67 | 0.53 | 0.00 | 0.13 | 0.67 | 0.00 | 0.00 |
| Contaminated Gaussian homoskedastic | 1.00 | 0.03 | 0.07 | 0.90 | 0.00 | 0.77 | 0.23 |
| Contaminated Gaussian heteroscedastic | 0.73 | 0.13 | 0.00 | 0.60 | 0.33 | 0.00 | 0.40 |

## 3. 关键观察

1. **偏态同方差：** 稳健方法 not-detected 为 0.97，原方法仅 0.20；未见稳健方法把同方差判成 misspecified。
2. **偏态异方差：** 稳健方法检出 0.67，高于原方法 0.53；本轮 gate 通过率 0.67，运行后的样本全部明确检出。
3. **污染同方差：** Gaussian baseline 有 1/30 被误判为 misspecified、只有 2/30 明确 not-detected，且 27/30 未决；稳健方法 0/30 误报、23/30 明确 not-detected。
4. **污染异方差：** 稳健方法检出 0.33，高于原方法 0.13，但仍有 0.40 未决；不是充分检测能力。
5. **高斯异方差控制：** 稳健方法检出 0.70，略低于 Gaussian baseline 的 0.73；没有出现稳健估计器对所有场景都更强的证据。

## 4. 当前裁决

稳健 log-absolute / Laplace-score 方法在重尾、偏态和污染分布上持续优于 Gaussian log-square baseline，且在本轮同方差控制中没有 false-positive。它已成为 R2-C2 的**优先候选**，但仍不宣布为最终默认算法。

后续必须验证：
- 时间相关与自相关噪声；
- 尺度不是单调函数或同时依赖多个父变量；
- 尾部混合比例随输入变化；
- 真实传感器/工程数据上的分布漂移；
- 计算成本、校准和长期持续性。
