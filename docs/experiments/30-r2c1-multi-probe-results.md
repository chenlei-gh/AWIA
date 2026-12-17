# R2-C1：多探针模型适配性审计结果

**专项 CI：** r2c1-multi-probe-audit run #2  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49959260278  
**代码提交：** 9e2abb589d08b3748d70dd4ef316bda84308634e  
**状态：** PASS；39 项单元测试通过，多探针脚本完整执行。

## 1. 结果矩阵

30 seeds/场景，变化后样本 600 个；70% 时间前缀训练、30% 时间后缀验证。三个探针的区间采用 confidence_level=1-0.05/3，即约 98.33% 双侧 bootstrap 区间。

| 场景 | unique parent | polynomial misspecified | interaction misspecified | noise probe run | noise misspecified | overall misspecified | overall inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|
| quadratic covered | 1.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.23 |
| interaction omitted | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 1.00 | 0.00 |
| heteroscedastic noise | 1.00 | 0.00 | 0.00 | 0.87 | 0.77 | 0.77 | 0.23 |
| linear homoskedastic control | 1.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.23 |

## 2. 关键发现

**均值函数探针：**
- 当前二次候选已覆盖的场景中，高阶函数 probe 没有将其标记为 misspecified。
- 交互项遗漏场景由 A×B interaction probe 30/30 检出。
- 本轮没有把交互遗漏错误地归为父集 A/B 变化；它被标为候选均值结构不充分。

**噪声方差探针：**
- 噪声探针只在 polynomial 与 interaction 两个均值探针都为 not_detected 时执行。
- 异方差场景中 26/30 满足执行条件；其中 23/30 全体样本被明确标记为 noise misspecified，另外 7/30 总体保留未决。
- 线性同方差控制和二次 covered 控制均未被错误标记为 misspecified（0/30）；但各有 23% 保留 inconclusive，不能把未决率隐去。

## 3. 必须保留的边界

1. **这不是通用因果发现。** 三类探针仅检验预先指定的三种缺口：degree-3 多项式项、A×B 交互项、方差随单个 parent 绝对值变化。
2. **检测功效并不一致。** 交互遗漏检出率 100%；异方差总体明确检出率 77%，另有 23% 未决。
3. **条件噪声判断依赖均值层。** #1 轮无条件运行噪声探针时，交互错设场景有 33% 被噪声探针误报。现版本只有在均值探针通过后才运行噪声审计；均值未决/错设时噪声状态为 not_run。
4. **多重检验修正是近似。** 使用 Bonferroni 风格区间分配，但 bootstrap 仍依赖验证样本代表性；这不构成无条件严格的 family-wise error 保证。
5. **未覆盖问题：** 多变量遗漏、其他非线性函数族、异方差的其他函数形式、重尾/非高斯噪声、序列相关、反馈和潜变量。

## 4. 作废结果记录

- CI #109：异方差正对照在小样本下为 inconclusive；不构成通过证据。
- CI #110：扩大样本后仍未通过原直接方差回归；促成 log-residual variance estimator 修订。
- CI #111：单元测试通过，但多探针脚本错误使用 stream[100:]，混入 500 个旧机制样本；该轮四场景总体比率全部作废。
- 专项 CI #1：切片边界修正后发现均值交互遗漏会污染无条件噪声探针；促成噪声诊断门控。
- 专项 CI #2：使用 stream[600:]、均值探针先行的版本，结果见本报告，作为当前有效数据。

## 5. 决策

R2-C1 **部分支持**：
- 候选外交互项可在当前受控场景中被单独检测；
- 条件异方差探针在当前设定下有 77% 明确检出率、0/30 同方差控制误报；
- 仍有 23% 未决，且探针覆盖范围狭窄。

下一阶段 R2-C2 应扩展变量遗漏、重尾/非高斯噪声、时间相关和多环境校准；不能把三探针结果升级为“模型适配性已解决”。
