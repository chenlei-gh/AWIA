# 决策见证与有限记忆下界：AWIA 的 E0 数学扩展

版本：0.1｜日期：2026-12-20  
状态：文献驱动的数学扩展规格；尚未实现、测试或预注册。  
关联：CPDR V0.1、E0 精确分析器 V0.1、H-22、D-044。

## 1. 核心研究结论

2026 年 11 月的预印本 Kutay、Eryilmaz 与 Shroff，*Finite-Memory Control of POMDPs: Fundamental Limits and Efficient Design*（arXiv:2611.03414），直接研究有限记忆控制的性能极限。其关键贡献不是泛泛提出“记忆压缩”，而是定义 **decision witness（决策见证）**：一组 belief 状态在当前观测下对应不同的最优动作，并且错误动作有至少为 \(\eta\) 的 Bellman 价值损失。若有限记忆不能区分这些控制关键标签，就会产生不可避免的价值损失。作者用条件熵、互信息与 Fano 不等式给出任意 \(B\)-bit finite-state controller 的下界，并提出 RECAP 作为有上界的递归、动作感知预测量化方法。

这为 AWIA 的核心问题提供了更直接的数学抓手：

> 不是问“记忆保留了多少过去”，而是问“记忆是否保留了足以区分未来控制决策的历史差异；若没有，必然付出多少决策损失？”

这比仅用预测误差或重建误差评估记忆更贴近 AWIA 的目标。但该论文研究的是已知、有限状态、折扣型 POMDP 中的有限状态控制器，不是开放式 AGI，也不直接解决未知机制学习、跨领域迁移或持续自我修正。

## 2. 形式化定义

考虑有限状态 POMDP：
\[
\mathcal E=(\mathcal S,\mathcal A,\mathcal Y,P,O,r,\xi,\gamma),
\quad 0<\gamma<1.
\]
历史为
\[
H_t=(Y_0,A_0,Y_1,\ldots,A_{t-1},Y_t),
\]
belief 为
\[
b_t(s)=\Pr(S_t=s\mid H_t).
\]
完整历史的最优动作价值与状态价值分别为 \(Q^*(b,a)\) 与 \(V^*(b)=\max_a Q^*(b,a)\)。

一个 \(B\)-bit 控制器在决策前只保留有限状态
\[
Z_t=f_t(H_t),\qquad |\mathcal Z|\le 2^B.
\]
当前观测 \(Y_t\) 是决策时直接可用的输入，不应重复计入跨时刻记忆预算；若系统缓存了额外观测、日志或外部检索结果，则这些必须计入实际预算。

### 2.1 决策见证

固定时刻 \(t\)，定义可测标签映射
\[
\psi_t:\Delta(\mathcal S)\to\{0,1,\ldots,N\}.
\]
标签 \(0\) 表示非见证区域；\(i\in[N]\) 表示一个控制关键 belief 类。取当前观测子集 \(\mathcal Y_0\)，动作映射
\[
a^*:[N]\times\mathcal Y_0\to\mathcal A,
\]
和正动作间隔 \(\eta>0\)。定义
\[
\Theta_t=\psi_t(b_t),\qquad
E_t=\{\Theta_t\in[N],Y_t\in\mathcal Y_0\}.
\]
若对见证事件中每个正概率的 \((b,y)\)，均满足：
\[
Q^*(b,a^*(\psi_t(b),y))-Q^*(b,a)\ge\eta
\quad\forall a\ne a^*(\psi_t(b),y),
\]
并且对每个 \(y\in\mathcal Y_0\)，映射 \(i\mapsto a^*(i,y)\) 为单射，则称其为决策见证。

直观上，同一当前观测下，不同见证标签要求不同的最优动作；错误区分会造成至少 \(\eta\) 的价值损失。标签不应覆盖所有 belief：若最优动作并列、动作差距太小或动作签名不能区分，就应置为 null/非见证，而不是强行分类。

## 3. 有限记忆的不可避免损失

arXiv:2611.03414 的 Theorem 1 给出如下形式的下界。对任意 \(B\)-bit finite-state controller \(\kappa\)，其完整历史最优价值与控制器价值之差满足：
\[
\begin{aligned}
V^*-V^\kappa\;\ge\;&
\gamma^t\eta\,\Pr^\kappa(E_t)\\
&\cdot
\inf_{P_{\tilde Z_t\mid H_t}:\,|\operatorname{supp}(\tilde Z_t)|\le2^B}
\left(
\frac{
H(\Theta_t\mid Y_t,E_t)
-I(\Theta_t;\tilde Z_t\mid Y_t,E_t)-1
}{\log_2 N}
\right)_+ .
\end{aligned}
\tag{1}
\]
其中 \(\tilde Z_t\) 是对历史的任意有限字母表摘要。该式的三项关键因素为：

