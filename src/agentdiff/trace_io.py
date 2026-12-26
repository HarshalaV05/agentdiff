"""JSON loading and saving for AgentDiff traces."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from agentdiff.models import Trace


class TraceIOError(ValueError):
    """Raised when a trace cannot be read, validated, or written."""


def load_trace(path: str | Path) -> Trace:
    """Load and validate a version 1 JSON trace from a file."""
    trace_path = Path(path)
    try:
        raw: Any = json.loads(trace_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TraceIOError(f"Invalid JSON in trace {trace_path}: {exc.msg}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise TraceIOError(f"Could not read trace {trace_path}: {exc}") from exc

    try:
        trace = Trace.model_validate(raw)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise TraceIOError(f"Invalid trace {trace_path}: {details}") from exc

    if trace.schema_version != 1:
        raise TraceIOError(
            f"Unsupported schema_version {trace.schema_version} in {trace_path}; "
            "supported version is 1"
        )
    return trace


def save_trace(trace: Trace, path: str | Path) -> None:
    """Write a trace as indented JSON to a file."""
    if trace.schema_version != 1:
        raise TraceIOError(
            f"Unsupported schema_version {trace.schema_version}; supported version is 1"
        )
    trace_path = Path(path)
    try:
        trace_path.write_text(
            json.dumps(trace.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, TypeError, ValueError) as exc:
        raise TraceIOError(f"Could not write trace {trace_path}: {exc}") from exc
