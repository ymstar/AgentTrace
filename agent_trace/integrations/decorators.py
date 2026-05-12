"""Enhanced decorator integration for AgentTrace.

Provides @trace and @trace_async decorators for non-framework users
who want one-line tracing on their functions.

Usage::

    from agent_trace.integrations.decorators import trace, trace_async

    @trace(step_type="tool_call")
    def search(query: str) -> str:
        return f"Results for {query}"

    @trace_async(step_type="llm_call")
    async def call_llm(prompt: str) -> str:
        ...
"""

from __future__ import annotations

import asyncio
import functools
import inspect
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from ..models import StepData, TraceData
from ..tracer import Tracer

# Module-level default tracer (created on first use)
_default_tracer: Optional[Tracer] = None


def _get_default_tracer() -> Tracer:
    """Get or create the module-level default tracer."""
    global _default_tracer
    if _default_tracer is None:
        _default_tracer = Tracer("Decorated Trace")
    return _default_tracer


def _extract_signature_metadata(func: Callable) -> dict:
    """Extract function signature information as metadata."""
    try:
        sig = inspect.signature(func)
        params = {}
        for name, param in sig.parameters.items():
            params[name] = {
                "kind": str(param.kind),
            }
            if param.annotation is not inspect.Parameter.empty:
                params[name]["annotation"] = str(param.annotation)
            if param.default is not inspect.Parameter.empty:
                params[name]["default"] = str(param.default)
        return {
            "function": func.__name__,
            "module": getattr(func, "__module__", ""),
            "signature": params,
        }
    except (ValueError, TypeError):
        return {"function": getattr(func, "__name__", "unknown")}


def trace(
    step_type: str = "tool_call",
    tracer: Optional[Tracer] = None,
    name: Optional[str] = None,
) -> Callable:
    """Decorator to trace a synchronous function as an AgentTrace step.

    Args:
        step_type: Type of step ("llm_call", "tool_call", "decision", "custom").
        tracer: Optional Tracer instance. If None, uses module-level default.
        name: Optional step name. Defaults to function name.

    Usage::

        @trace(step_type="tool_call")
        def search(query: str) -> str:
            return f"Results for {query}"

        @trace(step_type="llm_call", name="GPT-4 Call")
        def call_gpt(prompt: str) -> str:
            ...
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            t = tracer or _get_default_tracer()
            step_name = name or func.__name__
            sig_meta = _extract_signature_metadata(func)

            with t.step(step_name, step_type=step_type, metadata=sig_meta) as s:
                s.input_data = {"args": list(args), "kwargs": kwargs}
                result = func(*args, **kwargs)
                s.output_data = result
                return result

        return wrapper

    return decorator


def trace_async(
    step_type: str = "tool_call",
    tracer: Optional[Tracer] = None,
    name: Optional[str] = None,
) -> Callable:
    """Decorator to trace an async function as an AgentTrace step.

    Args:
        step_type: Type of step ("llm_call", "tool_call", "decision", "custom").
        tracer: Optional Tracer instance. If None, uses module-level default.
        name: Optional step name. Defaults to function name.

    Usage::

        @trace_async(step_type="llm_call")
        async def call_gpt(prompt: str) -> str:
            async with aiohttp.ClientSession() as session:
                ...
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            t = tracer or _get_default_tracer()
            step_name = name or func.__name__
            sig_meta = _extract_signature_metadata(func)

            with t.step(step_name, step_type=step_type, metadata=sig_meta) as s:
                s.input_data = {"args": list(args), "kwargs": kwargs}
                result = await func(*args, **kwargs)
                s.output_data = result
                return result

        return wrapper

    return decorator
