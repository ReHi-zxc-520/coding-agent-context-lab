# Coding Agent Context Lab

Coding Agent 修一个真实 Issue 时，需要把多少历史重新发给模型？这个项目以 mini-SWE-agent 执行轨迹为输入，比较历史保留策略，并记录它们在哪一步开始丢失信息。

## 实验 01 · SymPy 取模化简

案例来自 SWE-bench Verified 的 `sympy__sympy-15599`，涉及整数符号表达式 `Mod(3*i, 2)` 的化简。数据集发布者记录的模型标签为 `gpt-5-mini`，轨迹含 13 次模型回复。原运行退出状态为 Submitted，发布者给出的 resolved 为 false。[上游改动](https://github.com/sympy/sympy/pull/15599) · [轨迹数据集](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories)

| 策略 | 13 次请求累计可见文本字节 | 相对完整历史减少 |
| --- | ---: | ---: |
| 完整历史 | 350,119 | — |
| 固定任务说明，保留最近 3 个完整交互轮次 | 174,393 | 50.2% |
| 固定完整历史，对逐字相同的工具输出保留首份并引用 | 289,369 | 17.4% |

**从一条轨迹理解差别。** 第 2 步读取了 `sympy/core/mod.py`。第 3 步尝试打补丁，命令报错。第 4 步再读同一文件，两次结果逐字相同。去重策略可以用一条指向第 2 步输出的消息位置引用代替重复文本，原文仍在上下文中。第 5 步成功写入，第 6 步同一条读取命令返回了新内容，策略完整保留了它。相比之下，滑动窗口在第 7 次请求时已经移除了第 3 步的报错详情。[逐步结果](experiments/sympy-15599/result.json)

**指标口径。** 在每个已记录的模型回复之前，统计当时可见的消息正文、工具名和参数的 UTF-8 字节，再跨请求求和。排除接口封装、消息 ID 和导出器附加字段。三种策略都沿用同一条已录制的动作序列。实际 token、缓存命中、费用和更换策略后的修复成功率需通过在线对照实验测量。本实验处理单任务文本轨迹。

## 本地复现

使用 Python 3.10+ 和 curl。首次下载公开轨迹后可离线回放，无需模型凭据。下列命令在仓库根目录执行。

```sh
dataset=https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories
revision=773748a7c1222e8a642a7059821498e14293562a
instance=sympy__sympy-15599
curl -fL "$dataset/resolve/$revision/swebench_verified_raw/gpt-5-mini/$instance/$instance.traj.json" -o sample.traj.json
python3 -c "import hashlib, pathlib; assert hashlib.sha256(pathlib.Path('sample.traj.json').read_bytes()).hexdigest() == 'd060bea90a5ecb1e33214cbf458e43d93810f2b455fa9e714e039af4f7ac1a28'"
python3 -m unittest discover -s tests -v
python3 replay.py sample.traj.json > /tmp/context-lab-result.json
diff -u experiments/sympy-15599/result.json /tmp/context-lab-result.json
```

## 阅读与开发顺序

1. 阅读 [mini-SWE-agent 核心循环](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/agents/default.py)，跟踪一次模型请求、一次工具返回和下一轮消息。
2. 在本仓库 [replay.py](replay.py) 对照同一步的三种历史长度，修改 `--keep` 检查窗口大小的影响。[测试](tests/test_replay.py) 涵盖多工具返回、中文参数、退出标记与文件内容变动。
3. 下一个里程碑是把历史选择接入真实模型调用，同时保留原始轨迹。用相同模型和预算生成两版补丁，再用 [SWE-bench 官方评测](https://www.swebench.com/SWE-bench/guides/evaluation/) 比较解决题数和实际用量。
