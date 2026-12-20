# E0 非平稳机制变化与适应评估规格 V1

日期：2026-12-20  
状态：研究规格草案；尚未实现、预注册或运行模型实验。  
依赖：E0 规格 V1、环境内核 V0.1、数据集清单 V1、abstention 评分协议 V1。

## 1. 目的与核心结论

非平稳学习至少包含三个不同问题，必须分别测量：

1. **变化检测**：当前证据是否足以拒绝“机制保持不变”？
2. **变化类型识别**：若发生变化，证据能否区分转移结构、转移参数、观测映射或奖励目标变化？
3. **变化后适应**：系统能否在有限行动、记忆和计算预算下恢复任务表现，同时保留仍然有效的旧知识？

预测误差上升可能来自机制变化、随机噪声、罕见状态、策略访问分布变化、延迟反馈或模型失配。误差升高本身不能证明机制变化，更不能直接诊断变化类型。CUSUM、Page-Hinkley、BOCPD、ADWIN、固定窗口、RNN/GRU、显式模型和快慢记忆都只是待比较基线，不预设优劣。

## 2. 四类变化的数学定义

令时刻 t 的环境机制为
\[
\theta_t=(S_t,P_t,Z_t,R_t,D_t),
\]
其中 X、A 为状态和动作空间；S_t(x,a) 是转移支持集；P_t(y|x,a) 是转移核；Z_t(o|x) 是观测核；R_t(r|x,a,y) 是奖励核；D_t 是反馈延迟机制。

### 2.1 转移结构变化
存在 (x,a) 使
\[
S_{t^-}(x,a)\ne S_{t^+}(x,a).
\]
即至少一个后继状态从不可能变为可能，或从可能变为不可能。必须在支持集层面定义，不能用概率值变化替代。

### 2.2 转移参数变化
对所有 (x,a)，支持集保持不变：
\[
S_{t^-}(x,a)=S_{t^+}(x,a),
\]
但至少一个支持集内概率改变：
\[
\exists x,a,y:\ P_{t^-}(y|x,a)\ne P_{t^+}(y|x,a).
\]
**关键限制：** 当前 E0Rule 使用确定性转移表，每个 (x,a) 只有一个后继状态，因此没有可变化的概率参数。替换确定性表项不能冒称“参数变化”。此类任务必须新增随机转移核，分离 support 与 probabilities，并验证每个被操纵的 (x,a) 至少有两个支持后继状态、概率归一化、支持集不变及随机种子可复现。

### 2.3 观测映射变化
隐藏状态转移核、奖励机制和延迟机制保持不变，只改变
\[
Z_{t^-}(o|x)\ne Z_{t^+}(o|x)
\]
至少对一个隐藏状态成立。确定性别名映射是观测核的特例。不能同时重置隐藏状态或改变转移规则。

### 2.4 奖励目标变化
转移核、观测核和延迟机制保持不变，只改变
\[
R_{t^-}(r|x,a,y)\ne R_{t^+}(r|x,a,y).
\]
应区分奖励值重标定、目标状态集合变化和动作代价变化。首轮只选择一种主要操纵，例如目标状态集合变化，其余留作独立子条件。奖励生成时刻与反馈到达时刻必须分别记录，避免把延迟队列变化误判为奖励机制变化。

### 2.5 变化速度
每类变化分别设置 abrupt（单一边界切换）、incremental（多步小幅改变）、gradual-mixture（旧、新机制按变化混合概率采样）和后续扩展 recurring（旧机制再次出现）。渐变不是单一数学机制：参数插值、机制混合和分批切换产生不同轨迹，必须分别命名。结构变化的渐变应明确边加入/移除过程及边权；每一时刻都报告实际支持集，不能将其误称为“支持集不变”。

## 3. 可识别性先于能力评分

