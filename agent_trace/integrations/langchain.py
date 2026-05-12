"""LangChain CallbackHandler integration for AgentTrace.

One-line integration:
    from agent_trace.integrations.langchain import AgentTraceCallbackHandler
    handler = AgentTraceCallbackHandler()
    # Pass to any LangChain agent/chain/LLM via callbacks=[handler]
    handler.save()
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Union

from ..models import StepData, TraceData
from ..viewer import generate_html


class _RunTracker:
    """Track a single LangChain run (identified by run_id)."""

    __slots__ = ("run_id", "step", "start_mono", "parent_run_id")

    def __init__(
        self,
        run_id: str,
        step: StepData,
        parent_run_id: Optional[str] = None,
    ):
        self.run_id = run_id
        self.step = step
        self.start_mono = time.monotonic()
        self.parent_run_id = parent_run_id


def _serialize_messages(messages: Any) -> Any:
    """Convert LangChain message objects to serializable dicts."""
    if isinstance(messages, list):
        result = []
        for msg in messages:
            if isinstance(msg, list):
                result.append(_serialize_messages(msg))
            elif hasattr(msg, "content") and hasattr(msg, "type"):
                # BaseMessage subclass
                result.append({"type": msg.type, "content": msg.content})
            elif hasattr(msg, "content"):
                result.append({"type": "message", "content": msg.content})
            else:
                result.append(str(msg))
        return result
    return str(messages)


def _extract_token_usage(response: Any) -> Dict[str, Any]:
    """Extract token usage from LLMResult."""
    tokens = {}
    try:
        # Try llm_output first
        if hasattr(response, "llm_output") and response.llm_output:
            token_usage = response.llm_output.get("token_usage", {})
            if token_usage:
                tokens = {
                    "input": token_usage.get("prompt_tokens", 0),
                    "output": token_usage.get("completion_tokens", 0),
                }
                return tokens

        # Try generation_info
        if hasattr(response, "generations") and response.generations:
            gen = response.generations[0][0]
            if hasattr(gen, "generation_info") and gen.generation_info:
                usage = gen.generation_info.get("usage", {})
                if usage:
                    tokens = {
                        "input": usage.get("prompt_tokens", 0),
                        "output": usage.get("completion_tokens", 0),
                    }

        # Try response_metadata (newer LangChain)
        if hasattr(response, "generations") and response.generations:
            gen = response.generations[0][0]
            if hasattr(gen, "message") and hasattr(gen.message, "response_metadata"):
                meta = gen.message.response_metadata
                token_usage = meta.get("token_usage", {})
                if token_usage:
                    tokens = {
                        "input": token_usage.get("prompt_tokens", 0),
                        "output": token_usage.get("completion_tokens", 0),
                    }
    except (IndexError, KeyError, AttributeError):
        pass
    return tokens


def _extract_model_name(serialized: Any, kwargs: Dict[str, Any]) -> str:
    """Extract model name from serialized or kwargs."""
    # Try kwargs first (metadata often has model name)
    if "metadata" in kwargs and kwargs["metadata"]:
        model = kwargs["metadata"].get("ls_model_name", "")
        if model:
            return model

    # Try serialized (may be None)
    if serialized and isinstance(serialized, dict):
        name = serialized.get("name", "") or serialized.get("id", [""])[-1]
        if name:
            return name

    # Try invocation_params
    inv_params = kwargs.get("invocation_params", {})
    if inv_params and "model_name" in inv_params:
        return inv_params["model_name"]

    return "unknown"


def _extract_output_text(response: Any) -> Any:
    """Extract text output from LLMResult."""
    try:
        if hasattr(response, "generations") and response.generations:
            gen = response.generations[0][0]
            if hasattr(gen, "text") and gen.text:
                return gen.text
            if hasattr(gen, "message"):
                msg = gen.message
                if hasattr(msg, "content"):
                    return msg.content
    except (IndexError, AttributeError):
        pass
    return str(response)


class AgentTraceCallbackHandler:
    """LangChain BaseCallbackHandler that auto-traces all Agent execution.

    Usage::

        from agent_trace.integrations.langchain import AgentTraceCallbackHandler

        handler = AgentTraceCallbackHandler()
        agent = initialize_agent(tools, llm, callbacks=[handler])
        agent.run("your question")
        handler.save()  # generates HTML trace viewer

    One-line integration — just add ``callbacks=[handler]`` to any LangChain
    agent, chain, or LLM call.
    """

    # LangChain uses these flags to decide which callbacks to invoke
    ignore_llm: bool = False
    ignore_chat_model: bool = False
    ignore_chain: bool = False
    ignore_agent: bool = False
    ignore_retriever: bool = True  # skip retriever for cleaner traces
    ignore_retry: bool = True
    raise_error: bool = False  # don't raise on callback errors

    def __init__(
        self,
        trace_name: str = "LangChain Agent Trace",
        output_dir: str = "output",
    ):
        self._trace = TraceData(name=trace_name)
        self._output_dir = output_dir
        self._runs: Dict[str, _RunTracker] = {}
        self._root_steps: List[StepData] = []
        # Map run_id -> parent StepData for nesting
        self._parent_map: Dict[str, StepData] = {}

    # ── LLM callbacks ──

    def on_llm_start(
        self,
        serialized: Any,
        prompts: List[str],
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        model_name = _extract_model_name(serialized, kwargs)
        step = StepData(
            name=f"LLM: {model_name}",
            step_type="llm_call",
            input_data={"prompts": prompts},
            metadata={"model": model_name},
        )
        run_key = str(run_id)
        parent_key = str(parent_run_id) if parent_run_id else None
        self._register_step(step, run_key, parent_key)

    def on_chat_model_start(
        self,
        serialized: Any,
        messages: List[List[Any]],
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        model_name = _extract_model_name(serialized, kwargs)

        step = StepData(
            name=f"Chat: {model_name}",
            step_type="llm_call",
            input_data={"messages": _serialize_messages(messages)},
            metadata={"model": model_name},
        )
        run_key = str(run_id)
        parent_key = str(parent_run_id) if parent_run_id else None
        self._register_step(step, run_key, parent_key)

    def on_llm_end(
        self,
        response: Any,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        self._end_run(
            str(run_id),
            output_data=_extract_output_text(response),
            metadata={"tokens": _extract_token_usage(response)},
        )

    def on_llm_error(
        self,
        error: BaseException,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        self._fail_run(str(run_id), error)

    # ── Tool callbacks ──

    def on_tool_start(
        self,
        serialized: Any,
        input_str: str,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        inputs: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        tool_name = "unknown_tool"
        if serialized and isinstance(serialized, dict):
            tool_name = serialized.get("name", "unknown_tool")
        step = StepData(
            name=f"Tool: {tool_name}",
            step_type="tool_call",
            input_data={"input": input_str, "kwargs": inputs},
            metadata={"tool": tool_name},
        )
        run_key = str(run_id)
        parent_key = str(parent_run_id) if parent_run_id else None
        self._register_step(step, run_key, parent_key)

    def on_tool_end(
        self,
        output: Any,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        self._end_run(str(run_id), output_data=output)

    def on_tool_error(
        self,
        error: BaseException,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        self._fail_run(str(run_id), error)

    # ── Chain callbacks ──

    def on_chain_start(
        self,
        serialized: Any,
        inputs: Dict[str, Any],
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        chain_name = "Chain"
        if serialized and isinstance(serialized, dict):
            chain_name = serialized.get("name", "Chain")

        # Avoid creating duplicate steps for AgentExecutor (covered by agent callbacks)
        if chain_name == "AgentExecutor":
            step_type = "decision"
        else:
            step_type = "custom"
        step = StepData(
            name=f"Chain: {chain_name}",
            step_type=step_type,
            input_data=inputs,
            metadata={"chain": chain_name},
        )
        run_key = str(run_id)
        parent_key = str(parent_run_id) if parent_run_id else None
        self._register_step(step, run_key, parent_key)

    def on_chain_end(
        self,
        outputs: Dict[str, Any],
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        self._end_run(str(run_id), output_data=outputs)

    def on_chain_error(
        self,
        error: BaseException,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        self._fail_run(str(run_id), error)

    # ── Agent callbacks ──

    def on_agent_action(
        self,
        action: Any,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        """Track agent decision — which tool to use next."""
        action_name = getattr(action, "tool", "unknown")
        action_input = getattr(action, "tool_input", "")
        action_log = getattr(action, "log", "")

        step = StepData(
            name=f"Agent Action → {action_name}",
            step_type="decision",
            input_data={"tool": action_name, "input": action_input, "log": action_log},
            metadata={"action_type": "agent_action"},
        )
        run_key = str(run_id)
        parent_key = str(parent_run_id) if parent_run_id else None
        self._register_step(step, run_key, parent_key)

    def on_agent_finish(
        self,
        finish: Any,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        """Track agent final answer."""
        output = getattr(finish, "return_values", {})
        log = getattr(finish, "log", "")

        step = StepData(
            name="Agent Finish",
            step_type="decision",
            input_data={"log": log},
            output_data=output,
            metadata={"action_type": "agent_finish"},
            status="completed",
        )
        step.end_time = datetime.now(timezone.utc).isoformat()
        step.duration_ms = 0

        run_key = str(run_id)
        parent_key = str(parent_run_id) if parent_run_id else None

        # Add as child of parent or as root step
        if parent_key and parent_key in self._parent_map:
            self._parent_map[parent_key].children.append(step)
        else:
            self._root_steps.append(step)

    # ── Internal helpers ──

    def _register_step(
        self, step: StepData, run_key: str, parent_key: Optional[str]
    ) -> None:
        """Register a new step and link to parent if applicable."""
        tracker = _RunTracker(run_key, step, parent_key)
        self._runs[run_key] = tracker

        if parent_key and parent_key in self._parent_map:
            self._parent_map[parent_key].children.append(step)
            step.parent_id = self._parent_map[parent_key].id
        else:
            self._root_steps.append(step)

        # Register this step as a potential parent for future children
        self._parent_map[run_key] = step

    def _end_run(self, run_key: str, output_data: Any = None, metadata: Optional[Dict] = None) -> None:
        """Mark a run as completed."""
        tracker = self._runs.get(run_key)
        if tracker is None:
            return

        step = tracker.step
        step.end_time = datetime.now(timezone.utc).isoformat()
        step.duration_ms = int((time.monotonic() - tracker.start_mono) * 1000)
        step.status = "completed"

        if output_data is not None:
            step.output_data = output_data
        if metadata:
            step.metadata.update(metadata)

    def _fail_run(self, run_key: str, error: BaseException) -> None:
        """Mark a run as failed."""
        tracker = self._runs.get(run_key)
        if tracker is None:
            return

        step = tracker.step
        step.end_time = datetime.now(timezone.utc).isoformat()
        step.duration_ms = int((time.monotonic() - tracker.start_mono) * 1000)
        step.status = "failed"
        step.error = f"{type(error).__name__}: {error}"

    # ── Public API ──

    @property
    def output_path(self) -> Optional[str]:
        """Path to the generated HTML file (after save())."""
        return getattr(self, "_saved_path", None)

    def save(self, output_dir: Optional[str] = None) -> str:
        """Save the trace and generate HTML viewer.

        Returns the path to the generated HTML file.
        """
        self._trace.steps = self._root_steps
        self._trace.end_time = datetime.now(timezone.utc).isoformat()
        if self._trace.start_time:
            start = datetime.fromisoformat(self._trace.start_time)
            end = datetime.fromisoformat(self._trace.end_time)
            self._trace.duration_ms = int((end - start).total_seconds() * 1000)
        self._trace.status = "completed"

        # Check for failures
        def _has_failed(steps: List[StepData]) -> bool:
            for s in steps:
                if s.status == "failed":
                    return True
                if _has_failed(s.children):
                    return True
            return False

        if _has_failed(self._trace.steps):
            self._trace.status = "completed_with_errors"

        # Compute summary
        self._trace.metadata["_summary"] = self._compute_summary()

        out_dir = output_dir or self._output_dir
        path = generate_html(self._trace, output_dir=out_dir)
        self._saved_path = path
        return path

    def _compute_summary(self) -> Dict[str, Any]:
        total_tokens_input = 0
        total_tokens_output = 0
        step_counts: Dict[str, int] = {"completed": 0, "failed": 0, "running": 0, "skipped": 0}

        def _walk(steps: List[StepData]) -> None:
            nonlocal total_tokens_input, total_tokens_output
            for s in steps:
                step_counts[s.status] = step_counts.get(s.status, 0) + 1
                tokens = s.metadata.get("tokens", {})
                if isinstance(tokens, dict):
                    total_tokens_input += tokens.get("input", 0)
                    total_tokens_output += tokens.get("output", 0)
                _walk(s.children)

        _walk(self._trace.steps)

        return {
            "total_steps": sum(step_counts.values()),
            "completed": step_counts.get("completed", 0),
            "failed": step_counts.get("failed", 0),
            "running": step_counts.get("running", 0),
            "skipped": step_counts.get("skipped", 0),
            "total_tokens_input": total_tokens_input,
            "total_tokens_output": total_tokens_output,
            "total_tokens": total_tokens_input + total_tokens_output,
        }
