"""OpenAI SDK auto-patch integration for AgentTrace.

One-line integration:
    from agent_trace.integrations.openai_patch import patch_openai
    tracer = patch_openai()
    # All openai calls are now automatically traced
    tracer.finish()

Works with:
- openai.ChatCompletion.create (legacy)
- openai.chat.completions.create (new SDK)
- Any framework built on top of the openai Python SDK
"""

from __future__ import annotations

import functools
import inspect
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from ..models import StepData, TraceData
from ..tracer import Tracer


# Global state for patch/unpatch
_original_create: Optional[Callable] = None
_original_completions_create: Optional[Callable] = None
_patched_tracer: Optional[Tracer] = None


def _serialize_messages(messages: Any) -> Any:
    """Convert message dicts/objects to serializable format."""
    if isinstance(messages, list):
        result = []
        for msg in messages:
            if isinstance(msg, dict):
                # Keep essential fields only
                simplified = {
                    "role": msg.get("role", "unknown"),
                    "content": msg.get("content", ""),
                }
                if "function_call" in msg:
                    simplified["function_call"] = msg["function_call"]
                if "tool_calls" in msg:
                    simplified["tool_calls"] = msg["tool_calls"]
                result.append(simplified)
            else:
                result.append(str(msg))
        return result
    return str(messages)


def _extract_usage(response: Any) -> Dict[str, int]:
    """Extract token usage from OpenAI response."""
    try:
        usage = getattr(response, "usage", None)
        if usage:
            return {
                "input": getattr(usage, "prompt_tokens", 0) or 0,
                "output": getattr(usage, "completion_tokens", 0) or 0,
            }
    except AttributeError:
        pass
    return {}


def _extract_model(response: Any) -> str:
    """Extract model name from OpenAI response."""
    try:
        model = getattr(response, "model", None)
        if model:
            return model
    except AttributeError:
        pass
    return "unknown"


def _extract_content(response: Any) -> Any:
    """Extract text content from OpenAI response."""
    try:
        choice = response.choices[0]
        message = choice.message
        content = message.content
        # Also check for function_call / tool_calls
        result: Dict[str, Any] = {"content": content}
        if hasattr(message, "function_call") and message.function_call:
            result["function_call"] = {
                "name": message.function_call.name,
                "arguments": message.function_call.arguments,
            }
        if hasattr(message, "tool_calls") and message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ]
        if len(result) == 1 and "content" in result:
            return content
        return result
    except (IndexError, AttributeError):
        return str(response)


def _make_patched_create(original: Callable, tracer: Tracer) -> Callable:
    """Create a patched version of chat.completions.create."""

    @functools.wraps(original)
    def patched_create(self_or_client, *args: Any, **kwargs: Any) -> Any:
        model = kwargs.get("model", "unknown")
        messages = kwargs.get("messages", [])
        stream = kwargs.get("stream", False)

        # Determine a good step name
        # Check if this is a function-calling / tool-use request
        step_name = f"ChatCompletion: {model}"
        if kwargs.get("functions") or kwargs.get("tools"):
            step_name = f"ChatCompletion+Tools: {model}"

        start_mono = time.monotonic()
        step = StepData(
            name=step_name,
            step_type="llm_call",
            input_data={"messages": _serialize_messages(messages)},
            metadata={"model": model, "stream": stream},
        )

        # Register step
        tracer._trace.steps.append(step)

        try:
            # Call the original method
            if stream:
                # For streaming, we wrap the stream iterator
                response = original(self_or_client, *args, **kwargs)
                # Return a wrapped stream that captures the final result
                return _wrap_stream(response, step, start_mono, tracer)
            else:
                response = original(self_or_client, *args, **kwargs)

                # Record output
                step.end_time = datetime.now(timezone.utc).isoformat()
                step.duration_ms = int((time.monotonic() - start_mono) * 1000)
                step.status = "completed"
                step.output_data = _extract_content(response)
                step.metadata["tokens"] = _extract_usage(response)
                step.metadata["model"] = _extract_model(response)

                return response

        except Exception as e:
            step.end_time = datetime.now(timezone.utc).isoformat()
            step.duration_ms = int((time.monotonic() - start_mono) * 1000)
            step.status = "failed"
            step.error = f"{type(e).__name__}: {e}"
            raise

    return patched_create


