# E0 精确分析器首个切片：确定性全状态有限时域 MDP

版本：0.1｜日期：2026-12-20  
状态：代码原型；尚未运行仓库测试。  
关联：CPDR V0.1、D-043、docs/research/38-causal-predictive-decision-rate-distortion-v0.1.md。

## 1. 本切片的边界

新增 `src/awia/e0_exact.py`，对 E0Rule 的确定性 task-action 子问题执行有限时域 backward induction。它使用 evaluator 已知的确定性规则与当前状态计算精确 V/Q 表，并提供 Q-value 距离、代表状态贪心动作的局部 regret 和 2ε 界检查。

这不是完整的部分可观测 E0 oracle，也不处理：
- 隐藏规则假设及其先验；
- 随机初始状态；
- 随机干预服从率；
- 随机转移核；
- probe/intervention action；
- 延迟反馈队列及其信息状态；
- 进程级 agent/evaluator 隔离。

因此本切片只能验证 CPDR 的一个最小数学子问题：在已知机制、全状态可观测、确定性转移的有限时域情形下，计算完整状态的最优动作价值，并验证近似 Q 等价的局部 regret 界。不能把它报告为 POMDP 求解器或 E0 benchmark 完成。

## 2. 数学递推

给定 E0Rule 转移函数 (f(s,a))、奖励 (r(s,a)=1[f(s,a)\in R])、折扣因子 (gamma\in[0,1])，剩余时域为 n：

\[
V_0(s)=0,
\qquad
Q_n(s,a)=r(s,a)+\gamma V_{n-1}(f(s,a)),
\]
\[
V_n(s)=\max_{a\in A}Q_n(s,a).
\]

实现采用确定性 tie-break：若多个动作最大化 Q，选最小动作索引。该选择只用于可复现测试，不意味着该动作在语义上优于其他并列最优动作。

对两个状态的最优动作价值向量定义：
\[
d_Q(s,s';n)=\max_a|Q_n(s,a)-Q_n(s',a)|.
\]
若 (d_Q\le\epsilon)，使用代表状态 (s') 的贪心动作在真实状态 (s) 执行，其单步决策 regret 不超过 (2\epsilon)。这是固定状态、固定剩余时域的局部结论；不自动给出多步闭环误差界。

## 3. 手工案例

两状态、两动作：
\[
f=
\begin{pmatrix}
0&1\\
1&0
\end{pmatrix},
\qquad R=\{1\},\quad \gamma=1.
\]

一步价值：
\[
V_1(0)=V_1(1)=1.
\]
两步动作价值：
\[
Q_2(0,\cdot)=(1,2),\qquad
Q_2(1,\cdot)=(2,1).
\]
因此两个状态的 Q 距离为 1。若把状态 0 作为代表并在状态 1 使用其贪心动作，regret 为 1，满足 (1\le2\epsilon)（取 (epsilon=1)）。

另有一个三状态例子让状态 1 和 2 的转移行相同，验证其 Q 距离为零。

## 4. 测试计划

新增 `tests/test_e0_exact.py`，覆盖：
- 两状态两步手算值；
- 零时域；
- task-action 历史回放；
- Q 距离对称性；
- Q 等价状态；
- 局部 2ε 界；
- 无效 horizon、discount、state、action 与负 epsilon。

当前环境无法确认仓库真实测试是否执行；不得把测试文件存在或公式手算称为 pytest 通过。必须在仓库运行环境执行该测试及完整 E0 测试组后，才记录测试通过。

## 5. 下一步扩展顺序

1. 在真实仓库环境运行新增测试和现有 E0 测试，修复集成问题。
2. 将有限动作策略扩展为包含 observation/probe/intervention 的小型可观测树。
3. 引入有限规则假设先验，计算 belief-state POMDP 的 exact oracle。
4. 将延迟反馈队列、动作 ID 和反馈到达时刻纳入扩展隐藏状态。
5. 对 evaluator-only oracle 做 agent 进程隔离和恶意访问测试。

不得跳过第 1 步直接宣称完整 oracle 已建立。