1. **决策间隔** \(\eta\)：混淆标签造成的最小 Bellman 损失；
2. **见证频率** \(\Pr(E_t)\)：控制过程进入关键区域的概率；
3. **剩余标签不确定性**：当前观测与有限记忆仍不能消除的标签信息量。

由于 \(|Z_t|\le2^B\)，有 \(I(\Theta_t;Z_t\mid Y_t,E_t)\le H(Z_t)\le B\)。因此得到一个较松但便于 AWIA 估算的推论：
\[
V^*-V^\kappa
\ge
\gamma^t\eta\Pr^\kappa(E_t)
\left(
\frac{H(\Theta_t\mid Y_t,E_t)-B-1}{\log_2N}
\right)_+.
\tag{2}
\]
注意：式 (2) 仅在确实构造出满足定义的决策见证、且 POMDP 与折扣价值假设成立时使用。不能把任意聚类标签、预测错误或分类错误直接代入，冒称获得理论下界。

### 3.1 AWIA 可以得到什么

- 给定一个任务族和折扣/有限时域目标，可以量化某些历史差异若被压缩掉，最低可能付出的决策代价。
- 当前观测本身可区分的标签不应要求跨时刻记忆保存；这由条件熵 \(H(\Theta\mid Y,E)\) 自动反映。
- 高概率、动作间隔大的见证区域应优先占用记忆；低概率、动作近似并列的差异可能不值得单独编码。
- 若式 (2) 的下界已大于目标容差，则该记忆预算在该任务族上理论上不够；应增加预算、改变任务/行动能力，或接受明确的 regret 下限，而不是盲目扩大网络。

### 3.2 不能推出什么

- 不推出所有任务都有小的有限充分状态。
- 不推出 \(B\) bits 足以支持无限时域、任意任务或 AGI。
- 不推出决策充分状态同时预测充分、因果充分或迁移充分。
- 不推出 RECAP 或 belief quantization 必须成为 AWIA 架构。
- 不能将已知模型的 evaluator oracle 作为 agent 可访问输入。

## 4. 对 AWIA E0 的数学适配

E0 当前的 exact analyzer 只覆盖确定性、规则已知、全状态可观测、task-action 子问题。决策见证需要 belief 与隐藏规则的不确定性，因此下一步不是立即写入 RECAP 网络，而是先扩展 evaluator-only 的精确枚举层。

### 4.1 扩展隐藏状态

对每个 episode，构造扩展隐藏状态：
\[
X_t=(S_t,\Theta_t^{\rm env},Q_t^{\rm delay},C_t^{\rm shift}),
\]
其中：
- \(S_t\)：环境物理/离散状态；
- \(\Theta_t^{\rm env}\)：本 episode 隐藏规则或机制参数；
- \(Q_t^{\rm delay}\)：待交付反馈队列及其来源动作/生成时刻；
- \(C_t^{\rm shift}\)：机制变化阶段/时钟（只在该任务设置确实包含 shift 时加入）。

Agent 只能接收协议允许的 observation、action result 和已到达反馈；evaluator 使用完整 \(X_t\) 维护真实状态与后验。若奖励反馈延迟，队列是 belief 更新所需的扩展状态，不能在数学上忽略后再宣称 oracle 精确。

### 4.2 精确 belief-tree oracle

对有限状态、有限规则假设和有限时域，枚举允许的动作—观测—反馈树，计算：
\[
b_{t+1}=\tau(b_t,a_t,y_{t+1},\tilde r_{t+1}),
\]
\[
Q_t^*(b,a)=\bar r(b,a)+
\gamma\sum_{y,\tilde r}
P(y,\tilde r\mid b,a)V_{t+1}^*(\tau(b,a,y,\tilde r)),
\]
\[
V_t^*(b)=\max_{a\in\mathcal A_{\rm feasible}}Q_t^*(b,a).
\]
动作集合必须区分普通任务动作、探测请求、干预分配和实际执行结果。若执行具有随机依从率，转移核要把 assignment 与 received 分开；不能将干预请求当作已执行。

