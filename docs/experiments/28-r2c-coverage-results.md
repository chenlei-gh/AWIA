# R2-C：候选函数族覆盖诊断结果

**CI：** GitHub Actions run #106  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49954225297  
**代码提交：** 40cb7067f61286942299f2d099d48d6590ca1111  
**状态：** PASS；pytest 33 passed，全部既有和新增基准步骤通过。

## 1. 二次机制（候选空间内）

| 真值 | seeds | B-parent rate | misspecified | not_detected | inconclusive | 平均相对 MSE 改善 | 平均 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|
| quadratic covered | 30 | 1.00 | 0.00 | 0.87 | 0.13 | -0.118 | [-0.316, 0.062] |

在 30 个二次机制 seeds 中，没有一次被标记为 misspecified。87% 的 seeds 得到 not_detected，13% 保留为 inconclusive。该结果支持当前 degree-2 模型在此受控场景下没有被 degree-3 probe 明确推翻，但不证明它在其他未测试函数族、变量遗漏或噪声结构下充分。

## 2. 三次机制（候选空间外）

| 真值 | seeds | B-parent rate | misspecified | not_detected | inconclusive | 平均相对 MSE 改善 | 平均 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|
| cubic outside grid | 30 | 1.00 | 1.00 | 0.00 | 0.00 | 1.000 | [0.999, 1.000] |

| 验证集 MSE | 二次基准 | 三次诊断 probe |
|---|---:|---:|
| 平均值 | 55.8158 | 0.0031 |

30/30 个 seeds 在验证段发现三次 probe 的 MSE 改善下界超过 10% 的工程阈值，并将模型状态映射为 model_misspecified。被测机制搜索器本身仍只包含 linear/quadratic；三次形式仅作为覆盖诊断探针，没有偷偷加入候选搜索。

## 3. 修正：父变量未决时不默认选择 B

脚本现在只有在当前窗口存在唯一 raw parent consensus 时才对该父变量执行覆盖审计。若父变量未决，结果直接保留为 inconclusive / unidentified，不把 B 当成默认目标。这样不会把模型选择器的枚举顺序伪装成因果方向证据。

## 4. 解释边界

- 本实验只检验 degree-3 probe 相对 degree-2 baseline；
- 30 个 seeds 是当前线性高斯、已知 A/B 父变量、50% 随机 do(B) 条件下的受控重复；
- 10% 相对 MSE 改善门槛是工程阈值，不是普适统计显著性标准；
- paired bootstrap 置信区间依赖验证样本代表性；当前合成环境样本近似独立，时间相关数据需另行检验；
- not_detected 不等于模型充分，可能存在未测试的对数、分段、交互、异方差、时滞或潜变量机制。

## 5. 决策

R2-C 第一项函数族覆盖审计在该受控任务中获得部分支持：对候选空间内二次机制没有误报，对候选空间外三次机制具有 100% 检出率。下一项应扩展到交互项、异方差和变量遗漏等不同错设来源，并检验多重探针下的总体误报率和校准，而不是马上宣称一般模型适配性解决。


## 复核记录（CI #107）

父变量 consensus 未决时，运行脚本不再默认 tie-break 到 B，而是返回 inconclusive / unidentified。修订后的提交 `739c078827fbaad97d2b25dd215441e26754c888` 对应 GitHub Actions run #107 全绿，pytest 33 passed，所有 R1/R2 基准及 R2-C 覆盖审计均通过。

