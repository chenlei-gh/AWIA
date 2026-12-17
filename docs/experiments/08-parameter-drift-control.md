# 参数漂移负对照

**目的：** 检查候选结构修订器是否会把纯参数变化误判为因果结构变化。

## 生成机制

变化前：

```
B = 2A + noise_B   (除随机 do(B) 样本外)
C = 3B + noise_C
```

变化后：

```
B = 2A + noise_B   (除随机 do(B) 样本外)
C = 2B + noise_C
```

C 的父变量始终是 B，只有作用系数从 3 变为 2。实验保留 0.5 的随机 do(B)，使 B 在部分样本中独立于 A；B 的非干预方程噪声为 0，以便与观察等价实验保持相同控制条件。

## 指标

- fixed-parent 与 candidate-revision 的变化后 prequential MSE；
- 最终是否选择真实父变量 B；
- 是否以 BIC gap ≥ 2.0 的证据强度错误地选择 A。

## 运行

```bash
python examples/run_parameter_drift_control.py
```

该负对照只覆盖已知线性候选父集 {A,B}。它不检验隐藏混杂、非线性或测量过程变化。若模型在此场景频繁选择 A，应优先检查窗口、模型评分和误报率，而不是将其解释为新机制发现能力。
