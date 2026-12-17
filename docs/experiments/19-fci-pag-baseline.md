# R1-F：FCI/PAG 潜在混杂对照

## 目的

将当前 AWIA 二候选 BIC 选择器与一个已有的潜在变量因果发现方法进行对照。这里采用 causal-learn 提供的 FCI 实现；FCI 输出 PAG，而不是强制输出唯一完整 DAG。

## 实现依据

- causal-learn 文档版本：0.1.3.6。
- Python API：causallearn.search.ConstraintBased.FCI.fci。
- 输入：numpy 样本矩阵。
- 独立性检验：Fisher-Z（线性高斯设置）。
- 输出：GeneralGraph / PAG 和边属性。
- FCI 文档说明：若边带 nl 属性，代表没有潜在混杂；若不带 nl，则可能存在潜在混杂；dd 表示 definitely direct，pd 表示 possibly direct。
- 本基准将 FCI 作为对照算法，不将其内部表示与 AWIA 机制细胞混为一谈。

来源：
- FCI API 文档：https://causal-learn.readthedocs.io/en/latest/search_methods_index/Constraint-based%20causal%20discovery%20methods/FCI.html
- causal-learn 项目与安装说明：https://github.com/py-why/causal-learn

## 数据

与 R1-B 相同：
- 观察环境：U→A、U→C；B 独立；无 A→C、B→C。
- 干预环境：随机 do(A)，A 独立于 U，C 方程仍由 U 驱动。
- 每个环境 1,000 样本，30 seeds。
- 传入 FCI 的列只有 A、B、C；隐藏 U 不输入算法。

## 预期性质

观察数据中 A 与 C 强相关，但只有两个相关的观测变量，直接边和潜在共同原因不可由该观察分布唯一地区分。因此合理结果应保留 A-C 邻接，但不强行把边定向为 A→C。FCI 的 circle endpoints/PAG 机制用于表达这种未决关系。

在随机 do(A) 环境中，A 与 C 独立，FCI 应移除 A-C 邻接。这里是对干预后分布的独立图分析，不等价于在同一混合数据上运行一个完整的 interventional FCI 算法。

## 限制

- 仅三个观测变量和一个潜在高斯共同原因；
- Fisher-Z 检验与线性高斯设置匹配，不代表非参数稳健性；
- 30 seeds 是基准重复；
- FCI 的正确性仍依赖其图模型、独立性/忠实性及样本条件；
- 此实验不是对所有 FCI 变体或所有潜变量发现方法的比较。


## 运行兼容性说明

本仓库将 `causal-learn==0.1.3.6` 固定为可复现基线。该版本在本实验中返回默认节点名 `X1/X2/X3`（按输入列顺序对应 A/B/C）；传入较新版本使用的 `node_names` 关键字不会改变该版本的默认节点标签。因此基准代码按列序索引标签，而不假定显示名称一定为 A/B/C。

## 运行验收

GitHub Actions run #87 对 30 个独立 seeds 执行观察数据和随机 do(A) 数据的 FCI。除结构约束外，脚本还把 PAG circle-circle 约束传入 AWIA 因果状态保护层，并验证仅有 BIC 分数时不能产生因果识别状态。具体数值见后续结果记录。
