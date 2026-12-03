# Coding Agent Context Lab

编程助手修复同一个缺陷时，哪些历史信息值得再次发给模型？本项目将上下文策略接入 Agent 的模型查询入口，保留完整执行记录，比较输入体积、真实模型用量、补丁正确性和按时提交情况。

**在 5 个开源仓库的 15 条轨迹上，保留最近三轮使累计可见文本减少 60.16%；额外保留最近一次失败轮，仍减少 59.46%。** 精确去重只在 4 题中节省文本。真实模型修复实验还发现，在相同提示下，第一次不同的编辑就可能改变整个结果。[详细中文项目汇报](report/PROJECT_REPORT.md) · [逐题数据](experiments/multi/results.json)

![15 个实例中三种策略相对于完整历史的累计可见文本节省百分比](report/offline-savings.png)

## 如何读这个项目

| 想回答的问题 | 对应实现和证据 |
| --- | --- |
| 模型每一步究竟看见哪些消息？ | [四种策略](policies.py)与 [mini-SWE-agent 2.1.0 适配器](integration/README.md) |
| 首个 SymPy 案例能否代表其他仓库？ | [首个演示](experiments/sympy-15599/README.md)、[固定 15 题的离线回放](experiments/multi/README.md) |
| 输入更短能省多少 token？是否修好并交付？ | [真实模型运行器](live_runner.py)、[两项 more-itertools 任务](benchmark/README.md)、[12 次运行明细](report/repair-trials.csv) |
| 过早丢掉旧报错会发生什么？ | [受控记忆实验](context_probe.py)、[模型实际输入和答案](experiments/recall) |
| 在真实 SWE-bench 实例上，补丁能否通过原项目的回归测试？ | [SymPy 81 项测试与校准](experiments/swebench/README.md)、[新生成的候选补丁](experiments/swebench/live) |

## 快速复现

在仓库根目录执行。下面三条操作只用 Python 标准库，测试和评分针对仓库中已审阅的公开样例。

```sh
python3 -m unittest discover -s tests -v
python3 report/live_summary.py > /tmp/context-repairs.csv
diff -u report/repair-trials.csv /tmp/context-repairs.csv
```

若要按原动作重新计算 15 题，执行下列命令。首次下载要求网络可用；后续直接读取固定版本并校验 SHA-256。

```sh
python3 experiments/multi/run.py --cache /tmp/context-lab-traces > /tmp/context-multi.json
diff -u experiments/multi/results.json /tmp/context-multi.json
```

若要重新生成补丁，在已登录且有模型访问权限的 Codex CLI 环境中执行。每步启动独立会话，动作仅含读取文件、替换唯一文本和提交。该操作消耗模型配额；实际输出可随采样变化。

```sh
python3 live_runner.py --workspace benchmark/windowed --task-file benchmark/windowed/prompt.txt \
  --policy compact --keep 1 --model gpt-6.2-sol --max-steps 6 \
  --output /tmp/windowed.json --write-patch /tmp/windowed.patch
```

逐步回放字节、服务端输入 token 与实际账单采用不同口径。报告列出模型、任务来源、缓存 token、运行限制、各项验收标准，以及哪些结论仍需在更长任务上检验。
