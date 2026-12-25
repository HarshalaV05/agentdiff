"""Validated data models for recorded agent traces."""

from enum import StrEnum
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


class ChangeType(StrEnum):
    """Kinds of changes found while comparing traces."""

    INSERTION = "insertion"
    DELETION = "deletion"
    REPLACEMENT = "replacement"
    MOVE = "move"
    ARGUMENT = "argument"
    OUTPUT = "output"
    METRIC = "metric"
    UNAVAILABLE = "unavailable"


class ToleranceMode(StrEnum):
    """Supported numeric tolerance modes."""

    EXACT = "exact"
    ABSOLUTE = "absolute"
    PERCENT = "percent"


class Tolerance(BaseModel):
    """Allowed metric delta under a comparison mode."""

    model_config = ConfigDict(strict=True)

    mode: ToleranceMode = ToleranceMode.EXACT
    allowed: float = Field(default=0, ge=0)


class ComparisonOptions(BaseModel):
    """Options for a deterministic trace comparison."""

    model_config = ConfigDict(strict=True)

    compare_outputs: bool = False
    ignore_argument_paths: list[str] = Field(default_factory=list)
    tolerances: dict[str, Tolerance] = Field(default_factory=dict)


class Finding(BaseModel):
    """One structural or metric comparison outcome."""

    model_config = ConfigDict(strict=True)

    change: ChangeType
    rule: str
    baseline_step_index: int | None = None
    candidate_step_index: int | None = None
    path: str | None = None
    old_value: Any = None
    new_value: Any = None
    observed_delta: float | str | None = None
    allowed_delta: float | str | None = None
    metric_name: str | None = None
    tolerance_mode: ToleranceMode | None = None
    passed: bool


class ComparisonResult(BaseModel):
    """Findings and aggregate outcome for one trace comparison."""

    model_config = ConfigDict(strict=True)

    findings: list[Finding]
    passed: bool
