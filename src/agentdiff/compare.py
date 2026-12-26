"""Pure deterministic comparison of recorded agent traces."""

from difflib import SequenceMatcher
from typing import Any

from agentdiff.models import (
    ChangeType,
    ComparisonOptions,
    ComparisonResult,
    Finding,
    Step,
    Tolerance,
    ToleranceMode,
    Trace,
)

_MISSING = object()


def _paths_match(path: str, patterns: list[str]) -> bool:
    """Return whether a path matches an exact path pattern with array wildcards."""
    parts = path.split(".")
    for pattern in patterns:
        pparts = pattern.split(".")
        if len(pparts) != len(parts):
            continue
        if all(
            expected == actual
            or (
                expected.endswith("[*]")
                and actual.startswith(expected[:-3] + "[")
                and actual.endswith("]")
            )
            for expected, actual in zip(pparts, parts, strict=True)
        ):
            return True
    return False


def _json_differences(old: Any, new: Any, path: str) -> list[tuple[str, Any, Any]]:
    """Return leaf differences using strict JSON type and structural equality."""
    if old is _MISSING or new is _MISSING:
        return [(path, old, new)]
    if type(old) is not type(new):
        return [(path, old, new)]
    if isinstance(old, dict):
        result: list[tuple[str, Any, Any]] = []
        for key in sorted(old.keys() | new.keys()):
            child = f"{path}.{key}"
            result.extend(
                _json_differences(old.get(key, _MISSING), new.get(key, _MISSING), child)
            )
        return result
    if isinstance(old, list):
        result = []
        for index in range(max(len(old), len(new))):
            before = old[index] if index < len(old) else _MISSING
            after = new[index] if index < len(new) else _MISSING
            result.extend(_json_differences(before, after, f"{path}[{index}]"))
        return result
    return [] if old == new else [(path, old, new)]


def _argument_equal(old: Any, new: Any) -> bool:
    """Compare arguments with strict JSON types and object key order ignored."""
    return not _json_differences(old, new, "$")


def _structure_findings(
    old: Any,
    new: Any,
    rule: str,
    change: ChangeType,
    baseline_index: int,
    candidate_index: int,
    ignored: list[str] | None = None,
) -> list[Finding]:
    findings = []
    for path, before, after in _json_differences(old, new, "$"):
        if ignored is not None and _paths_match(path, ignored):
            continue
        findings.append(
            Finding(
                change=change,
                rule=rule,
                baseline_step_index=baseline_index,
                candidate_step_index=candidate_index,
                path=path,
                old_value=None if before is _MISSING else before,
                new_value=None if after is _MISSING else after,
                passed=False,
            )
        )
    return findings


def _metric_total(trace: Trace, metric: str) -> int | float | None:
    """Sum a metric across every step, preserving unavailable measurements."""
    values: list[int | float] = []
    for step in trace.steps:
        value = (
            step.latency_ms
            if metric == "latency"
            else (None if step.tokens is None else getattr(step.tokens, metric))
        )
        if value is None:
            return None
        values.append(value)
    return sum(values)


def _metric_finding(
    metric: str, old: int | float | None, new: int | float | None, tolerance: Tolerance
) -> Finding:
    metric_name = {
        "input": "input tokens",
        "output": "output tokens",
        "total": "total tokens",
        "latency": "latency",
    }[metric]
    if old is None and new is None:
        return Finding(
            change=ChangeType.UNAVAILABLE,
            rule=metric,
            old_value=old,
            new_value=new,
            observed_delta="unavailable",
            allowed_delta="unavailable",
            metric_name=metric_name,
            tolerance_mode=tolerance.mode,
            passed=True,
        )
    if old is None or new is None:
        return Finding(
            change=ChangeType.UNAVAILABLE,
            rule=metric,
            old_value=old,
            new_value=new,
            observed_delta="unavailable",
            allowed_delta="unavailable",
            metric_name=metric_name,
            tolerance_mode=tolerance.mode,
            passed=False,
        )
    delta = new - old
    magnitude = abs(delta)
    if tolerance.mode == ToleranceMode.EXACT:
        allowed = 0.0
    elif tolerance.mode == ToleranceMode.ABSOLUTE:
        allowed = tolerance.allowed
    else:
        allowed = tolerance.allowed * abs(old) / 100
    return Finding(
        change=ChangeType.METRIC,
        rule=metric,
        old_value=old,
        new_value=new,
        observed_delta=delta,
        allowed_delta=allowed,
        metric_name=metric_name,
        tolerance_mode=tolerance.mode,
        passed=magnitude <= allowed,
    )


