# R2-C2：AR(1) 时间相关噪声与区块长度敏感性审计

**专项工作流：** [r2c2-temporal-noise-audit #3](https://github.com/chenlei-gh/AWIA/actions/runs/49966880432)  
**完整测试工作流：** [tests #130](https://github.com/chenlei-gh/AWIA/actions/runs/49966880476)  
**代码提交：** 1a64b2e1c14ebf52fdd41209d8c3e5dac478fa8b  
**随机种子：** 120–149；每场景 30 seeds  
**噪声相关：** AR(1), rho = 0.7  
**状态：** 实验成功运行；诊断结论为部分支持/未通过时间相关噪声稳健性门槛。

## 1. 目的与设置

检验 R2-C2 的 Gaussian log-square 与 robust log-absolute / Laplace-score 异方差探针，在时间相关噪声下的行为，并比较 IID bootstrap 与 moving-block bootstrap（MBB）区块长度 L=5、10、20。

四个场景：
- Gaussian 同方差；
- Gaussian 异方差；
- Student-t(3) 同方差；
- Student-t(3) 异方差。

脚本只使用变化后的 600 个样本。只有当三个均值结构探针均为 `not_detected` 时，才执行噪声诊断。因此 gate/run rate 是进入噪声探针的比例；后续各状态比例以实际运行的 seed 为分母，不能把未运行样本视为通过。

完整单元测试为 **53 passed**。专项脚本成功输出四种 bootstrap 设置下的全部场景结果。

## 2. 结果

以下各状态比例均以通过前置 gate、实际运行噪声探针的 seed 为分母；gate/run rate 单独列示。

### IID bootstrap

| 场景 | gate/run | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | Robust misspecified | Robust not-detected | Robust inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gaussian 同方差 | 1.00 | 0.00 | 0.60 | 0.40 | 0.00 | 0.87 | 0.13 |
| Gaussian 异方差 | 0.90 | 0.20 | 0.00 | 0.70 | 0.03 | 0.00 | 0.87 |
| Student-t3 同方差 | 1.00 | 0.00 | 0.47 | 0.53 | 0.00 | 0.93 | 0.07 |
| Student-t3 异方差 | 0.90 | 0.10 | 0.00 | 0.80 | 0.00 | 0.00 | 0.90 |

### Moving-block bootstrap

| 场景 | L | gate/run | Gaussian misspecified | Gaussian not-detected | Gaussian inconclusive | Robust misspecified | Robust not-detected | Robust inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gaussian 同方差 | 5 | 1.00 | 0.00 | 0.60 | 0.40 | 0.00 | 0.90 | 0.10 |
| Gaussian 异方差 | 5 | 0.90 | 0.27 | 0.00 | 0.63 | 0.10 | 0.00 | 0.80 |
| Student-t3 同方差 | 5 | 1.00 | 0.00 | 0.23 | 0.77 | 0.00 | 0.97 | 0.03 |
| Student-t3 异方差 | 5 | 0.90 | 0.07 | 0.00 | 0.83 | 0.03 | 0.00 | 0.87 |
| Gaussian 同方差 | 10 | 1.00 | 0.00 | 0.50 | 0.50 | 0.00 | 0.90 | 0.10 |
| Gaussian 异方差 | 10 | 0.87 | 0.27 | 0.00 | 0.60 | 0.10 | 0.00 | 0.77 |
| Student-t3 同方差 | 10 | 1.00 | 0.00 | 0.23 | 0.77 | 0.00 | 1.00 | 0.00 |
| Student-t3 异方差 | 10 | 0.90 | 0.10 | 0.00 | 0.80 | 0.03 | 0.00 | 0.87 |
| Gaussian 同方差 | 20 | 1.00 | 0.00 | 0.57 | 0.43 | 0.00 | 0.93 | 0.07 |
| Gaussian 异方差 | 20 | 0.90 | 0.23 | 0.03 | 0.63 | 0.13 | 0.00 | 0.77 |
| Student-t3 同方差 | 20 | 1.00 | 0.00 | 0.23 | 0.77 | 0.00 | 1.00 | 0.00 |
| Student-t3 异方差 | 20 | 0.90 | 0.20 | 0.03 | 0.67 | 0.07 | 0.00 | 0.83 |

## 3. 解释与限制

1. **稳健方法在同方差重尾噪声下仍表现较好。** Student-t3 同方差场景中，robust not-detected 为 0.93–1.00；Gaussian baseline 为 0.23–0.47。
2. **异方差检出能力不足。** Student-t3 异方差场景中，robust 方法在所有设置下均未形成明确检出，未决率为 0.83–0.90。
3. **区块长度没有呈现单调或稳定改善。** L=5/10/20 的未决率有小幅变化，但不同场景方向不一致。
4. **出现误判风险。** Gaussian 异方差场景中 robust misspecified 为 0.10、0.10、0.13（L=5/10/20），说明时间相关性可能使当前诊断假设失配。
5. **MBB 不能创造信息。** 它改变重采样单位和不确定性估计；在有效样本量有限时，结果可能更保守，也可能因模型假设问题而出现错误分类。不能把区间变宽或状态变化直接解释为更准确。

本实验没有证明 AR(1) 条件下的噪声探针可靠，也没有证明 MBB 优于 IID bootstrap。它只给出了当前实现和参数范围内的压力测试证据。

## 4. 当前裁决

- 保留 robust log-absolute / Laplace-score 作为重尾、偏态和污染噪声下的优先候选。
- 不将其升级为全场景默认诊断器。
- 不将 moving-block bootstrap 视为已经解决时间依赖问题。
- 对时间相关噪声下的异方差诊断，保留 `inconclusive` 是必要的安全行为；不得通过放宽阈值强行提高检出率。

## 5. 后续要求

1. 单独检查残差自相关诊断与 AR 过程估计，区分“噪声相关”与“机制错设”。
2. 测试多个 rho、短记忆与长记忆过程，以及非平稳相关结构。
3. 检验区块长度选择规则，而非只固定 L=5/10/20。
4. 增加时间相关条件下的同方差/异方差校准和误报控制。
5. 在独立种子和至少一种真实时序数据上复核。

**阶段状态：** R2-C2 时间相关噪声压力测试已执行，但该子问题未通过可靠性门槛；继续保持未决，不阻断 BM0 的规格研究。
