# R2-B2：raw / confirmed 共识持续性结果

**CI：** GitHub Actions run #103  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49952675470  
**代码提交：** 78cee8be393c6f79f03db33fbfcdac07194c1869  
**状态：** PASS（29 tests passed，全部 R1/R2-B 基准步骤通过）

## 1. 父集不变、函数族由线性变二次

20 paired seeds，B 父集不变，C 的函数从线性变二次。

| patience | 变化前 raw linear | 变化前 confirmed linear | 最终 raw B | 最终 confirmed B | 最终 raw quadratic | 最终 confirmed quadratic | raw / confirmed 函数族修订次数 | raw / confirmed 函数确认延迟 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.80 | 0.95 | 1.00 | 1.00 | 1.00 | 1.00 | 1.70 / 1.70 | 13.2 / 13.2 |
| 5 | 0.80 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.70 / 1.55 | 13.2 / 17.2 |
| 10 | 0.80 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.70 / 1.55 | 13.2 / 22.2 |

固定线性 B 基线 latent MSE 为 79.0785，机制族模型为 6.4979，各 patience 下预测数值相同。因为 confirmed 状态只影响状态发布和修订计数，不冻结每个窗口的 best-fit 预测器。

## 2. 真正父集 B→A、函数族保持线性

| patience | 变化前 confirmed B | 最终 raw A | 最终 confirmed A | 最终 raw linear | 最终 confirmed linear | raw / confirmed 父集修订 | raw / confirmed 函数族修订 | confirmed 父集确认延迟 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 / 1.00 | 2.40 / 2.40 | 54.1 |
| 5 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 / 1.00 | 2.40 / 1.40 | 58.1 |
| 10 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 / 1.00 | 2.40 / 1.10 | 63.1 |

patience=5 将函数族状态修订平均值从 2.40 降至 1.40，确认真实 A-parent 的延迟平均增加 4 个样本。patience=10 将函数族修订进一步降至 1.10，但父集确认延迟比 patience=1 增加约 9 个样本。

## 3. 观察等价

| patience | raw parent ambiguity rate | confirmed parent ambiguity rate |
|---:|---:|---:|
| 1 | 1.00 | 1.00 |
| 5 | 1.00 | 1.00 |
| 10 | 1.00 | 1.00 |

三个配置均未通过时间平滑“制造”父变量方向。

## 4. 解释与决定

- patience=5 是当前较平衡的状态发布默认值：它改善了变化前 confirmed linear 共识（0.95→1.00），并减少了真正结构变化过程中的函数族状态修订（2.40→1.40），平均只增加 4 个样本的父集确认延迟。
- patience=10 的额外抖动改善有限，延迟代价更大，不作为默认设置。
- 在非线性函数变化场景，patience=5 只把函数族修订从 1.70 降至 1.55，说明它没有根治滚动窗口抖动。
- raw consensus 必须持续保留，用于显示即时证据；confirmed consensus 只作为带延迟的状态发布值，不能覆盖原始候选分数。
- 相邻滚动窗口高度重叠，patience 连续计数不是独立证据，也不能替代统计置信度或变化点模型。

**结论：R2-B2 部分支持。** 保留 delta=2，暂用 patience=5，但将其标注为状态稳定化策略，而非因果证据增强。

## 5. 下一步

进入 R2-C：自动模型适配性/错设诊断。重点检验模型是否能在 held-out 预测与残差诊断中发现候选函数族不足，输出 model_misspecified，而不是只依靠实验人员预先知道正确的非线性形式。
