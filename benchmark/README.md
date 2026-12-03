# 真实缺陷切片与独立判分

这两道任务抽取自 more-itertools 已修复的问题。每个任务目录包含修复前的完整目标函数、必需的标准库导入和一份可交给模型的问题说明。执行器只需向模型提供这个目录中的源码和说明。判分程序、固定版本记录和上游修复均位于任务输入之外。

| 任务 | 真实问题 | 原版 | 上游参考修复 |
| --- | --- | --- | --- |
| windowed | 正窗口宽度时，空输入会额外产出全填充值窗口。[Issue #462](https://github.com/more-itertools/more-itertools/issues/462) · [修复 PR #645](https://github.com/more-itertools/more-itertools/pull/645) | 5/7 个测试方法通过 | 7/7 |
| singleton | one 和 only 在基数不符时可能丢弃调用方提供的异常，或者因为尝试格式化元素而抛出另一个错误。[Issue #1240](https://github.com/more-itertools/more-itertools/issues/1240) · [上游修复](https://github.com/more-itertools/more-itertools/commit/def2dabea858b6ecb84ee0c52e6e07929f2c409c) | 3/6 个测试方法通过 | 6/6 |

在仓库根目录运行下列命令。第一条回放故障版本，预期退出码为 1。第二条对执行器结果中的 final_source 判分。第三条下载四份固定提交的源码、验证 SHA-256、重建任务文件，并校准判分器。下载后的校准也支持使用本地文件 `--source-dir DIR`，文件名为完整提交 SHA 加 `.py`。

```sh
python3 benchmark/grade.py windowed --source benchmark/windowed/task.py
python3 benchmark/grade.py windowed --result run.json
python3 benchmark/calibrate.py
```

候选代码在临时目录的独立 Python 进程中运行，限时 10 秒。这个边界用来控制实验相互干扰；请仅在已隔离的环境中执行未经审查的候选代码。判分覆盖任务回归和代表性的既有行为，结果只适用于提取的函数与当前用例。题目和上游修复公开，模型可能在训练时接触过它们。

上游函数按随附的 [MIT 许可证](LICENSE.more-itertools) 分发。

## 完整库中的上游回归测试

可在 Python 3.12+ 重做第二层验收。脚本在临时目录展开完整上游原版，为每项候选单独恢复原始源码，只替换目标函数，再通过库的公开导入入口运行上游测试。原版与上游修复用作阴性、阳性对照。首次需要联网下载固定提交的 Git 归档，已有归档可用 `--archive-dir DIR` 复用。

```sh
python3 benchmark/upstream_check.py --output /tmp/upstream-results.json
```

- **windowed** 的修复提交中，`WindowedTests` 的 6 个方法在有问题的原版也全部通过。后续上游版本补充了 `test_empty_seq`。验收组合原有 6 个方法与该回归方法，原版通过 6/7，上游参考修复和四种策略生成的每份代码均通过 7/7。[修复时的测试类](https://github.com/more-itertools/more-itertools/blob/9a1168a13e38e35396d1f4722f4a204f585cdda1/tests/test_more.py) · [补充空输入测试的版本](https://github.com/more-itertools/more-itertools/blob/def2dabea858b6ecb84ee0c52e6e07929f2c409c/tests/test_more.py)
- **singleton** 使用上游修复提交的 `OneTests`、`OnlyTests` 共 12 个方法。原版有 4 个失败，上游参考修复和四种策略生成的每份代码全部通过。以上复验针对受影响测试类；上游全项目测试套件另有其他功能与平台依赖。[上游测试源码](https://github.com/more-itertools/more-itertools/blob/def2dabea858b6ecb84ee0c52e6e07929f2c409c/tests/test_more.py) · [逐策略结果、SHA 和版本](upstream-results.json)