给定初始分布、允许策略集合 \(\Pi_B\)（受行动预算 B 限制）和 agent 可见历史 H_T，定义预算 B 下观察等价：
\[
\theta\sim_B\theta'
\iff
\forall\pi\in\Pi_B,\quad
\mathcal L(H_T|\theta,\pi)=\mathcal L(H_T|\theta',\pi).
\]
H_T 只含 agent 可见观测、动作结果和已到达反馈，不含隐藏状态、真实机制、种子或 evaluator 日志。有限样本还应报告近似可区分程度（例如轨迹分布距离或预注册检验功效）；不能把理论上不同但统计上极难区分的机制简单标为“可识别”。

评估器标签至少分三类：
- identifiable：规定预算内存在区分证据，且评估协议有足够统计功效；
- non-identifiable：允许策略都无法区分；
- underpowered/inconclusive：理论上可区分，但当前预算、噪声或样本量不足以可靠判断。

标签必须由生成器和协议独立确定，不得由被测 agent 是否成功反推。无法证明可识别时，不得因 agent 未报警而记为失败。变化检测与变化类型识别也分别评分：可以报警正确但诊断错误；也可以诊断正确却未适应。

## 4. 配对控制与混杂因素

每个变化组都要有同预算、同种子区组的稳定控制组，并匹配初始状态分布、观测噪声、反馈延迟、episode 长度和行动预算。每组只操纵一个机制分量：

| 实验组 | 唯一变化 | 必须固定 |
|---|---|---|
| S-struct | 转移支持集 | 观测核、奖励、延迟、初始分布 |
| S-param | 支持集内转移概率 | 支持集、观测核、奖励、延迟 |
| S-obs | 观测核/别名 | 转移核、奖励、延迟 |
| S-reward | 奖励/目标核 | 转移核、观测核、延迟 |
| S-stable | 无机制变化 | 与对应变化组同样噪声、动作和时长 |

负对照至少包括：只改变初始状态分布；只改变观测噪声；只改变奖励延迟；注入单次离群观测；只改变 agent 访问状态分布而环境核不变。变化通知条件与不通知条件配对；通知“发生变化/变化时点”不等于告知新参数，oracle 参数通知应单独作为上界。

## 5. 最小实现接口建议（尚未实现）

当前 E0 内核只支持 episode 内固定确定性转移。建议在独立模块中引入 harness 侧不可变对象：
- E0TransitionKernel：support[x][a] 与 probabilities[x][a] 一一对应；校验支持非空、无重复、状态合法、概率和为 1。
- E0Mechanism：转移、观测、奖励核；校验不同 shift 类型中“不变分量”的摘要哈希不变。
- E0ShiftEvent：component、onset_step、可选 completion_step、mode、old_digest、new_digest；机制内容和摘要只在 evaluator 侧。
- E0RuleSchedule：按 step 返回当前机制；同 seed/schedule 完全可复现。
- E0ChangeLabel：评估器私有的变化分量、真实 onset/completion、通知条件、identifiability/underpowered 标签。
- AgentView：维持字段白名单，不加入 shift type、change point、seed、规则 ID、机制摘要、latent state 或未来变化信息。agent 自主报警/类型判断应独立记录，不能与 evaluator 标签共用对象。

首个代码切片可先实现确定性结构、观测、奖励三类 shift，并明确 S-param 未支持；随后独立实现随机转移核并接入参数变化。不要把随机概率塞进当前确定性 transitions 字段。

## 6. 指标

按变化类型、变化速度、通知条件和可识别性分层报告：

- detection delay：首次有效报警时刻减 onset；未报警记为 missed/right-censored，不随意赋最大延迟。
- false alarm：稳定控制中每 episode 误报警率、每稳定交互步误报警率和平均误报间隔。
- miss rate：identifiable 条件下未在预注册窗口报警的比例。
- type diagnosis：四类变化混淆矩阵、macro-F1、每类召回；non-identifiable/underpowered 单独报告 abstention。
- recovery steps：变化后性能首次持续达到预注册阈值所需步数；阈值由稳定基线与 oracle 上界校准。
- post-change adaptation：变化后固定窗口表现及相对 oracle 的 regret。
- pre-change retention：变化后旧机制仍有效子任务的表现，以及旧机制回归时的恢复。
- forgetting/interference cost：新机制学习后旧机制任务的性能下降，扣除稳定对照自然波动；区分必要目标更新和不必要遗忘。
- resource cost：参数、动态状态字节、外部记忆字节、FLOPs、交互、延迟、峰值内存和可测能耗。

不将指标任意加权成单一分数；必要时报告 Pareto 前沿。

## 7. 检测方法基线及其边界

- **CUSUM / Page**：对预先定义的前后分布或残差统计量累积证据；经典理论在误报约束下分析检测延迟。轻量可解释，但依赖监测统计量、阈值和变化假设。若统计量对某类机制变化不敏感，就无法检测。
- **Page-Hinkley**：均值变化监测的轻量变体；不是多变量机制诊断器。
- **BOCPD**：Adams & MacKay (2007) 在线维护 run-length 后验，原始推导基于分段数据生成模型与 hazard 假设。能表达变化时间不确定性，但受模型错设、hazard 选择和运行长度计算成本影响。
- **ADWIN**：Bifet & Gavaldà (2007) 自适应窗口比较子窗口统计量；其误报/漏报界依赖论文中的有界独立序列等假设。监测预测误差的 ADWIN 是 performance-trigger baseline，不会自动知道变化发生在 T、Z 还是 R。
- **固定窗口/滑动窗口**：必须保留为简单基线，显式呈现窗口长度的偏差—方差折衷。
- **无检测器**：被动持续更新、固定速率更新或周期重估，用于检验显式检测是否真的有增量价值。

检测器只能接收 agent 当时可见的数据/预测残差，不能读取 change label、未来数据、真实状态或规则摘要。超参数只在 validation 上选，hidden test 冻结。

## 8. 学习基线与资源匹配

逐步比较 B0 无状态、B1 Elman RNN、B2 GRU、B3 RNN+预测头、B4 显式有限状态/转移模型、B5 快慢状态、B6 FIFO/replay/固定窗口。统计检测器作为同一学习器外挂，分别测 detection-only 与 detection-triggered adaptation。检测器缓存、后验、窗口、更新计算都计入资源。报告“核心模型预算匹配”和“全系统总预算匹配”两种结果，不能漏算外挂成本。

## 9. 测试与预注册清单

**环境测试**
- 每类 shift 只改变指定分量；其余分量 canonical digest 不变。
- 参数变化前后 support 完全相同、至少一组概率不同、概率归一化；结构变化至少一组 support 不同。
- abrupt onset/completion 无 off-by-one；渐变 schedule 可复现。
- 同 seed/schedule/动作序列产生相同轨迹。
- stable、噪声、初始分布和延迟控制组不伪装成机制变化。
- AgentView 无 shift type、onset/completion、seed、digest、latent state/evaluator metadata。
- evaluator 日志保留真实机制版本、状态、事件时间、动作 ID、反馈生成与到达时刻，且不进入 agent 进程。

**可识别性测试**
- non-identifiable 机制对在预算内所有允许策略下轨迹分布相同（或满足预注册等价容差）。
- identifiable 任务至少存在允许策略可区分，并报告最小探测预算和统计功效。
- underpowered 单独标记，不计为模型漏检。
- 标签独立于被测模型结果。

**统计**
- 按种子/任务配对；预注册主终点、报警阈值、报警窗口、恢复阈值、窗口长度和排除规则。
- 报告效应量、置信区间、失败率、abstention、underpowered 比例；多重比较校正。
- 先导数据只用于难度/功效估计；冻结模型与阈值后才运行 hidden split。
- false alarm 与 detection delay 同时报告，避免靠频繁报警换低延迟。

## 10. 实施顺序与状态

1. 审计四种变化的数学隔离、初始分布匹配和可识别性。
2. 新增独立 shift schedule/label 类型；先实现确定性结构、观测、奖励 shift。
3. 独立实现随机转移核，验证 support/probability 分离，再接入 S-param。
4. evaluator change point/identifiability 保持 harness-only；AgentView 白名单不变。
5. 先在可见标量流测试 CUSUM、Page-Hinkley、ADWIN、BOCPD，再接环境轨迹。
6. G0/G1 通过后才运行 B0/B1/B2，之后再加显式模型、快慢记忆和检测触发更新。
7. 冻结任务、阈值、预算和统计计划后才运行隐藏评估。

当前状态：本文件只是研究规格。现有 E0 内核不支持 episode 内机制变化；随机转移核、变化检测器、变化适应基线和可识别性自动审计均未实现。G0/G1 未通过，无模型训练或隐藏能力评估。

## 参考文献

1. Page, E. S. (1954). “Continuous Inspection Schemes.” *Biometrika*, 41(1–2), 100–115. DOI: [10.1093/biomet/41.1-2.100](https://doi.org/10.1093/biomet/41.1-2.100).
2. Adams, R. P., & MacKay, D. J. C. (2007). “Bayesian Online Changepoint Detection.” [arXiv:0710.3742](https://arxiv.org/abs/0710.3742).
3. Bifet, A., & Gavaldà, R. (2007). “Learning from Time-Changing Data with Adaptive Windowing.” *SDM 2007*, 443–448. DOI: [10.1137/1.9781611972771.42](https://doi.org/10.1137/1.9781611972771.42).
4. Gama, J., Žliobaitė, I., Bifet, A., Pechenizkiy, M., & Bouchachia, A. (2014). “A Survey on Concept Drift Adaptation.” *ACM Computing Surveys*, 46(4), Article 44. DOI: [10.1145/2523813](https://doi.org/10.1145/2523813).
5. “One or two things we know about concept drift—a survey on monitoring in evolving environments. Part A: detecting concept drift.” *Frontiers in Artificial Intelligence* (2024). [Open access review](https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2024.1330257/full).
6. “Detecting changes in real-time data: a user's guide to optimal detection.” *The American Statistician* (2017). [Open access review](https://pmc.ncbi.nlm.nih.gov/articles/PMC5514354/).

这些文献证明的是特定统计假设下的方法性质，不证明任何一种检测器适合所有 E0 变化，更不证明某种 AWIA 架构是 AGI 的必要或充分条件。
