<div align="center">

```
 ╔═════════════════════════════════════════════╗
 ║                                             ║
 ║   🔍 AgentTrace                             ║
 ║   Chrome DevTools for AI Agents             ║
 ║                                             ║
 ╚═════════════════════════════════════════════╝
```

**零依赖的 AI Agent 执行追踪 SDK — 一行代码，完整可观测**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PyPI](https://img.shields.io/badge/PyPI-0.2.0-00C7B7?logo=pypi&logoColor=white)](https://pypi.org/project/agent-trace/)
[![GitHub stars](https://img.shields.io/badge/Stars-⭐-yellow?style=flat)](https://github.com/ymstar/AgentTrace)

</div>

---

## 🤔 为什么需要它？

你的 Agent 跑了 30 秒返回了一个错误 —— 哪个步骤失败了？调了几次 LLM？Token 花了多少？中间数据是什么？

**没有可观测性的 Agent 就像黑盒。** AgentTrace 给你的 Agent 装上"行车记录仪"，执行完自动生成一个独立 HTML 文件，双击即可回放完整执行轨迹。

---

## ✨ 核心特性

| | |
|:---|:---|
| 🪶 **零依赖** | 纯 Python 标准库，`pip install` 即用，不污染你的环境 |
| 📊 **自包含 Viewer** | 生成独立 HTML 文件，无需服务端，双击即看，可分享 |
| 🔍 **全链路追踪** | 每步输入/输出/耗时/Token 消耗/错误信息，一目了然 |
| 🔌 **一行代码接入** | LangChain / OpenAI SDK / 装饰器，三种方式任选 |

---

## 🚀 Quick Start

```bash
pip install agent-trace
```

```python
from agent_trace import Tracer

tracer = Tracer("My Agent")

with tracer.step("LLM 调用", step_type="llm_call") as s:
    s.input_data = {"prompt": "你好"}
    s.output_data = {"reply": "你好！有什么可以帮你的？"}
    s.set_meta("model", "gpt-4")
    s.set_meta("tokens", {"input": 10, "output": 20})

tracer.finish()  # → output/ 生成 HTML，双击查看
```

就是这样。没有配置，没有服务端，没有额外依赖。

---

## 🔌 一行代码接入

| 方式 | 适用场景 | 接入代码 |
|:-----|:---------|:---------|
| **LangChain** | LangChain / LangGraph Agent | `callbacks=[AgentTraceCallbackHandler()]` |
| **OpenAI SDK** | 直接用 OpenAI SDK 的项目 | `tracer = patch_openai()` |
| **装饰器** | 自定义 Agent / 任意框架 | `@trace(step_type="tool_call")` |

### LangChain CallbackHandler

```python
from agent_trace.integrations.langchain import AgentTraceCallbackHandler

handler = AgentTraceCallbackHandler()

# 传入任何 LangChain Agent / Chain / LLM
result = agent.invoke(
    {"messages": [HumanMessage(content="你的问题")]},
    config={"callbacks": [handler]},
)

handler.save()  # 生成 trace HTML
```

### OpenAI SDK 自动 Patch

```python
from agent_trace.integrations.openai_patch import patch_openai

tracer = patch_openai()  # 一行启用

# 之后所有 openai 调用自动被追踪
response = client.chat.completions.create(model="gpt-4", messages=[...])

tracer.finish()  # 生成 trace HTML
```

### 装饰器

```python
from agent_trace.integrations.decorators import trace, trace_async

@trace(step_type="tool_call")
def search(query: str) -> str:
    return f"Results for {query}"

@trace_async(step_type="llm_call")
async def call_gpt(prompt: str) -> str:
    ...
```

---

## 🖥️ Viewer 预览

执行完 `tracer.finish()` 后，自动生成一个深色主题的独立 HTML Viewer：

```
┌─────────────────────────────────────────────────────────┐
│  🔍 AgentTrace     RAG问答Agent     1.6s  3 steps  ✓   │
├──────────────────┬──────────────────────────────────────┤
│                  │  📥 Input                            │
│  ▼ 🟢 LLM 调用  │  { "query": "什么是RAG？" }          │
│    0.5s · gpt-4  │                                      │
│  ▼ 🟢 检索文档   │  📤 Output                           │
│    0.3s          │  { "intent": "知识查询", ... }        │
│    ▼ 🔴 搜索引擎1│                                      │
│      ❌ timeout  │  📊 Metadata                         │
│    ▼ 🟢 搜索引擎2│  model: gpt-4                        │
│      ✓ 180ms    │  tokens: { in: 128, out: 45 }        │
│  ▶ 🟢 生成回答   │                                      │
│    0.8s · gpt-4  │                                      │
├──────────────────┴──────────────────────────────────────┤
│  🔍 搜索步骤...     ○ 全部  ○ 成功  ○ 失败              │
└─────────────────────────────────────────────────────────┘
```

- **顶部**：执行名称、总耗时、步骤数、状态
- **左侧**：可展开/折叠的步骤树，🟢 成功 🔴 失败 🟡 运行中
- **右侧**：选中步骤的 Input / Output / Metadata / 错误信息
- **底部**：搜索与状态过滤

---

## 📖 API 速查

### Tracer

```python
tracer = Tracer("任务名称", metadata={"env": "prod"})

# 创建步骤（上下文管理器）
with tracer.step("步骤名", step_type="llm_call") as s:
    s.input_data = {...}       # 设置输入
    s.output_data = {...}      # 设置输出
    s.set_meta("model", "gpt-4")  # 设置元数据
    s.fail("错误信息")         # 标记失败

    # 嵌套子步骤
    with s.child("子步骤", step_type="tool_call") as child:
        child.input_data = {...}
        child.output_data = {...}

# 装饰器方式
@tracer.trace
def my_tool(query):
    ...

# 结束并生成 HTML
path = tracer.finish(output_dir="output")
```

### step_type 类型

| 类型 | 说明 | Viewer 图标 |
|:-----|:-----|:-----------|
| `llm_call` | LLM 调用 | 🧠 |
| `tool_call` | 工具调用 | 🔧 |
| `decision` | 决策步骤 | 🔀 |
| `custom` | 自定义（默认）| 📌 |

### 集成 API

```python
# LangChain
handler = AgentTraceCallbackHandler(trace_name="My Agent")
handler.save(output_dir="output")

# OpenAI SDK
tracer = patch_openai(trace_name="My Agent")
tracer.finish()
unpatch_openai()  # 恢复原始行为

# 装饰器
@trace(step_type="tool_call", name="自定义名称", tracer=my_tracer)
def my_func(): ...

@trace_async(step_type="llm_call")
async def my_async_func(): ...
```

---

## 🎮 运行示例

```bash
# 基础示例
python examples/basic_demo.py

# LangChain 集成（无需 API key，内置 FakeListLLM）
python examples/langchain_demo.py

# OpenAI SDK Patch（无需 API key，自动 mock）
python examples/openai_patch_demo.py
```

双击打开 `output/` 下生成的 HTML 文件，即可在浏览器中查看完整执行回放。

---

## 🏗️ 项目结构

```
AgentTrace/
├── agent_trace/
│   ├── __init__.py          # 导出 Tracer + 懒加载集成
│   ├── tracer.py            # 核心 Tracer 和 StepContext
│   ├── models.py            # 数据模型 (dataclass)
│   ├── viewer.py            # HTML Viewer 生成
│   └── integrations/
│       ├── __init__.py
│       ├── langchain.py     # LangChain CallbackHandler
│       ├── openai_patch.py  # OpenAI SDK 自动 patch
│       └── decorators.py    # 增强装饰器 (sync + async)
├── examples/
│   ├── basic_demo.py
│   ├── langchain_demo.py
│   └── openai_patch_demo.py
├── output/                  # 生成的 trace HTML (gitignore)
├── LICENSE
├── README.md
└── pyproject.toml
```

---

## 🔮 Roadmap

- [x] LangChain CallbackHandler
- [x] OpenAI SDK 自动 Patch
- [x] 增强装饰器（step_type / async）
- [ ] CrewAI / AutoGen / SmolAgent 集成
- [ ] 时间轴视图（甘特图风格）
- [ ] Trace 对比（diff 两次执行）
- [ ] 自动重放动画
- [ ] OpenTelemetry 导出

---

## 🤝 Contributing

欢迎贡献！无论是 Bug 报告、功能建议还是代码 PR。

1. Fork 本仓库
2. 创建功能分支：`git checkout -b feature/my-feature`
3. 提交更改：`git commit -m 'Add my feature'`
4. 推送分支：`git push origin feature/my-feature`
5. 提交 Pull Request

请确保代码风格一致，新功能附带示例。

---

## 📄 License

[Apache License 2.0](LICENSE)

Copyright 2025 AgentTrace Contributors
