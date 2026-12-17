# R2-C2：遗漏父变量探针与四类均值/噪声诊断结果

**专项 CI：** r2c2-multi-probe-audit run #4  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49960271446  
**修正后的代码提交：** 07d4d989d44e84d1b208f83a20430b83e0ed5ef3  
**状态：** PASS；42 项单元测试通过，多探针脚本完成 5 个场景 × 30 seeds。

## 1. 五场景结果矩阵

四类探针：
1. 多项式高阶项（degree-2 baseline vs degree-3 probe）；
2. 额外父变量（已选单父模型 vs 加入另一可观测变量）；
3. A×B 交互项；
4. 条件噪声方差（只有前三个均值探针均为 not_detected 时才执行）。

每场景 30 seeds，变化后样本 600 个；70% 时间前缀训练、30% 时间后缀验证。四探针区间使用 confidence_level=1-0.05/4。

| 场景 | seeds | unique parent | polynomial misspecified | additional parent misspecified | interaction misspecified | noise probe run | noise misspecified | overall misspecified | overall inconclusive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| quadratic covered | 30 | 1.00 | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.23 |
| additional parent omitted | 30 | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 |
| interaction omitted | 30 | 1.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 1.00 | 0.00 |
| heteroscedastic noise | 30 | 1.00 | 0.00 | 0.00 | 0.00 | 0.80 | 0.70 | 0.70 | 0.30 |
| linear homoskedastic control | 30 | 1.00 | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.23 |

## 2. 关键结论

**遗漏已观测父变量：** 在 C=3B+0.8A+noise 场景中，当前单父模型仍能得到唯一父变量共识，但加入另一个已观测变量 A 的 held-out 增量探针 30/30 标记 misspecified。B-only 负对照的对应单元测试为 not_detected。该结果说明当前单父候选模型需要检查是否遗漏另一个已观测变量。

**交互遗漏：** A×B 探针 30/30 检出；噪声探针因均值层已错设而不执行。

**异方差：** 30 个 seeds 中 24 个通过均值层探针，噪声探针执行率 0.80；其中 21 个明确检出，故总体明确检出率为 0.70，另 0.30 保留未决。条件于噪声探针实际执行，检出率为 21/24=0.875。不能将未运行的探针样本解释成检测失败。

**负对照：** 二次 covered 与线性同方差控制均无 overall misspecified 误报（0/30）；但各有 0.23 未决，未决不能隐藏。

## 3. 诊断顺序

噪声探针只在以下三个均值层探针均为 not_detected 后执行：
- polynomial function-form coverage；
- additional observed parent；
- A×B interaction。

如果任何一个均值层探针为 misspecified 或 inconclusive，噪声状态为 not_run。这是为了避免把均值结构遗漏产生的残差模式误解释成异方差；它不能保证未知均值错设都已被探针覆盖。

## 4. 修复历史

- R2-C2 首次专项 CI #3（run #3）单元测试失败：额外父变量已检测为 misspecified，但最终 overall 状态漏计该探针，错误返回 inconclusive。
- 提交 07d4d989... 将 additional_parent_status 纳入 overall status 集合。
- 修正后专项 CI #4（本报告）42/42 tests 通过，结果矩阵正常输出。

## 5. 限制与下一步

- 额外父变量探针只测试另一个已观测变量的线性增量项，不发现潜变量，也不能排除共同原因；
- 当前只有 A/B 两个候选变量，没有一般多父集合、交互家族搜索或反馈；
- 当前数据为线性高斯、随机 do(B) 的合成环境；
- 异方差总体明确检出 0.70、未决 0.30，需要提高功效并跨环境校准；
- 负对照未决率 0.23 表明拒绝状态需要校准，而不是一味提高判定阈值。

**结论：R2-C2 首项遗漏父变量诊断在当前受控场景中获得限定支持；R2-C2 总体仍在进行中。** 下一步扩展遗漏变量结构、重尾/非高斯误差、序列相关及跨环境校准，并与更强基线比较。