def compare_traces(
    baseline: Trace,
    candidate: Trace,
    options: ComparisonOptions | None = None,
) -> ComparisonResult:
    """Compare traces using symmetric deltas for tolerance checks.

    The absolute delta is checked, so increases and decreases count equally.
    """
    selected = options or ComparisonOptions()
    old_indexed = [
        (i, step) for i, step in enumerate(baseline.steps) if step.tool is not None
    ]
    new_indexed = [
        (i, step) for i, step in enumerate(candidate.steps) if step.tool is not None
    ]
    old_steps = [step for _, step in old_indexed]
    new_steps = [step for _, step in new_indexed]
    old_names = [step.tool for step in old_steps]
    new_names = [step.tool for step in new_steps]
    findings: list[Finding] = []
    unmatched_old: list[tuple[int, Step]] = []
    unmatched_new: list[tuple[int, Step]] = []
    opcodes = SequenceMatcher(None, old_names, new_names, autojunk=False).get_opcodes()
    pairs: list[tuple[int, int]] = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            pairs.extend(
                (i, j) for i, j in zip(range(i1, i2), range(j1, j2), strict=True)
            )
        elif tag == "replace":
            shared = min(i2 - i1, j2 - j1)
            pairs.extend((i1 + offset, j1 + offset) for offset in range(shared))
            unmatched_old.extend((i, old_steps[i]) for i in range(i1 + shared, i2))
            unmatched_new.extend((j, new_steps[j]) for j in range(j1 + shared, j2))
        elif tag == "delete":
            unmatched_old.extend((i, old_steps[i]) for i in range(i1, i2))
        else:
            unmatched_new.extend((j, new_steps[j]) for j in range(j1, j2))

    # Collapse same-name, same-argument insert/delete pairs into moved findings.
    moved_old: set[int] = set()
    moved_new: set[int] = set()
    for oi, old_step in unmatched_old:
        for nj, new_step in unmatched_new:
            if (
                nj not in moved_new
                and old_step.tool == new_step.tool
                and _argument_equal(old_step.arguments, new_step.arguments)
            ):
                findings.append(
                    Finding(
                        change=ChangeType.MOVE,
                        rule="tool_sequence",
                        baseline_step_index=old_indexed[oi][0],
                        candidate_step_index=new_indexed[nj][0],
                        old_value=old_step.tool,
                        new_value=new_step.tool,
                        passed=False,
                    )
                )
                moved_old.add(oi)
                moved_new.add(nj)
                break
    for oi, step in unmatched_old:
        if oi not in moved_old:
            findings.append(
                Finding(
                    change=ChangeType.DELETION,
                    rule="tool_sequence",
                    baseline_step_index=old_indexed[oi][0],
                    old_value=step.tool,
                    passed=False,
                )
            )
    for nj, step in unmatched_new:
        if nj not in moved_new:
            findings.append(
                Finding(
                    change=ChangeType.INSERTION,
                    rule="tool_sequence",
                    candidate_step_index=new_indexed[nj][0],
                    new_value=step.tool,
                    passed=False,
                )
            )

    for oi, nj in pairs:
        old_step, new_step = old_steps[oi], new_steps[nj]
        if old_step.tool != new_step.tool:
            findings.append(
                Finding(
                    change=ChangeType.REPLACEMENT,
                    rule="tool_sequence",
                    baseline_step_index=old_indexed[oi][0],
                    candidate_step_index=new_indexed[nj][0],
                    old_value=old_step.tool,
                    new_value=new_step.tool,
                    passed=False,
                )
            )
        findings.extend(
            _structure_findings(
                old_step.arguments,
                new_step.arguments,
                "arguments",
                ChangeType.ARGUMENT,
                old_indexed[oi][0],
                new_indexed[nj][0],
                selected.ignore_argument_paths,
            )
        )
        if selected.compare_outputs:
            findings.extend(
                _structure_findings(
                    old_step.output,
                    new_step.output,
                    "output",
                    ChangeType.OUTPUT,
                    old_indexed[oi][0],
                    new_indexed[nj][0],
                )
            )

    if selected.compare_outputs:
        for index, (old_step, new_step) in enumerate(
            zip(baseline.steps, candidate.steps, strict=False)
        ):
            if old_step.tool is None and new_step.tool is None:
                findings.extend(
                    _structure_findings(
                        old_step.output,
                        new_step.output,
                        "output",
                        ChangeType.OUTPUT,
                        index,
                        index,
                    )
                )

    metric_names = ("input", "output", "total", "latency")
    for metric in metric_names:
        if metric == "total":
            old = _metric_total(baseline, "input")
            old_out = _metric_total(baseline, "output")
            new = _metric_total(candidate, "input")
            new_out = _metric_total(candidate, "output")
            old_total = None if old is None or old_out is None else old + old_out
            new_total = None if new is None or new_out is None else new + new_out
            before, after = old_total, new_total
        else:
            before, after = (
                _metric_total(baseline, metric),
                _metric_total(candidate, metric),
            )
        findings.append(
            _metric_finding(
                metric, before, after, selected.tolerances.get(metric, Tolerance())
            )
        )
    return ComparisonResult(
        findings=findings, passed=all(finding.passed for finding in findings)
    )
