"""LangChain integration demo for AgentTrace.

This demo shows how to add AgentTrace observability to LangChain with just
one line of code. It runs in two modes:

1. With OPENAI_API_KEY: Uses a real LLM via create_react_agent
2. Without API key: Uses FakeListLLM to simulate an Agent execution

Either way, the trace is captured and an HTML viewer is generated.
"""

import os
import sys
import time

# Ensure the package is importable from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent_trace.integrations.langchain import AgentTraceCallbackHandler

# ── Create the callback handler (one-line integration) ──
handler = AgentTraceCallbackHandler()

# ── Mode Detection ──
HAS_API_KEY = bool(os.getenv("OPENAI_API_KEY"))

if HAS_API_KEY:
    # ═══════════════════════════════════════════════════════
    # Mode 1: Real LLM with LangGraph ReAct Agent
    # ═══════════════════════════════════════════════════════
    from langchain_openai import ChatOpenAI
    from langchain_core.tools import tool
    from langchain_core.messages import HumanMessage
    from langgraph.prebuilt import create_react_agent

    @tool
    def search(query: str) -> str:
        """Search the internet for information about a topic."""
        # Simulated search — replace with real search API if desired
        search_db = {
            "RAG": "RAG（Retrieval-Augmented Generation，检索增强生成）是由Meta AI于2020年提出的技术，"
                   "通过在生成前先检索相关文档来增强大语言模型的知识，减少幻觉问题。",
            "RAG论文": "截至目前，与RAG相关的学术论文已超过3000篇，涵盖Naive RAG、Advanced RAG、Modular RAG等方向。",
        }
        for key, value in search_db.items():
            if key.lower() in query.lower():
                return value
        return f"搜索结果：关于'{query}'的最新信息暂未收录。"

    @tool
    def calculator(expression: str) -> str:
        """Calculate a mathematical expression. Input should be a valid Python expression."""
        try:
            result = eval(expression, {"__builtins__": {}}, {})
            return str(result)
        except Exception as e:
            return f"计算错误: {e}"

    llm = ChatOpenAI(model="gpt-4", temperature=0)
    agent = create_react_agent(model=llm, tools=[search, calculator])

    # ── Run with callback ──
    result = agent.invoke(
        {"messages": [HumanMessage(content="什么是RAG技术？目前有多少相关论文？")]},
        config={"callbacks": [handler]},
    )
    print(f"\n🤖 Agent result: {result['messages'][-1].content}")

else:
    # ═══════════════════════════════════════════════════════
    # Mode 2: Simulated Agent with FakeListLLM (no API key needed)
    # ═══════════════════════════════════════════════════════
    print("🔑 No OPENAI_API_KEY found — running in mock mode with FakeListLLM")
    print()

    from langchain_core.language_models import FakeListLLM
    from langchain_core.tools import tool
    from langchain_core.messages import HumanMessage

    @tool
    def search(query: str) -> str:
        """Search the internet for information about a topic."""
        search_db = {
            "RAG": "RAG（Retrieval-Augmented Generation，检索增强生成）是由Meta AI于2020年提出的技术，"
                   "通过在生成前先检索相关文档来增强大语言模型的知识，减少幻觉问题。",
            "RAG论文": "截至目前，与RAG相关的学术论文已超过3000篇，涵盖Naive RAG、Advanced RAG、Modular RAG等方向。",
        }
        for key, value in search_db.items():
            if key.lower() in query.lower():
                return value
        return f"搜索结果：关于'{query}'的最新信息暂未收录。"

    @tool
    def calculator(expression: str) -> str:
        """Calculate a mathematical expression."""
        try:
            result = eval(expression, {"__builtins__": {}}, {})
            return str(result)
        except Exception as e:
            return f"计算错误: {e}"

    # Simulate a ReAct Agent execution step by step
    # (In real usage, LangChain's agent executor handles this automatically)

    # Step 1: LLM analyzes the user question
    llm = FakeListLLM(responses=[
        "I need to search for RAG information and then calculate the years.",
    ])
    llm_result = llm.invoke(
        "分析用户问题：什么是RAG技术？目前有多少相关论文？",
        config={"callbacks": [handler]},
    )
    print(f"📝 LLM分析: {llm_result}")

    # Step 2: Agent decides to call search tool
    search_result = search.invoke(
        {"query": "RAG技术综述"},
        config={"callbacks": [handler]},
    )
    print(f"🔍 搜索结果: {search_result[:80]}...")

    # Step 3: Agent decides to call calculator tool
    calc_result = calculator.invoke(
        {"expression": "2024 - 2020"},
        config={"callbacks": [handler]},
    )
    print(f"🧮 计算结果: {calc_result}")

    # Step 4: LLM generates final answer
    llm2 = FakeListLLM(responses=[
        "RAG（检索增强生成）是一种将信息检索与大语言模型结合的技术，"
        "由Meta AI于2020年提出，至今已有约4年发展历史，相关论文超过3000篇。",
    ])
    final_result = llm2.invoke(
        "根据搜索和计算结果，生成最终回答",
        config={"callbacks": [handler]},
    )
    print(f"✅ 最终回答: {final_result}")

# ── Save trace ──
output_dir = os.path.join(os.path.dirname(__file__), "..", "output")
output_path = handler.save(output_dir=output_dir)
print(f"\n📊 Trace viewer generated: {os.path.abspath(output_path)}")
print(f"   Steps captured: {len(handler._root_steps)}")
