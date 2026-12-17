# 优先权审查与相关工作

**版本：** 0.1  
**状态：** 初步审查；持续更新  
**更新：** 2026-12-17

本文件的目的不是证明 AWIA 已经新颖，而是尽早排除“重新命名已有技术”的风险。

## 1. 非平稳因果发现：CD-NOD

Huang et al. (2020) 的 CD-NOD 研究异质/非平稳数据中的因果发现，检测局部机制变化，恢复观测变量因果骨架与方向，并估计机制变化的驱动因素。论文还讨论了非平稳性与软干预的联系。

来源：
- JMLR 论文页：https://jmlr.org/papers/v21/19-232.html
- PDF：https://jmlr.org/papers/volume21/19-232/19-232.pdf

**对 AWIA 的影响：** “发现机制变化”不是原创主张。AWIA 必须进一步证明机制候选管理、主动证伪、机制版本修订和下游有效性维护的联合过程有额外价值。

## 2. 干预式因果表示学习

Varici et al. (2025), *Score-based Causal Representation Learning: Linear and General Transformations*, JMLR 26(112), 1–90.

论文研究未知观测变换下的潜在因果变量与图识别。在论文给定的模型条件下，线性变换情形的一类保证使用每个节点一次随机硬干预；一般变换情形给出每个节点两次随机硬干预的识别结果，并讨论软干预下的部分识别。

来源：
- JMLR：https://jmlr.org/papers/v26/24-0194.html
- Google Research：https://research.google/pubs/score-based-causal-representation-learning-linear-and-general-transformations/

**对 AWIA 的影响：** 不得声称系统能在任意观察条件下自主识别真实潜变量。必须显式陈述干预设计、混杂、可识别性和观测映射假设。

## 3. 对象中心表示：Slot Attention

Locatello et al. (2020), *Object-Centric Learning with Slot Attention*, NeurIPS 2020.

Slot Attention 将感知特征映射为一组可交换 slots，通过竞争式迭代绑定输入中的对象或实体。它提供对象中心表示方法，但对象分解本身不等于因果发现，也不保证任意组合泛化。

来源：
- NeurIPS：https://proceedings.neurips.cc/paper/2020/hash/8511df98c02ab60aea1b2356c013bc0f-Abstract.html

**对 AWIA 的影响：** “从原始观测发现对象”已有重要先例。AWIA 的差异不能只依赖对象中心表示。

## 4. 对象中心因果世界模型：STICA

Nishimoto & Matsubara, *Object-Centric World Models for Causality-Aware Reinforcement Learning*，AAAI-26（预印本于 2025 年发布）。

STICA 将对象中心 Transformer 世界模型与因果感知策略/价值网络结合，用于对象丰富环境中的因果感知强化学习。

来源：
- arXiv：https://arxiv.org/abs/2511.14262
- AAAI-26 论文：https://ojs.aaai.org/index.php/AAAI/article/download/39642/43603

**对 AWIA 的影响：** 对象中心世界模型 + 因果感知决策的简单组合已经有直接先例。AWIA 应聚焦持续机制修订、机制语言变化及其严格验证，而不是重复该组合。

## 5. 测试时学习记忆：Titans

Behrouz, Zhong & Mirrokni (2025), *Titans: Learning to Memorize at Test Time*, NeurIPS 2025.

Titans 提出神经长期记忆模块，与短期上下文处理结合，并研究测试时记忆、长上下文和多类任务。

来源：
- NeurIPS：https://proceedings.neurips.cc/paper_files/paper/2025/hash/a4ca07aa108036f80cbb5b82285fd4b1-Abstract-Conference.html

**对 AWIA 的影响：** 长期神经记忆不是空白领域。AWIA 需要区分“记住过去”与“维护有证据、有适用域、可被证伪的机制知识”。

## 6. 信念维护与依赖回溯：Truth Maintenance Systems

Doyle (1979), *A Truth Maintenance System*, Artificial Intelligence 12(3), 231–272.

TMS 记录信念的理由，并在假设被推翻时修订信念集合；包括依赖导向回溯和解释机制。

来源：
- DOI：https://doi.org/10.1016/0004-3702(79)90008-0
- MIT DSpace：https://dspace.mit.edu/entities/publication/5377b306-4ecc-4687-b1f5-78cbb4a0543a

**对 AWIA 的影响：** “下游结论依赖某假设，假设撤销后追踪并修订结论”不是新发明。研究应比较 TMS 与面向动态因果机制的依赖维护，证明机制语义和实验反馈是否带来新增能力。

## 7. 潜在混杂因果发现：FCI 与 PAG

