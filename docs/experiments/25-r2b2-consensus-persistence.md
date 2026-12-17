# R2-B2：raw / confirmed 共识的时间持续性实验

## 研究问题

滚动窗口上的近优候选集合可能在边界样本变化时短暂切换。若每次窗口变化都立即改写机制状态，系统会出现函数族/父集抖动；但过强的迟滞又会延迟真实机制变化。

R2-B2 在不改变 BIC delta=2 的情况下，引入 revision_patience：
- raw consensus：每个窗口即时计算的近优候选共识；
- confirmed consensus：只有同一个非未决共识连续出现 N 次才更新；
- 遇到 raw 未决时清除待确认计数，但保留既有 confirmed 状态；
- 同时报告 raw 与 confirmed 的 revision count、最终共识和识别延迟。

## 实验

比较 patience = 1、5、10，20 paired seeds，测试：
1. 父集不变、函数由 linear 变 quadratic；
2. 真正父集 B→A、函数保持 linear；
3. 无干预观察等价。

主要指标：变化前/后 raw 与 confirmed 共识率、修订次数、检测延迟、潜在目标 MSE 和观察等价下的未决率。

## 判定原则

- patience 增加应减少短暂共识反转，但会增加最短确认延迟；
- 不允许通过永久保留旧状态而掩盖已经稳定的新机制；
- 真实结构变化下必须最终确认 A，非线性变化下必须最终确认 quadratic；
- 观察等价下不能把父变量未决变成一个确定的父变量；
- 预测模型 best_fit 仍按当前 BIC 候选选择，confirmed consensus 只影响机制状态发布，不阻断预测更新。

## 边界

这是对已知 A/B × linear/quadratic 候选空间的时间平滑诊断，不是因果识别算法。连续重叠窗口高度相关，因此 patience=5 不等于五份独立证据；结果只说明该更新协议在当前流式设置中的行为。


## 执行结果（CI #103）

### 父集不变，函数族变化
patience=1/5/10 的变化前 confirmed linear 共识率分别为 0.95/1.00/1.00，最终 confirmed B-parent 和 quadratic family 均为 1.00。raw/confirmed 函数族修订次数分别为 1.70/1.70、1.70/1.55、1.70/1.55；confirmed 函数族切换延迟分别为 13.2、17.2、22.2。

### 真实父集变化
B→A 最终 confirmed A-parent 与 linear family 均为 1.00。patience=1/5/10 的 confirmed parent delay 为 54.1/58.1/63.1；函数族修订次数 raw/confirmed 分别为 2.40/2.40、2.40/1.40、2.40/1.10。

### 观察等价
patience=1/5/10 的 raw 和 confirmed 父集未决率均为 1.00。

详见 [R2-B2 结果](26-r2b2-persistence-results.md)。patience=5 暂作为状态发布折衷；persistence 不应被解释为独立证据。
