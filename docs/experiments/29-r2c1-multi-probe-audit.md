# R2-C1：多探针模型适配性诊断

## 目标

将 R2-C 的单一 degree-3 probe 扩展为四类诊断：
1. 多项式高阶项：degree-2 baseline vs degree-3 probe；
2. 交互项：A/B 二次加性基准 vs 增加标准化 A×B 项；
3. 噪声模型：常数方差 vs 随 |parent| 变化的对数方差二次模型；仅在所有均值探针通过后运行。
4. 额外父变量：所选单父模型 vs 加入另一个已观测变量的增量项。

三类诊断分别输出 misspecified、not_detected、inconclusive。噪声诊断针对条件方差，不得被解释为均值因果结构变化。

## 多重探针控制

同一数据集上运行四类探针时，分别使用 confidence_level = 1 - 0.05/4 的 bootstrap 区间。这是 Bonferroni 风格的保守分配；bootstrap 本身的近似误差、验证样本依赖和探针相关性意味着它不是无条件严格的 family-wise error 保证。报告中必须同时给每个探针和 overall status，不能只报一个综合状态。

## 合成场景

每场景 30 seeds，变化后审计段 600 样本（70% 训练、30% 验证）：
- quadratic covered：候选空间包含的二次均值机制；
- additional parent omitted：C=3B+0.8A+noise，但当前机制候选仅允许一个父变量；
- interaction omitted：C 同时依赖 B 和 A×B，当前单父变量候选与无交互诊断未包含交互；
- heteroscedastic noise：均值 C=3B 不变，但噪声标准差随 |B| 增长；
- linear homoskedastic control：线性均值、常数噪声负对照。

## 验收指标

- 已知错设机制下相应 probe 的检出率；
- covered/homoskedastic 控制下各 probe 与 overall 的误报率；
- unique parent rate 与 inconclusive rate；
- 诊断状态不得把异方差误标成“父集结构改变”；
- 所有探针只用训练段估计，在时间留出验证段计算改善；
- 4 个 probe 的 confidence_level 设为 1-0.05/4，即约 98.75% 双侧区间（Bonferroni 风格分配）。

## 边界

这不是完整的模型适配性证明，也不是一般因果发现。A×B interaction probe 的加性基准显式包含 A 和 B 的主效应，仅用于检验交互项遗漏；噪声模型在训练残差的 log-square 空间拟合随单个 parent 绝对值变化的方差曲线，并使用高斯 log-square 偏差修正；未覆盖变量遗漏、任意函数、异方差的所有形式、多重潜变量、反馈和时间自相关。


## R2-C1 首轮失败与修正

CI #109 中异方差单元测试在 100 个样本、30 个验证样本、Bonferroni 调整置信水平下返回 inconclusive。此状态本身是合法的，不应通过放宽显著性门槛掩盖。首轮修订增加验证样本量至 600 个变化后样本，并让单元测试使用与多探针审计相同的 1 - 0.05/3 置信水平。下一次 CI 将验证检出率和控制场景误报率。


## 方差估计器修正

CI #109/#110 的异方差正对照未稳定触发 misspecified。根因是直接对平方残差做无约束 OLS 方差回归，平方残差作为目标的抽样方差过大，可能导致估计的趋势方向不稳定。改为在 log(residual²) 空间拟合，并在高斯误差假设下加上 1.270362845 的 log-chi-square 偏差修正恢复方差；预测方差截断在常数方差基准的 5% 到 20 倍，避免小样本外推爆炸。该修正需要在同方差负对照中验证误报率。


## CI #111 实验脚本无效结果说明

CI #111 的单元测试通过，但多探针脚本将 `before_change` 从 100 扩大到 600 时，仍切片为 `stream[100:]`，错误地把前 500 个旧机制样本混入了诊断段。该轮四场景多探针率因此作废，不可引用为模型误报/检出证据。

已修正为 `stream[600:]`，并增加运行时真值断言：所有传入探针的样本必须具有指定 post-change regime。下一轮 CI 结果才可用于评价多探针诊断。


## R2-C1 诊断顺序修正：均值层先于方差层

修正数据切片后，首轮有效专项运行发现：交互项遗漏场景中，interaction probe 30/30 检出，但 noise probe 无条件运行时有 33% 误报为方差错设。遗漏均值项会在残差中制造与输入有关的结构，因此不能在均值机制尚未适配时解释残差方差。

已改为分层门控：
1. 先运行 polynomial 与 interaction 两类均值探针；
2. 只有两者都为 not_detected，才运行 heteroscedasticity noise probe；
3. 如果任一均值探针 misspecified/inconclusive，noise 状态记为 not_run，不得解释为方差正常或异常；
4. overall 仍保留均值探针发现的 misspecified；如果没有明确 misspecification 但有未决探针，则 overall 为 inconclusive。

这不是独立于均值模型的统计保证，而是避免把已知的均值错设错误归因到噪声方差。新增测试分别覆盖 interaction 遗漏后跳过 noise 与异方差场景通过均值探针后执行 noise。




## R2-C1 / R2-C2 最终诊断顺序

四个 probe 使用 confidence_level=1-0.05/4。噪声方差探针仅在以下三个均值层探针均为 not_detected 时运行：polynomial、additional parent、interaction。否则噪声状态记录为 not_run，不解释为同方差或异方差。

R2-C1 的三探针结果见 [实验 30](30-r2c1-multi-probe-results.md)；加入 additional-parent probe 后的五场景结果见 [实验 32](32-r2c2-results.md)。R2-C2 当前只检验另一个已观测变量的线性增量项，不构成潜变量发现或一般多父机制搜索。


## 非高斯压力测试补充

现有方差探针的 log-square 回归和 Gaussian quasi-NLL 在 Laplace / Student-t(3) 重尾数据上有明显保守/低功效现象。R2-C2 CI #5 的结果见 [报告 33](33-r2c2-noise-robustness.md)。因此当前噪声探针不应被描述为分布无关；下一步比较 log-absolute residual / robust scale estimator，与当前 Gaussian log-square baseline 做配对验证，保留相同的多重检验与未决输出。


## 稳健尺度候选对照

R2-C2 同时保留 Gaussian log-square 噪声探针和 robust log-absolute / Laplace score 候选。配对结果见 [实验 34](34-r2c2-robust-scale-comparison.md)。当前不替换原方法：Student-t(3) 异方差的检出有所改善，但 Gaussian 异方差略有下降，且仍有未决。