Spirtes、Meek 与 Richardson 的 FCI 工作研究在潜在变量和选择偏差可能存在时的因果发现。FCI 不应被简单理解为“总能恢复唯一完整 DAG”；它在相应假设和条件下返回观察变量上的部分祖先图（PAG），表达数据支持的祖先约束、潜在混杂可能性及尚未定向的边端点。圆圈端点代表方向/祖先关系仍不确定。FCI 的 anytime 版本也明确指出，提前停止可能得到信息较少、包含更多“无法判断”的结果；最坏情况下条件独立性测试数量可随变量数呈指数增长。

来源：
- Spirtes, P. (2001), *An Anytime Algorithm for Causal Inference*, Proceedings of the Eighteenth International Conference on Machine Learning：https://proceedings.mlr.press/r3/spirtes01a/spirtes01a.pdf
- Spirtes, Glymour & Scheines, *Causation, Prediction, and Search*, 2nd ed., MIT Press (2001)：https://mitpress.mit.edu/9780262527927/causation-prediction-and-search/
- FCI 与 PAG 的潜在变量背景综述：https://pmc.ncbi.nlm.nih.gov/articles/PMC6096780/

**对 AWIA 的影响：** 潜在混杂不是尚无人解决的问题。AWIA 必须与 FCI/PAG 或适用的 FCI 家族方法比较，不能仅以“增加隐藏变量模块”作为原创性主张。系统应允许保留部分识别结果，而不是把观察数据中的单一最佳回归变量直接升级为直接因果边。另一方面，FCI 的正确性依赖其条件独立性、忠实性等假设，有限样本和高维条件集也有代价；必须在匹配假设和预算下比较。

R1-B 采用 U → A、U → C，且只有 A、B、C 可观测的设置。此时纯观察数据中的 A-C 关联不能唯一判定 A → C 还是潜在共同原因。实验已显示当前二候选 BIC 机制修订器在 30/30 seeds 中错误地把 A 选作直接父变量；独立随机 do(A) 数据则令 A-C 斜率接近零。该结果是当前模型的失败证据，不是对 FCI 或一般潜变量方法的否定。

## 8. 算术张量几何（ATG）

OpenAI, *Arithmetic tensor geometry*, OpenAI Math Release preprint, 2026-12-11 edition.

论文研究代数张量在不同数域嵌入处的近似，以及共享索引的加权线长下界。共享索引集合 I 的成本使用其平面凸包半周长乘以索引维数的二进制对数。论文允许欧氏范数小误差和模高次 2 的整除误差，并在特定条件下证明渐近线长下界。

来源：
- 官方仓库说明：https://github.com/openai/math/blob/main/preprints/Arithmetic-tensor-geometry-December-11-2026/README.md
- LaTeX 原文：https://github.com/openai/math/blob/main/preprints/Arithmetic-tensor-geometry-December-11-2026/build/main.tex

**对 AWIA 的影响：** ATG 是张量复杂度/数论方向的数学理论，不是 AI 架构。它不能直接推出因果识别、机制发现或更强智能。可研究的桥接问题是：在明确的张量网络实现模型中，共享索引的几何成本是否能约束通信/表示成本。

## 9. 当前最近邻与差异表

| AWIA 候选主张 | 最近邻工作 | 不能声称的内容 | 需要证明的差异 |
|---|---|---|---|
| 机制变化检测 | CD-NOD | 首次发现非平稳机制 | 在线候选机制修订及有效域维护有额外收益 |
| 潜在变量与因果图恢复 | Score-based CRL、FCI/PAG | 任意潜在因果变量可识别或总能恢复唯一 DAG | 在潜在混杂下维护部分识别并与干预证据联合修订 |
| 对象中心状态 | Slot Attention、STICA | 对象中心表示本身是新架构 | 对象/机制结构可因证据而修改 |
| 因果世界模型 | STICA 等 | 首次结合世界模型和因果决策 | 机制程序、干预与版本修订的统一闭环 |
| 长期知识维护 | Titans、TMS | 首次具有长期记忆或依赖回溯 | 机制证据、有效域和行动后果的统一更新 |
| 机制表达进化 | 符号回归、自动科学发现 | 首次自主发现公式 | 新变量/算子生成能跨任务复用且净成本下降 |
| 张量几何计算 | OpenAI ATG | ATG 已证明新 AI 架构 | 建立有效的张量网络—物理计算成本桥接定理 |

## 10. 尚待审查的文献

后续必须继续查找：
- 符号回归与程序合成中的开放式算子/语法发现；
- 自动科学发现与主动实验系统；
- 结构变化检测、在线因果发现与机制迁移；
- 模型修订、非单调逻辑、TMS、数据库视图维护；
- 张量网络、通信复杂度、分布式计算和几何嵌入；
- 组合泛化与对象中心世界模型的理论限制。

在完成这些审查前，不对“首次提出”“无人研究”“超越现有架构”作任何表述。
