# R2-A：机制细胞数据模型验收

**首次实现提交：** 206382bbe8730842b0bead20eb99ba12cf241974  
**首次 CI：** GitHub Actions run #91  
**Run：** https://github.com/chenlei-gh/AWIA/actions/runs/49949671094  
**首次结果：** PASS；pytest 19 passed。

本轮补充数据对象不变量测试，覆盖未知证据类型、候选证据引用完整性、重复 candidate ID、候选 target 一致性、混合 metric 和 evaluation split 不可比较。该补强与 R2-B 实现一起进入后续 CI。
