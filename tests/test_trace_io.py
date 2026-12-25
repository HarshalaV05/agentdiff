"""Tests for trace models and JSON IO."""

import json
from pathlib import Path

import pytest

from agentdiff.models import Step, Trace, Usage
from agentdiff.trace_io import TraceIOError, load_trace, save_trace


def test_load_valid_trace(tmp_path: Path) -> None:
    """A valid trace loads with tool calls accessible in order."""
    path = tmp_path / "trace.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "trace_id": "run-1",
                "steps": [
                    {"tool": "first", "arguments": {}, "output": None},
                    {"tool": None, "output": "done"},
                    {"tool": "second"},
                ],
            }
        ),
        encoding="utf-8",
    )
    trace = load_trace(path)
    assert trace.trace_id == "run-1"
    assert [step.tool for step in trace.tool_call_steps()] == ["first", "second"]


def test_missing_measurements_remain_none() -> None:
    """Unreported measurements are not converted to zero."""
    step = Step(tool="search")
    assert step.tokens is None
    assert step.latency_ms is None


def test_negative_measurement_rejected() -> None:
    """Negative token and latency values are invalid."""
    with pytest.raises(ValueError):
        Usage(input=-1, output=0)
    with pytest.raises(ValueError):
        Step(latency_ms=-0.1)


def test_malformed_json_has_clear_error(tmp_path: Path) -> None:
    """Malformed JSON reports that the file contains invalid JSON."""
    path = tmp_path / "bad.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(TraceIOError, match="Invalid JSON"):
        load_trace(path)


def test_unknown_schema_version_has_clear_error(tmp_path: Path) -> None:
    """Unknown trace versions are rejected explicitly."""
    path = tmp_path / "future.json"
    path.write_text(
        json.dumps({"schema_version": 2, "trace_id": "x", "steps": []}),
        encoding="utf-8",
    )
    with pytest.raises(TraceIOError, match="Unsupported schema_version 2"):
        load_trace(path)


def test_empty_steps_are_valid() -> None:
    """A trace can represent a run with no recorded steps."""
    trace = Trace(schema_version=1, trace_id="empty", steps=[])
    assert trace.steps == []
    assert trace.tool_call_steps() == []


def test_save_load_round_trip(tmp_path: Path) -> None:
    """Saving and reloading preserves trace data."""
    path = tmp_path / "round-trip.json"
    trace = Trace(
        schema_version=1,
        trace_id="round-trip",
        steps=[Step(tool="lookup", tokens=Usage(input=2, output=3), latency_ms=1.5)],
    )
    save_trace(trace, path)
    assert load_trace(path) == trace


def test_wrong_field_type_has_clear_validation_error(tmp_path: Path) -> None:
    """Wrong JSON field types are identified as invalid traces."""
    path = tmp_path / "wrong-type.json"
    path.write_text(
        json.dumps({"schema_version": 1, "trace_id": 3, "steps": []}),
        encoding="utf-8",
    )
    with pytest.raises(TraceIOError, match="Invalid trace.*trace_id"):
        load_trace(path)


def test_missing_trace_file_has_clear_error(tmp_path: Path) -> None:
    """A missing trace file is reported as an IO error."""
    with pytest.raises(TraceIOError, match="Could not read trace"):
        load_trace(tmp_path / "missing.json")


def test_save_rejects_unsupported_schema_version(tmp_path: Path) -> None:
    """Writing a future trace version is rejected before serialization."""
    trace = Trace(schema_version=2, trace_id="future", steps=[])
    with pytest.raises(TraceIOError, match="Unsupported schema_version 2"):
        save_trace(trace, tmp_path / "future.json")


def test_save_reports_write_error(tmp_path: Path) -> None:
    """A write failure is wrapped with the target path."""
    target = tmp_path / "directory"
    target.mkdir()
    with pytest.raises(TraceIOError, match="Could not write trace"):
        save_trace(Trace(schema_version=1, trace_id="x", steps=[]), target)


def test_save_reports_non_json_argument(tmp_path: Path) -> None:
    """Non-JSON values in arbitrary arguments are reported as write errors."""
    trace = Trace(
        schema_version=1,
        trace_id="not-json",
        steps=[Step(tool="search", arguments=object())],
    )
    with pytest.raises(TraceIOError, match="Could not write trace"):
        save_trace(trace, tmp_path / "not-json.json")


def test_large_trace_and_unicode_arguments_round_trip(tmp_path: Path) -> None:
    """Large traces preserve ordered calls and Unicode JSON arguments."""
    trace = Trace(
        schema_version=1,
        trace_id="large-雪",
        steps=[Step(tool="lookup", arguments={"場所": "東京", "emoji": "🗺️"})] * 1500,
    )
    path = tmp_path / "large.json"
    save_trace(trace, path)
    loaded = load_trace(path)
    assert len(loaded.steps) == 1500
    assert loaded.steps[-1].arguments == {"場所": "東京", "emoji": "🗺️"}