在每个深度 t：
1. 枚举所有 evaluator 可达 belief；
2. 按 \(Q_t^*(b,\cdot)\) 的最优动作签名生成候选见证标签；
3. 仅保留满足统一动作间隔 \(\eta\) 和单射条件的标签；
4. 对每个观测 y 计算 \(H(\Theta_t\mid Y_t,E_t)\)、见证频率和式 (1)/(2) 的下界；
5. 扫描 B，得到有限记忆预算下界曲线；
6. 与实际有限状态控制器的 regret 上界/实测 regret 比较。

若树规模爆炸，先对 2–4 个隐藏状态、2–4 个动作和短时域做穷举；不得用采样估计值替代 exact 标记。更大任务再使用带置信区间的 Monte Carlo 近似，并单独标注。

## 5. 与 CPDR 的关系：下界 + 上界 + 失真向量

CPDR 不能只给出一个“压缩越多越好”的优化目标。它需要两侧约束：

- **下界（converse）：** 决策见证给出任何 B-bit 控制器都无法突破的最小 regret。
- **上界（constructive）：** 候选编码器/有限状态控制器的实际或理论 regret 上界。
- **实测值：** 隐藏测试中策略相对 evaluator oracle 的 regret。

因此在每个资源预算 B 下报告：
\[
D_{\rm lower}(B)
\le D_{\rm achievable}(B)
\le D_{\rm measured}(B)
\]
这里的最后一个不等式只在 \(D_{\rm achievable}\) 明确定义为所选算法可证明的上界时成立；如果它指全体控制器的最优值，则 measured regret 反而应不小于最优可达值。实验报告必须明确符号所指，避免混淆。建议使用三个不同名称：
\[
D_{\rm converse}(B),\quad
D_{\rm best\text{-}known}(B),\quad
D_{\rm observed}(B).
\]
其中 converse 是理论下界，best-known 是当前已构造策略的结果，observed 是独立评估测得的 regret。不要将三者写成未经证明的夹逼链。

CPDR 多维失真仍分别报告：
- 决策 regret；
- 预测轨迹距离；
- 干预后果误差；
- IID/OOD 迁移 regret；
- 非平稳动态 regret；
- 资源向量（状态字节、参数、FLOPs、检索、交互、延迟、能耗）。

决策见证下界只约束其假设覆盖的决策 regret，不自动下界其他失真维度。

## 6. 文献对 AWIA 的具体启发与边界

### A. 直接相关：有限记忆控制的基本极限

Kutay, Eryilmaz & Shroff (2026), *Finite-Memory Control of POMDPs: Fundamental Limits and Efficient Design*, arXiv:2611.03414。  
https://arxiv.org/abs/2611.03414

- 贡献：decision witness 下界；Fano 信息论论证；RECAP 递归、动作感知预测量化；有限记忆预算下的实验比较。
- AWIA 借鉴：把“控制关键历史差异”转成可数标签，建立记忆比特下界；对记忆分配采用动作敏感的失真，而非只用 belief 距离。
- 不照搬：论文的模型是已知有限 POMDP、折扣目标；AWIA 的未知规则学习、主动干预、延迟反馈和非平稳变化需重新定义扩展状态与可识别性。

### B. 有限窗口近似与闭环代价

Kim (2026), *Finite Memory Belief Approximation for Optimal Control in Partially Observable Markov Decision Processes*, arXiv:2601.03132。  
https://arxiv.org/abs/2601.03132

- 贡献：以 Wasserstein 距离度量截断历史造成的 belief 误差，并在固定策略比较、正则性和滤波稳定性假设下推导控制代价界；LQG 案例给出闭式分析。
- AWIA 借鉴：把 belief 误差与闭环控制损失连接；区分固定策略下的过滤误差分析与重新优化后的最优策略比较。
- 边界：LQG/滤波稳定性条件不能直接搬到离散隐藏规则 E0；必须检查其 Wasserstein/TV 距离与有限状态任务的适用性。

### C. 部分可观测环境的因果状态

Zhang et al. (2019), *Learning Causal State Representations of Partially Observable Environments*, arXiv:1906.10437。  
https://arxiv.org/abs/1906.10437

- 贡献：将历史划分为对未来最大预测的 causal states，并连接到 bisimulation；其过程设定包括平稳遍历性假设。
- AWIA 借鉴：预测状态/因果状态可提供历史等价类的候选构造。
- 边界：最大预测充分不自动等于在特定奖励/行动预算下最小决策充分；平稳性也不覆盖机制持续变化。

