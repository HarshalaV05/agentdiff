"""Pure policy learning from known-good traces."""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
from statistics import median

from agentdiff.compare import _json_differences, _metric_total
from agentdiff.models import Trace
from agentdiff.policy import Policy, step_count, validate_policy_data


class AmbiguousTracesError(ValueError):
    """Raised when good traces disagree on their tool sequence."""


def _sequence(trace: Trace) -> list[str]:
    return [step.tool for step in trace.steps if step.tool is not None]


def _relative(path: Path, output: Path) -> Path:
    return Path(os.path.relpath(path.resolve(), output.resolve().parent))


def _varying_argument_paths(traces: list[Trace]) -> list[str]:
    paths: set[str] = set()
    first_steps = traces[0].tool_call_steps()
    for trace in traces[1:]:
        for first, other in zip(first_steps, trace.tool_call_steps(), strict=True):
            for path, _, _ in _json_differences(first.arguments, other.arguments, "$"):
                paths.add(re.sub(r"\[\d+\]", "[*]", path))
    return sorted(paths)


def _metric_total_tokens(trace: Trace) -> int | float | None:
    input_total = _metric_total(trace, "input")
    output_total = _metric_total(trace, "output")
    return (
        None
        if input_total is None or output_total is None
        else input_total + output_total
    )


def _tolerance(traces: list[Trace], metric: str, headroom: float) -> float | None:
    if metric == "latency":
        values = [_metric_total(trace, "latency") for trace in traces]
    else:
        series = [
            [_metric_total(trace, name) for trace in traces]
            for name in ("input", "output")
        ]
        series.append([_metric_total_tokens(trace) for trace in traces])
        if any(any(value is None for value in values) for values in series):
            return None
        spreads = [
            max(value for value in values if value is not None)
            - min(value for value in values if value is not None)
            for values in series
        ]
        maxima = [
            max(value for value in values if value is not None) for values in series
        ]
        index = max(range(len(series)), key=lambda i: spreads[i])
        return spreads[index] + maxima[index] * headroom / 100
    if any(value is None for value in values):
        return None
    present = [value for value in values if value is not None]
    return max(present) - min(present) + max(present) * headroom / 100


def learn_policy(
    traces: list[Trace], paths: list[Path], output: Path, headroom_percent: float = 0
) -> tuple[Policy, list[str], list[str]]:
    """Infer a validated policy and return it with review notes and ignored paths."""
    if len(traces) < 2:
        raise ValueError("learn requires at least two traces")
    if not math.isfinite(headroom_percent) or headroom_percent < 0:
        raise ValueError("headroom-percent must be a finite non-negative number")
    for trace, path in zip(traces, paths, strict=True):
        if not trace.tool_call_steps():
            raise ValueError(f"{path}: trace has no tool-call steps")
    sequences = [_sequence(trace) for trace in traces]
    reference = sequences[0]
    differences: list[str] = []
    for index, sequence in enumerate(sequences[1:], start=1):
        for position in range(max(len(reference), len(sequence))):
            left = reference[position] if position < len(reference) else "<missing>"
            right = sequence[position] if position < len(sequence) else "<missing>"
            if left != right:
                differences.append(
                    f"{paths[0]} vs {paths[index]} at position {position}: "
                    f"{left} vs {right}"
                )
    if differences:
        raise AmbiguousTracesError("\n".join(differences))

    token_totals = [_metric_total_tokens(trace) for trace in traces]
    scores: list[int | float] = (
        [value for value in token_totals if value is not None]
        if all(value is not None for value in token_totals)
        else [step_count(trace) for trace in traces]
    )
    target = median(scores)
    chosen = min(
        range(len(traces)),
        key=lambda index: (abs(scores[index] - target), str(paths[index].resolve())),
    )

    ignored = _varying_argument_paths(traces)
    notes: list[str] = []
    metric_values: dict[str, float | None] = {}
    for label, metric in (("tokens", "total"), ("latency", "latency")):
        value = _tolerance(traces, metric, headroom_percent)
        metric_values[label] = value
        if value is None:
            notes.append(
                f"{label}: measurement missing in at least one trace; kept exact"
            )
    max_steps = math.ceil(
        max(step_count(trace) for trace in traces) * (1 + headroom_percent / 100)
    )
    raw = {
        "version": 1,
        "baseline": str(_relative(paths[chosen], output)),
        "compare": {
            "tool_sequence": "exact",
            "arguments": "exact",
            "output": "ignore",
            "tokens": {"mode": "exact"}
            if metric_values["tokens"] is None
            else {"mode": "absolute", "value": metric_values["tokens"]},
            "latency": {"mode": "exact"}
            if metric_values["latency"] is None
            else {"mode": "absolute", "value": metric_values["latency"]},
            "ignore_argument_paths": ignored,
        },
        "max_steps": max_steps,
    }
    policy = validate_policy_data(raw, output)
    return policy, notes, ignored
