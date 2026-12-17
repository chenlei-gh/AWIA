# R2-A：机制细胞数据模型

**状态：** 首次实现完成，CI #91 通过；当前补强边界测试。

## 目标

将候选机制、预测评分、证据引用和因果识别状态分开。预测评分最优的候选可以被选作当前预测器，但不得自动成为已识别因果机制。

## 对象

- EvidenceRef：证据 ID、类型、来源、环境、实验和假设。
- MechanismCandidate：目标、父集、函数族、参数、噪声模型、环境范围、版本和证据引用。
- CandidateScore：候选、评分指标、评分值、证据和评价分割。
- MechanismCell：候选集合、评分、证据、预测选择、因果评估和修订版本。

## 不变量

候选父集不重复，目标不能成为自身父变量；候选 target 与 cell target 一致；所有 evidence 引用必须存在；评分必须在同一 metric 和同一 evaluation split 内比较；assignment 与 received 为不同证据类型；预测选择不修改因果状态。

## 代码

src/awia/mechanism_cell.py
src/awia/causal_status.py
单元测试位于 tests/test_minimal.py。

## 当前限制

此模型不计算 posterior，不自动推断候选空间是否完整，不识别潜变量，也不自动判定函数族是否充分。证据和诊断仍由调用方显式提供。

## 验收记录

首次实现 CI #91 通过（pytest 19 passed）。当前补充未知证据类型、引用完整性、重复 ID、目标一致性和混合评分不可比测试；扩展后的测试与 R2-B 实验一起执行 CI。
