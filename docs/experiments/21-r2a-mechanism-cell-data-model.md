# R2-A：机制细胞数据模型

**版本：** 0.1  
**状态：** 最小数据结构原型  
**开始条件：** R1-F 在限定条件下通过；CI #90 全绿。

## 1. 设计目标

R1 暴露出三个必须在数据结构层分开的概念：
1. 预测评分最优的候选机制；
2. 已识别、部分识别或未识别的因果结论；
3. 支撑上述结论的观察、干预、测量诊断、模型诊断和环境证据。

R2-A 只定义可审计的数据对象，不实现自动因果发现，不制造 posterior 概率，也不把 BIC winner 当作因果真值。

## 2. 核心对象

### EvidenceRef

保存证据指针和语义：
- observation；
- intervention_assignment；
- intervention_received；
- measurement_diagnostic；
- model_diagnostic；
- environment_context；
- external_reference。

assignment 与 received 是不同枚举值，不可相互替代。证据内容本身应存放在数据集、实验记录或外部存储中，cell 只保存可追溯引用。

### MechanismCandidate

显式保存：
- candidate_id / target；
- 父变量集合 parents；
- 独立的 function_family（linear、quadratic、polynomial、nonparametric、unknown）；
- 参数名和值；
- noise_model；
- environment_scope；
- version；
- evidence_ids。

父集和函数族分开表示。同一个父集 B 可以分别对应 linear 与 quadratic 候选，不得因函数族变化而隐式改写父集。

### CandidateScore

只保存候选在指定评价集上的数值评分（例如 BIC、NLL、MSE、RMSE）、评价分割和对应证据引用。评分本身不提供因果识别语义。

### MechanismCell

保存同一目标变量的候选集、评分、证据、可选的预测选择结果、独立的 CausalAssessment 和 cell revision。允许同时出现：
- selected_candidate_id 已有值；
- assessment.status 仍为 unidentified 或 partially_identified。

这是有意设计：系统可以知道哪个候选预测更好，同时承认其因果身份尚未被识别。

## 3. 不变量

1. 同一 cell 中候选机制的 target 必须相同。
2. cell 内 candidate_id 和 evidence_id 必须唯一。
3. 候选与评分引用的 evidence 必须存在。
4. 父变量不重复，目标不能作为自己的父变量。
5. 数值参数和分数必须是有限数。
6. 选择一个预测候选，不改变 assessment。
7. identified 状态来自独立的证据评估，不由 predictive_winner 自动设置。
8. 不比较不同指标或不同 evaluation split 的分数大小。

## 4. 当前代码

- `src/awia/mechanism_cell.py`
- `src/awia/causal_status.py`
- 单元测试：`tests/test_minimal.py`

`predictive_winner` 只在同一指标、同一 evaluation split 内选择最小损失/最小 BIC；若评分类型或 split 混合则拒绝比较。

## 5. 非目标

当前对象不是：
- 完整概率图模型；
- 自动潜变量发现算法；
- 完整 FCI/PAG 图存储；
- 自动符号回归系统；
- 机制 posterior 计算器；
- 张量网络实现。

后续只有当评分标定、候选空间生成和证据条件可计算时，才增加概率和后验字段。

## 6. R2-A 验收与下一步

R2-A 通过条件：
- 数据对象可表达不同父集与函数族；
- 预测选择与因果状态可以并存而不混淆；
- assignment / received 证据不会被混同；
- 所有引用完整且版本可追踪；
- 测试覆盖无效对象拒绝、状态保持和跨分割评分比较拒绝。

R2-A 通过后进入 R2-B：实现明确的线性/二次函数候选和参数估计，并用 R1-C 非线性基准证明模型能在父集不变时优先更新函数族，而不是不断切换父变量。
