# SymPy 真实任务的本机测试校准

在同一个 SWE-bench Verified 实例 `sympy__sympy-15599` 上，用发布的 test patch、FAIL_TO_PASS 和 PASS_TO_PASS 名单执行测试。每个候选使用单独解压的干净源码，并做 SHA-256 校验。模型轨迹归档的最后一次工具输出展示了补丁全文，可恢复为候选补丁；参考补丁来自专门用于评测的官方任务行。[任务数据集](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified) · [SymPy 基准提交](https://github.com/sympy/sympy/tree/5e17a90c19f7eecfa10c1ab872648ae7e2131323) · [候选轨迹](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories/blob/773748a7c1222e8a642a7059821498e14293562a/swebench_verified_raw/gpt-5-mini/sympy__sympy-15599/sympy__sympy-15599.traj.json)

| 运行的源码版本 | FAIL_TO_PASS | PASS_TO_PASS | 首个失败位置 |
| --- | ---: | ---: | --- |
| 原始提交 | 0/1 | 80/80 | `test_Mod` 中新加入的整数符号取模断言（第 1667 行） |
| 历史轨迹展示的候选补丁 | 0/1 | 80/80 | `test_Mod` 中已有的符号浮点取模断言（第 1540 行） |
| 官方参考补丁，作为正控 | 1/1 | 80/80 | 全部通过 |

模型在轨迹里单独运行示例时输出了期望的 `Mod(k, 2)`，然而同一个 `test_Mod` 函数也检验浮点数的行为。候选补丁在这条既有断言提前中止。这说明单看提交或示例输出，会错过对已有行为的回归。候选验收结果与发布者的未解决标签一致；参考补丁仅验证本机的验收程序。[逐组结果](results.json)

## 运行条件与复现

本次使用 macOS arm64、CPython 3.9.6、pytest 7.4.4 和 mpmath 1.2.1。脚本校验归档、任务输入和轨迹，分别解压三份源码，应用同一个测试补丁；用 JUnit XML 核对 81 个指定测试的名字、数量、跳过与错误状态。共执行 243 项测试。此处结果覆盖指定任务在本机的验证，官方 Docker 环境的复现与整个 Verified 集的分数须另行测量。

在仓库根目录运行，依赖 git、tar、curl 和可用的 Python 3.9。

```sh
work=$(mktemp -d)
sh experiments/swebench/fetch.sh "$work"
python3.9 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install -r experiments/swebench/requirements-py39.txt
"$work/venv/bin/python" experiments/swebench/check.py "$work" > "$work/results.json"
diff -u experiments/swebench/results.json "$work/results.json"
```

本机的 `/usr/bin/python3` 提供了 Python 3.9.6。任务和参考答案仅供校准；批量模型实验需将验收数据与模型工作区隔离。

对新的候选源文件，可只跑该候选的 81 项，输出中同时记录被测文件的 SHA-256。候选文件将在独立临时目录替换相对路径 `sympy/core/mod.py`。执行前应审阅候选的修改内容。

```sh
"$work/venv/bin/python" experiments/swebench/check.py "$work" --candidate-source /path/to/mod.py
```

这个实例的原始问题描述附带了一个修复建议的 diff。若另行做无示例补丁的行为描述实验，应同时公布改述后的提示词，并将任务条件的变化列入报告。

## 在相同基准源码上重新请求模型

四个新候选已完成本机指定测试。模型为 gpt-6.2-sol，K=1，上限 6 步。已知目标为单个文件 `sympy/core/mod.py`。[公布的行为说明](live/prompt.txt) 去掉原始数据中的示范补丁与链接，保留触发条件和预期行为。模型侧通过独立进程接收固定说明、按策略筛选的动作和工具结果。测试补丁和答案只用于验收。

| 策略 | 提交步数 | 模型服务输入 token | FAIL_TO_PASS | PASS_TO_PASS |
| --- | ---: | ---: | ---: | ---: |
| 完整历史 | 3 | 43,106 | 1/1 | 80/80 |
| 最近一轮 | 3 | 41,264 | 1/1 | 80/80 |
| 精确去重 | 3 | 43,104 | 1/1 | 80/80 |
| 最近一轮并保留失败轮 | 4 | 56,229 | 1/1 | 80/80 |

使用上文准备的 Python 3.9 环境和输入目录，重建每轮提示摘要与补丁，独立运行四份候选，共 324 项测试，并与存档对照：

```sh
"$work/venv/bin/python" experiments/swebench/live/verify.py "$work" > "$work/live-grades.json"
diff -u experiments/swebench/live/grades.json "$work/live-grades.json"
```

使用真实模型重复生成时，可从已校验源码归档中取出目标文件，让运行器仅读取该模块：

```sh
mkdir -p "$work/task"
tar -xOf "$work/base.tar.gz" sympy-5e17a90c19f7eecfa10c1ab872648ae7e2131323/sympy/core/mod.py > "$work/task/mod.py"
python3 live_runner.py --workspace "$work/task" --target mod.py \
  --task-file experiments/swebench/live/prompt.txt --model gpt-6.2-sol \
  --policy compact --keep 1 --max-steps 6 --output "$work/new-trial.json"
```

[四份新补丁、动作记录与上游许可证](live) · [绑定到候选文件指纹的测试结果](live/grades.json)