class _StreamWrapper:
    """Wraps an OpenAI stream to capture the final result for tracing."""

    def __init__(self, stream: Any, step: StepData, start_mono: float, tracer: Tracer):
        self._stream = stream
        self._step = step
        self._start_mono = start_mono
        self._tracer = tracer
        self._chunks: List[Any] = []
        self._content_parts: List[str] = []
        self._model: Optional[str] = None

    def __iter__(self):
        return self

    def __next__(self):
        try:
            chunk = next(self._stream)
            self._chunks.append(chunk)

            # Extract content from chunk
            if hasattr(chunk, "choices") and chunk.choices:
                delta = chunk.choices[0].delta
                if hasattr(delta, "content") and delta.content:
                    self._content_parts.append(delta.content)
            if hasattr(chunk, "model") and chunk.model:
                self._model = chunk.model

            return chunk
        except StopIteration:
            # Stream ended — finalize the step
            self._step.end_time = datetime.now(timezone.utc).isoformat()
            self._step.duration_ms = int(
                (time.monotonic() - self._start_mono) * 1000
            )
            self._step.status = "completed"
            self._step.output_data = "".join(self._content_parts) or "(stream completed)"
            if self._model:
                self._step.metadata["model"] = self._model
            raise

    def __getattr__(self, name: str) -> Any:
        """Delegate attribute access to the underlying stream."""
        return getattr(self._stream, name)


def _wrap_stream(stream: Any, step: StepData, start_mono: float, tracer: Tracer) -> _StreamWrapper:
    """Wrap a streaming response for trace capture."""
    return _StreamWrapper(stream, step, start_mono, tracer)


def patch_openai(
    trace_name: str = "OpenAI Trace",
    output_dir: str = "output",
) -> Tracer:
    """Monkey-patch the OpenAI SDK to auto-trace all chat completion calls.

    Usage::

        from agent_trace.integrations.openai_patch import patch_openai

        tracer = patch_openai()

        # Now all openai calls are traced
        client = openai.OpenAI()
        response = client.chat.completions.create(model="gpt-4", messages=[...])

        # Generate HTML viewer
        tracer.finish()

    Returns:
        The Tracer instance (call tracer.finish() when done).
    """
    global _original_create, _original_completions_create, _patched_tracer

    # Unpatch first if already patched
    if _original_create is not None:
        unpatch_openai()

    tracer = Tracer(name=trace_name)
    tracer._output_dir = output_dir
    _patched_tracer = tracer

    try:
        import openai

        # Patch openai.resources.chat.completions.Completions.create
        completions_cls = openai.resources.chat.completions.Completions
        _original_completions_create = completions_cls.create
        completions_cls.create = _make_patched_create(_original_completions_create, tracer)

        # Also try to patch the top-level openai.chat.completions.create
        # (this is the same method but accessed differently; patching the class is sufficient)
    except (ImportError, AttributeError) as e:
        import warnings
        warnings.warn(
            f"AgentTrace: Could not patch OpenAI SDK: {e}. "
            "Make sure 'openai>=1.0.0' is installed.",
            stacklevel=2,
        )

    return tracer


def unpatch_openai() -> None:
    """Restore the original OpenAI SDK methods (undo patch_openai)."""
    global _original_create, _original_completions_create, _patched_tracer

    try:
        import openai

        if _original_completions_create is not None:
            openai.resources.chat.completions.Completions.create = _original_completions_create
    except (ImportError, AttributeError):
        pass

    _original_create = None
    _original_completions_create = None
    _patched_tracer = None
