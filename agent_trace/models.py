"""Data models for AgentTrace."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class StepData:
    """Single step in an agent trace."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = ""
    step_type: str = "custom"  # "llm_call" | "tool_call" | "decision" | "custom"
    status: str = "running"  # "running" | "completed" | "failed" | "skipped"
    start_time: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    end_time: Optional[str] = None
    duration_ms: Optional[int] = None
    input_data: Any = None
    output_data: Any = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    children: List[StepData] = field(default_factory=list)
    error: Optional[str] = None
    parent_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "step_type": self.step_type,
            "status": self.status,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "metadata": self.metadata,
            "children": [c.to_dict() for c in self.children],
            "error": self.error,
            "parent_id": self.parent_id,
        }


@dataclass
class TraceData:
    """Top-level trace for an agent execution."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = ""
    start_time: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    end_time: Optional[str] = None
    duration_ms: Optional[int] = None
    status: str = "running"
    steps: List[StepData] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "steps": [s.to_dict() for s in self.steps],
            "metadata": self.metadata,
        }
