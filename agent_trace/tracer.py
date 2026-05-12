"""Core Tracer class for AgentTrace."""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

from .models import StepData, TraceData
from .viewer import generate_html


class StepContext:
    """Context manager for a single trace step."""

    def __init__(
        self,
        tracer: Tracer,
        name: str,
        step_type: str = "custom",
        metadata: Optional[dict] = None,
        parent: Optional[StepContext] = None,
    ):
        self._tracer = tracer
        self._step = StepData(
            name=name,
            step_type=step_type,
            metadata=metadata or {},
        )
        self._parent = parent
        self._start_mono: Optional[float] = None

    # --- public properties / methods ---

    @property
    def id(self) -> str:
        return self._step.id

    @property
    def name(self) -> str:
        return self._step.name

    @property
    def status(self) -> str:
        return self._step.status

    @property
    def input_data(self) -> Any:
        return self._step.input_data

    @input_data.setter
    def input_data(self, value: Any) -> None:
        self._step.input_data = value

    @property
    def output_data(self) -> Any:
        return self._step.output_data

    @output_data.setter
    def output_data(self, value: Any) -> None:
        self._step.output_data = value

    def output(self, value: Any) -> None:
        """Set output data (convenience method)."""
        self._step.output_data = value

    def set_meta(self, key: str, value: Any) -> None:
        """Set a metadata key-value pair."""
        self._step.metadata[key] = value

    def fail(self, error: str) -> None:
        """Mark this step as failed with an error message."""
        self._step.status = "failed"
        self._step.error = error

    def child(
        self, name: str, step_type: str = "custom", metadata: Optional[dict] = None
    ) -> StepContext:
        """Create a child step context."""
        child_ctx = StepContext(
            tracer=self._tracer,
            name=name,
            step_type=step_type,
            metadata=metadata,
            parent=self,
        )
        child_ctx._step.parent_id = self._step.id
        return child_ctx

    # --- context manager protocol ---

    def __enter__(self) -> StepContext:
        self._start_mono = time.monotonic()
        # Register this step
        if self._parent is not None:
            self._parent._step.children.append(self._step)
        else:
            self._tracer._trace.steps.append(self._step)
        self._tracer._step_stack.append(self)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        from datetime import datetime, timezone

        self._step.end_time = datetime.now(timezone.utc).isoformat()
        if self._start_mono is not None:
            self._step.duration_ms = int(
                (time.monotonic() - self._start_mono) * 1000
            )

        # Auto-fail on exception
        if exc_type is not None:
            self._step.status = "failed"
            self._step.error = f"{exc_type.__name__}: {exc_val}"
        elif self._step.status == "running":
            self._step.status = "completed"

        self._tracer._step_stack.pop()


class Tracer:
    """Main tracer for recording agent execution traces."""

    def __init__(self, name: str = "Agent Trace", metadata: Optional[dict] = None):
        self._trace = TraceData(name=name, metadata=metadata or {})
        self._step_stack: list[StepContext] = []

    def step(
        self,
        name: str,
        step_type: str = "custom",
        metadata: Optional[dict] = None,
    ) -> StepContext:
        """Create a new step context manager."""
        return StepContext(
            tracer=self,
            name=name,
            step_type=step_type,
            metadata=metadata,
        )

    def trace(self, func: Callable) -> Callable:
        """Decorator to trace a function as a step."""

        def wrapper(*args, **kwargs):
            step_type = "tool_call"
            step_name = func.__name__
            with self.step(step_name, step_type=step_type) as s:
                s.input_data = {"args": list(args), "kwargs": kwargs}
                result = func(*args, **kwargs)
                s.output_data = result
                return result

        return wrapper

    def finish(self, output_dir: str = "output") -> str:
        """Finish tracing and generate the HTML viewer.

        Returns the path to the generated HTML file.
        """
        from datetime import datetime, timezone

        self._trace.end_time = datetime.now(timezone.utc).isoformat()
        if self._trace.start_time:
            start = datetime.fromisoformat(self._trace.start_time)
            end = datetime.fromisoformat(self._trace.end_time)
            self._trace.duration_ms = int((end - start).total_seconds() * 1000)
        self._trace.status = "completed"

        # Check if any step failed
        def _has_failed(steps):
            for s in steps:
                if s.status == "failed":
                    return True
                if _has_failed(s.children):
                    return True
            return False

        if _has_failed(self._trace.steps):
            self._trace.status = "completed_with_errors"

        # Compute summary metadata
        self._trace.metadata["_summary"] = self._compute_summary()

        return generate_html(self._trace, output_dir=output_dir)

    def _compute_summary(self) -> dict:
        """Compute summary statistics from all steps."""

        total_tokens_input = 0
        total_tokens_output = 0
        step_counts = {"completed": 0, "failed": 0, "running": 0, "skipped": 0}

        def _walk(steps):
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
