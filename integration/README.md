# 接入 mini-SWE-agent

本仓库的 `mini_adapter.ContextAgent` 只在模型查询前选择上下文，运行器继续保存原始工具返回和成本。适用版本为 2.1.0 的文本聊天工具调用接口。实验用的 Codex 单文件修复器走同一套策略，但它有自己的动作协议。Responses API、多模态输入和交互式人工追问超出当前适配范围。

在仓库根目录建立虚拟环境并运行上游集成测试：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'mini-swe-agent==2.1.0'
.venv/bin/python -m unittest discover -s integration -v
```

使用上游的 Python 配置入口时，确保本仓库根目录在 Python 导入路径中，保留现有的模型和环境配置，在传给 `get_agent(model, env, agent_config)` 的字典中增加以下设置：

```python
agent_config.update(agent_class="mini_adapter.ContextAgent", policy="compact", keep=3)
```

测试通过上游工厂创建真实 DefaultAgent 子类，对四种策略分别执行四步，使用上游确定性模型。逐项核验模型看见的消息条数和序列化保存的完整历史。该测试验证接口兼容和历史保留。[上游 Agent 接口](https://github.com/SWE-agent/mini-swe-agent/blob/v2.1.0/src/minisweagent/agents/default.py)
