"""AgentTrace — Chrome DevTools for AI Agents.

A zero-dependency Python SDK for tracing AI Agent execution.
Generate self-contained HTML viewers with full execution replay.
"""

from .tracer import Tracer

# Convenience aliases
step = Tracer.step
trace_tool = Tracer.trace

__all__ = ["Tracer", "step", "trace_tool"]
__version__ = "0.2.0"


def __getattr__(name: str):
    """Lazy-load integrations to avoid hard dependencies."""
    if name == "AgentTraceCallbackHandler":
        from .integrations.langchain import AgentTraceCallbackHandler
        return AgentTraceCallbackHandler
    if name == "patch_openai":
        from .integrations.openai_patch import patch_openai
        return patch_openai
    if name == "unpatch_openai":
        from .integrations.openai_patch import unpatch_openai
        return unpatch_openai
    if name in ("trace", "trace_async"):
        from .integrations import decorators
        return getattr(decorators, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
