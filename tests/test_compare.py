"""Tests for deterministic trace comparisons."""

from agentdiff.compare import compare_traces
from agentdiff.models import (
    ChangeType,
    ComparisonOptions,
    Step,
    Tolerance,
    ToleranceMode,
    Trace,
    Usage,
)


def trace(*steps: Step) -> Trace:
    """Build a compact synthetic trace."""
    return Trace(schema_version=1, trace_id="test", steps=list(steps))


def kinds(result: object) -> list[ChangeType]:
    return [finding.change for finding in result.findings]  # type: ignore[attr-defined]


def test_identical_and_empty_traces_pass() -> None:
    result = compare_traces(
        trace(Step(tool="x", arguments={"é": [1]})),
        trace(Step(tool="x", arguments={"é": [1]})),
    )
    assert result.passed
    assert compare_traces(trace(), trace()).passed


def test_structural_change_types_and_replace_lengths() -> None:
    inserted = compare_traces(
        trace(Step(tool="a")), trace(Step(tool="a"), Step(tool="b"))
    )
    deleted = compare_traces(
        trace(Step(tool="a"), Step(tool="b")), trace(Step(tool="a"))
    )
    replaced = compare_traces(trace(Step(tool="a")), trace(Step(tool="b")))
    two_for_three = compare_traces(
        trace(Step(tool="a"), Step(tool="b")),
        trace(Step(tool="x"), Step(tool="y"), Step(tool="z")),
    )
    assert ChangeType.INSERTION in kinds(inserted)
    assert ChangeType.DELETION in kinds(deleted)
    assert ChangeType.REPLACEMENT in kinds(replaced)
    assert kinds(two_for_three).count(ChangeType.REPLACEMENT) == 2
    assert kinds(two_for_three).count(ChangeType.INSERTION) == 1


def test_move_is_collapsed_when_tool_and_arguments_match() -> None:
    result = compare_traces(
        trace(Step(tool="a", arguments=1), Step(tool="b")),
        trace(Step(tool="b"), Step(tool="a", arguments=1)),
    )
    assert kinds(result).count(ChangeType.MOVE) == 1
    assert ChangeType.INSERTION not in kinds(result)
    assert ChangeType.DELETION not in kinds(result)


def test_autojunk_disabled_for_long_repeated_sequence() -> None:
    baseline = trace(*(Step(tool="repeat", arguments=i) for i in range(300)))
    candidate = trace(*(Step(tool="repeat", arguments=i) for i in range(300)))
    assert compare_traces(baseline, candidate).passed


def test_structural_arguments_nested_arrays_key_order_and_unicode() -> None:
    baseline = trace(Step(tool="x", arguments={"é": {"a": [1, 2]}, "z": 1}))
    same = trace(Step(tool="x", arguments={"z": 1, "é": {"a": [1, 2]}}))
    changed = trace(Step(tool="x", arguments={"é": {"a": [1, 3]}, "z": 1}))
    assert compare_traces(baseline, same).passed
    result = compare_traces(baseline, changed)
    assert result.findings[0].path == "$.é.a[1]"
    assert (result.findings[0].old_value, result.findings[0].new_value) == (2, 3)


def test_strict_json_types_and_missing_key() -> None:
    for left, right in ((1, 1.0), (True, 1), (None, {})):
        result = compare_traces(
            trace(Step(tool="x", arguments={"v": left})),
            trace(Step(tool="x", arguments={"v": right})),
        )
        assert ChangeType.ARGUMENT in kinds(result)
    missing = compare_traces(
        trace(Step(tool="x", arguments={"v": None})),
        trace(Step(tool="x", arguments={})),
    )
    assert missing.findings[0].path == "$.v"


def test_argument_ignore_paths_support_array_wildcard() -> None:
    old = trace(Step(tool="x", arguments={"items": [{"v": 1}, {"v": 2}]}))
    new = trace(Step(tool="x", arguments={"items": [{"v": 9}, {"v": 8}]}))
    result = compare_traces(
        old, new, ComparisonOptions(ignore_argument_paths=["$.items[*].v"])
    )
    assert ChangeType.ARGUMENT not in kinds(result)
    assert result.passed


def test_outputs_ignored_by_default_and_compared_when_enabled() -> None:
    old, new = (
        trace(Step(tool="x", output={"v": 1})),
        trace(Step(tool="x", output={"v": 2})),
    )
    assert compare_traces(old, new).passed
    assert ChangeType.OUTPUT in kinds(
        compare_traces(old, new, ComparisonOptions(compare_outputs=True))
    )


def test_non_tool_step_outputs_are_compared_at_matching_positions() -> None:
    old = trace(Step(tool="x"), Step(tool=None, output="old response"))
    new = trace(Step(tool="x"), Step(tool=None, output="new response"))
    assert compare_traces(old, new).passed
    result = compare_traces(old, new, ComparisonOptions(compare_outputs=True))
    assert not result.passed
    output_findings = [
        finding
        for finding in result.findings
        if finding.rule == "output" and finding.change == ChangeType.OUTPUT
    ]
    assert len(output_findings) == 1
    assert output_findings[0].baseline_step_index == 1
    assert output_findings[0].candidate_step_index == 1


def test_metric_tolerance_boundaries_are_symmetric() -> None:
    old = trace(Step(tokens=Usage(input=100, output=0), latency_ms=100.0))
    high = trace(Step(tokens=Usage(input=110, output=0), latency_ms=110.0))
    low = trace(Step(tokens=Usage(input=90, output=0), latency_ms=90.0))
    options = ComparisonOptions(
        tolerances={
            "input": Tolerance(mode=ToleranceMode.PERCENT, allowed=10),
            "total": Tolerance(mode=ToleranceMode.PERCENT, allowed=10),
            "latency": Tolerance(mode=ToleranceMode.ABSOLUTE, allowed=10),
        }
    )
    assert compare_traces(old, high, options).passed
    assert compare_traces(old, low, options).passed
    fail = compare_traces(
        old, trace(Step(tokens=Usage(input=111, output=0), latency_ms=111.0)), options
    )
    assert not fail.passed


def test_metrics_sum_all_steps_and_missing_is_not_zero() -> None:
    old = trace(
        Step(tokens=Usage(input=2, output=3), latency_ms=4.0),
        Step(tool="x", tokens=Usage(input=5, output=6), latency_ms=7.0),
    )
    new = trace(
        Step(tokens=Usage(input=2, output=3), latency_ms=4.0),
        Step(tool="x", tokens=Usage(input=5, output=6), latency_ms=7.0),
    )
    assert compare_traces(old, new).passed
    unavailable = compare_traces(
        trace(Step(tokens=None, latency_ms=None)),
        trace(Step(tokens=Usage(input=0, output=0), latency_ms=0.0)),
    )
    assert [
        f.passed for f in unavailable.findings if f.change == ChangeType.UNAVAILABLE
    ] == [False] * 4
    both = compare_traces(trace(Step()), trace(Step()))
    assert [f.passed for f in both.findings if f.change == ChangeType.UNAVAILABLE] == [
        True
    ] * 4
