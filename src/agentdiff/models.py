"""Validated data models for recorded agent traces."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Usage(BaseModel):
    """Token usage recorded for one step."""

    model_config = ConfigDict(strict=True)

    input: int = Field(ge=0)
    output: int = Field(ge=0)


class Step(BaseModel):
    """One agent step, optionally including a tool call and measurements."""

    model_config = ConfigDict(strict=True)

    tool: str | None = None
    arguments: Any | None = None
    output: Any | None = None
    tokens: Usage | None = None
    latency_ms: float | None = Field(default=None, ge=0)


class Trace(BaseModel):
    """Versioned, ordered agent trace."""

    model_config = ConfigDict(strict=True)

    schema_version: int
    trace_id: str
    steps: list[Step]

    def tool_call_steps(self) -> list[Step]:
        """Return steps that contain a tool call, preserving their order."""
        return [step for step in self.steps if step.tool is not None]