### D. 部分观测下因果变量可识别性

Xu et al. (2024), *A Sparsity Principle for Partially Observable Causal Representation Learning*, arXiv:2403.08335。  
https://arxiv.org/abs/2403.08335

- 贡献：在实例依赖部分观测、未配对数据等特定生成假设下，给出线性及分段线性混合情形的潜在因果变量可识别结果。
- AWIA 借鉴：稀疏性可能帮助在部分观测下恢复因果变量。
- 边界：它研究的是特定观测生成和潜变量识别问题，不是在线决策充分状态，也不证明稀疏表示是一般必要机制。

### E. 有限记忆的长期目标反例与限制

Chatterjee, Saona & Ziliotto (2022), *Finite-memory strategies in POMDPs with Long-run Average Objectives*, arXiv:1904.13360。  
https://arxiv.org/abs/1904.13360

- 贡献：对其 long-run average 目标，证明存在 epsilon-optimal finite-memory strategy；同时证明 finite recall 在一般 POMDP 中不保证 epsilon-optimal，并且所需记忆大小不存在仅由 POMDP 数据给出的统一上界。
- AWIA 借鉴：有限记忆可在某些目标和环境中逼近最优，但不能把“有限记忆存在”误读为“固定小容量总够用”。
- 边界：长期平均目标与折扣目标不同；具体结论不可跨目标函数直接移植。

## 7. 可证伪假设 H-22

**H-22：决策见证能为 E0 提供可计算的有限记忆 regret 下界，并指导比均匀 belief 压缩更有效的记忆分配。**

- 预测：
  1. 在存在明确动作间隔与见证频率的有限 POMDP 子任务中，decision-witness converse 给出的 regret 下界与有限记忆控制器的实测 regret 随 B 变化具有可解释关系；
  2. 以见证频率、动作间隔和残余标签熵指导的非均匀量化，在同等 B/更新 FLOPs 下，可能优于均匀 belief quantization 和固定长度滑动窗口；
  3. 当见证条件不成立或标签不可识别时，系统应输出“无有效下界/不可识别”，不能强制产生下界数字。
- 反证：
  1. 对手工可解任务，理论下界违反真实 regret 或其前提无法被可靠检验；
  2. 决策见证导向的编码在同预算多个任务/种子下不优于简单量化、FIFO 或均匀分配；
  3. 下界只在极端人工构造的任务有效，不能解释 E0 预注册任务族中的记忆瓶颈。
- 指标：见证事件频率、动作间隔、条件熵、条件互信息、下界值、实际 regret、belief TV、记忆 bits、更新 FLOPs、检索/交互成本。
- 资源约束：固定总记忆 bits 和更新计算；当前观测输入不计入跨步记忆，但所有跨步缓存和辅助信息计入。
- 状态：proposed；尚未预注册、实现或实验验证。

## 8. 下一步实验顺序

1. 先为 2–4 状态、2–4 动作、短有限时域构造人工 belief-tree POMDP，手工计算 Q、动作间隔与 witness label。
2. 实现 evaluator-only belief tree 与 exact Bellman recursion；和手工值逐项核对。
3. 自动搜索满足单射动作映射和正 margin 的 witness；对不满足条件的 belief 标记 null。
4. 计算式 (1) 与松弛式 (2) 的记忆 regret 下界，检查下界不超过任意具体 B-bit 控制器的真实 regret。
5. 构造均匀 belief quantization、滑动窗口、决策见证加权量化三个最小基线；匹配 bits、FLOPs、交互。
6. 再纳入 probe/intervention、延迟反馈队列和机制变化；逐项审计其 belief 状态与可识别性。
7. 所有数学和测试通过后，才将该下界作为 AWIA agent 的设计目标；不直接将 RECAP 实现认定为 AWIA 最终架构。

## 9. 结论边界

这条文献线索明显收紧了 AWIA 的研究问题：有限记忆的价值不是“保留更多信息”，而是优先避免合并会改变高价值动作选择的历史。决策见证给出一种可能的数学下界，RECAP 给出一种特定的构造思路，二者值得在 E0 中独立复现和对照。

但这不是 AGI 充分条件，不是新发现的普适定律，也不证明 AWIA 必须使用 belief quantization、显式世界模型或某种生物记忆结构。当前只有文献分析和研究规格，没有代码、测试、模型实验或阶段门通过证据。
