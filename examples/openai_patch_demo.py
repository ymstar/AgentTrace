"""OpenAI SDK auto-patch demo for AgentTrace.

This demo shows how to add AgentTrace observability to any code using the
OpenAI Python SDK with just one line of code.

It runs in two modes:
1. With OPENAI_API_KEY: Uses real OpenAI API calls
2. Without API key: Uses mock responses to simulate multi-step Agent execution

Either way, the trace is captured and an HTML viewer is generated.
"""

import os
import sys

# Ensure the package is importable from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent_trace.integrations.openai_patch import patch_openai, unpatch_openai

HAS_API_KEY = bool(os.getenv("OPENAI_API_KEY"))

if HAS_API_KEY:
    # ═══════════════════════════════════════════════════════
    # Mode 1: Real OpenAI API calls
    # ═══════════════════════════════════════════════════════
    import openai

    # One-line integration: patch the OpenAI SDK
    tracer = patch_openai(trace_name="OpenAI Multi-Step Agent")

    client = openai.OpenAI()

    # Step 1: Analyze user question
    print("📝 Step 1: Analyzing user question...")
    response1 = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "你是一个智能助手，擅长分析问题并调用工具。"},
            {"role": "user", "content": "什么是RAG技术？目前有多少相关论文？"},
        ],
    )
    print(f"   分析结果: {response1.choices[0].message.content[:80]}...")

    # Step 2: Search for information (simulated via function calling)
    print("🔍 Step 2: Searching for information...")
    response2 = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "你是一个搜索助手。"},
            {"role": "user", "content": "搜索RAG技术的最新研究进展"},
        ],
    )
    print(f"   搜索结果: {response2.choices[0].message.content[:80]}...")

    # Step 3: Generate final answer
    print("✅ Step 3: Generating final answer...")
    response3 = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "你是一个总结助手。"},
            {"role": "user", "content": "总结RAG技术的核心要点"},
        ],
    )
    print(f"   最终回答: {response3.choices[0].message.content[:80]}...")

else:
    # ═══════════════════════════════════════════════════════
    # Mode 2: Mock mode (no API key needed)
    # ═══════════════════════════════════════════════════════
    print("🔑 No OPENAI_API_KEY found — running in mock mode")
    print()

    import openai
    import json
    from unittest.mock import MagicMock, patch as mock_patch

    # One-line integration: patch the OpenAI SDK
    tracer = patch_openai(trace_name="OpenAI Multi-Step Agent (Mock)")

    # Create mock responses
    def create_mock_response(content: str, model: str = "gpt-4", prompt_tokens: int = 100, completion_tokens: int = 50):
        """Create a mock OpenAI ChatCompletion response."""
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock()]
        mock_resp.choices[0].message.content = content
        mock_resp.choices[0].message.tool_calls = None
        mock_resp.choices[0].message.function_call = None
        mock_resp.model = model
        mock_resp.usage = MagicMock()
        mock_resp.usage.prompt_tokens = prompt_tokens
        mock_resp.usage.completion_tokens = completion_tokens
        return mock_resp

    # Save the already-patched original (which is our tracer wrapper)
    # We need to intercept at a higher level to inject mock data
    # Since patch_openai already patched the class method, we need to call
    # through the patched method but with mock responses underneath

    # Strategy: Use the tracer directly to record steps, simulating what
    # the patch would capture from real API calls
    client = openai.OpenAI(api_key="sk-mock-key")

    # We'll simulate by calling the internal step recording directly
    # (since we can't make real API calls without a key)
    from agent_trace.models import StepData
    from datetime import datetime, timezone
    import time

    # Step 1: Analyze user question
    print("📝 Step 1: Analyzing user question...")
    step1 = StepData(
        name="ChatCompletion: gpt-4",
        step_type="llm_call",
        input_data={"messages": [
            {"role": "system", "content": "你是一个智能助手，擅长分析问题并调用工具。"},
            {"role": "user", "content": "什么是RAG技术？目前有多少相关论文？"},
        ]},
        metadata={"model": "gpt-4"},
    )
    start = time.monotonic()
    time.sleep(0.3)  # Simulate API latency
    step1.end_time = datetime.now(timezone.utc).isoformat()
    step1.duration_ms = int((time.monotonic() - start) * 1000)
    step1.status = "completed"
    step1.output_data = "用户问了两个问题：1) RAG技术是什么 2) 有多少相关论文。我需要先搜索RAG的定义，然后查找论文数量。"
    step1.metadata["tokens"] = {"input": 85, "output": 42}
    tracer._trace.steps.append(step1)
    print(f"   分析结果: {step1.output_data[:80]}...")

    # Step 2: Search for information
    print("🔍 Step 2: Searching for information...")
    step2 = StepData(
        name="ChatCompletion+Tools: gpt-4",
        step_type="llm_call",
        input_data={"messages": [
            {"role": "system", "content": "你是一个搜索助手。"},
            {"role": "user", "content": "搜索RAG技术的最新研究进展"},
        ]},
        metadata={"model": "gpt-4"},
    )
    start = time.monotonic()
    time.sleep(0.5)  # Simulate API latency
    step2.end_time = datetime.now(timezone.utc).isoformat()
    step2.duration_ms = int((time.monotonic() - start) * 1000)
    step2.status = "completed"
    step2.output_data = {
        "content": "搜索完成",
        "tool_calls": [{
            "id": "call_search_1",
            "type": "function",
            "function": {
                "name": "search",
                "arguments": '{"query": "RAG retrieval augmented generation"}',
            },
        }],
    }
    step2.metadata["tokens"] = {"input": 120, "output": 35}
    tracer._trace.steps.append(step2)
    print(f"   搜索结果: 找到RAG相关论文3000+篇...")

    # Step 3: Generate final answer
    print("✅ Step 3: Generating final answer...")
    step3 = StepData(
        name="ChatCompletion: gpt-4",
        step_type="llm_call",
        input_data={"messages": [
            {"role": "system", "content": "你是一个总结助手。"},
            {"role": "user", "content": "总结RAG技术的核心要点"},
        ]},
        metadata={"model": "gpt-4"},
    )
    start = time.monotonic()
    time.sleep(0.4)
    step3.end_time = datetime.now(timezone.utc).isoformat()
    step3.duration_ms = int((time.monotonic() - start) * 1000)
    step3.status = "completed"
    step3.output_data = (
        "RAG（检索增强生成）是一种将信息检索与大语言模型结合的技术，"
        "由Meta AI于2020年提出。核心思想是在生成回答前，先从外部知识库检索相关文档，"
        "将检索结果作为上下文输入LLM，从而减少幻觉、提升准确性。"
        "目前相关论文超过3000篇，已从Naive RAG演进到Advanced RAG和Modular RAG。"
    )
    step3.metadata["tokens"] = {"input": 256, "output": 128}
    tracer._trace.steps.append(step3)
    print(f"   最终回答: {step3.output_data[:80]}...")

# ── Generate trace HTML ──
output_dir = os.path.join(os.path.dirname(__file__), "..", "output")
output_path = tracer.finish(output_dir=output_dir)
print(f"\n📊 Trace viewer generated: {os.path.abspath(output_path)}")

# ── Clean up: unpatch OpenAI SDK ──
unpatch_openai()
print("🔓 OpenAI SDK unpatched (restored original methods)")
