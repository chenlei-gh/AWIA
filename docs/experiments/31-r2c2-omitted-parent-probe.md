# R2-C2：遗漏父变量探针

## 问题

当前 MechanismFamilyRevisionModel 只在 A 与 B 两个单一候选父变量之间选择。即使真实机制同时依赖 A 和 B，模型仍会选择一个预测更好的单父候选。R2-C2 首项实验测试：被选父变量之外，另一个已观测变量是否在独立验证段提供额外均值解释力。

## 方法

- 基准：所选父变量上的二次函数；
- Probe：同一基准加上另一个可观测父变量的线性项；
- 时间切分：前 70% 训练，后 30% 验证；
- 指标：held-out MSE 相对改善；
- 统计：paired bootstrap，置信水平使用四探针 Bonferroni 分配 1-0.05/4；
- 状态：misspecified / not_detected / inconclusive。

此探针检验的是“已观测的另一个变量是否提供额外直接预测信息”，不是潜变量发现，也不是一般多父集搜索。真实数据中的选择偏差、代理变量和共同原因仍需另外处理。

## 合成场景

新增 B_and_A_to_C 机制：C=3B+0.8A+noise，随机 do(B) 使 A/B 相关结构有足够变化。与单父 B_to_C 控制进行 30-seed 对照。

## 与其他探针的顺序

噪声方差探针现在要求以下三类均值探针均为 not_detected：
1. 高阶函数项；
2. 额外父变量；
3. A×B 交互项。

任一均值探针为 misspecified 或 inconclusive 时，噪声探针为 not_run，避免残差均值结构被错归因到方差变化。

## 通过标准

- B_and_A_to_C：单父模型应选择 B；额外 A probe 应检测到遗漏父变量；
- B_to_C：不应误报额外 A；
- 其他三类正负对照仍需保持检出/误报边界；
- overall misspecified 必须保留具体探针来源。

## 限制

- 只测试另一个已观测变量的线性增量项；
- 不识别潜在共同原因；
- 不搜索任意多父函数或高阶交互；
- 仍基于线性高斯合成数据和受控 do(B)。


## 专项 CI #4 结果

**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49960271446  
**代码提交：** 07d4d989d44e84d1b208f83a20430b83e0ed5ef3  
**测试：** 42 passed。

- B_and_A_to_C：30/30 额外父变量探针 misspecified；
- B_to_C：额外父变量 negative-control test 为 not_detected；
- 噪声 probe 要求 polynomial、additional-parent、interaction 三个均值层 probe 全部 not_detected 后才执行；
- 完整五场景矩阵见 [R2-C2 结果](32-r2c2-results.md)。

注意：首次 C2 CI #3 因 overall 状态遗漏 additional_parent 失败；已在 07d4d9 修复。上述结果来自修正后专项 CI #4。


## R2-C2 非高斯噪声压力测试

**专项 CI：** https://github.com/chenlei-gh/AWIA/actions/runs/49961733732  
**代码提交：** 66bb7a6699dd46ca723499324b0800b1b5ea02de  
**结果：** 45 项测试通过。Laplace 同方差控制 0/30 被误判为 misspecified，但 overall 未决率 0.77；Student-t(3) 同方差控制误报 0/30，未决率 0.80；Student-t(3) 异方差噪声探针执行率 0.97，overall 明确检出率仅 0.30、未决率 0.70。

详见 [非高斯噪声稳健性报告](33-r2c2-noise-robustness.md)。该结果说明当前 Gaussian log-square 噪声估计器在重尾异方差数据上功效不足；不能把同方差误报率为零解释为稳健检测能力已通过。


## 稳健尺度估计器进展

- Gaussian 与 robust log-absolute 方法的配对审计见 [实验 34](34-r2c2-robust-scale-comparison.md)。
- 当前决策：并行保留，不立即替换。
