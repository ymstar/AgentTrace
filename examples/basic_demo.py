"""Basic demo: Simulate a 3-step RAG Agent with nested steps and a failure."""

import time
import sys
import os

# Ensure the package is importable from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent_trace import Tracer

tracer = Tracer("RAG问答Agent")

# ── Step 1: Analyze user query ──
with tracer.step("分析用户问题", step_type="llm_call") as s1:
    s1.input_data = {"query": "什么是RAG？请详细解释"}
    time.sleep(0.5)
    s1.output_data = {"intent": "知识查询", "keywords": ["RAG", "检索增强生成"]}
    s1.set_meta("model", "deepseek-v4-pro")
    s1.set_meta("tokens", {"input": 128, "output": 45})

# ── Step 2: Retrieve relevant documents ──
with tracer.step("检索相关文档", step_type="tool_call") as s2:
    s2.input_data = {"keywords": ["RAG", "检索增强生成"], "top_k": 5}
    time.sleep(0.3)

    # Nested: try search engine 1, which fails, then fallback to engine 2
    with s2.child("搜索引擎1", step_type="tool_call") as sub1:
        sub1.input_data = {"engine": "elastic", "query": "RAG"}
        time.sleep(0.1)
        sub1.fail("ConnectionTimeout: elastic搜索超时(5s)")

    with s2.child("搜索引擎2-fallback", step_type="tool_call") as sub2:
        sub2.input_data = {"engine": "vector_db", "query": "RAG"}
        time.sleep(0.2)
        sub2.output_data = {"results": ["RAG综述论文摘要...", "RAG技术演进..."]}
        sub2.set_meta("engine", "milvus")
        sub2.set_meta("latency_ms", 180)

    s2.output_data = {"documents": ["RAG综述论文摘要...", "RAG技术演进..."]}

# ── Step 3: Generate answer ──
with tracer.step("生成回答", step_type="llm_call") as s3:
    s3.input_data = {"query": "什么是RAG？", "context": "RAG综述论文摘要..."}
    time.sleep(0.8)
    s3.output_data = {
        "answer": "RAG（检索增强生成）是一种将信息检索与大语言模型结合的技术，"
        "通过在生成前先检索相关文档来增强模型的知识，减少幻觉问题。"
    }
    s3.set_meta("model", "deepseek-v4-pro")
    s3.set_meta("tokens", {"input": 512, "output": 256})

# ── Finish and generate viewer ──
output_path = tracer.finish(output_dir=os.path.join(os.path.dirname(__file__), "..", "output"))
print(f"✅ Trace viewer generated: {os.path.abspath(output_path)}")
