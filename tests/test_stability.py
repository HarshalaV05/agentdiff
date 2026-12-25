"""Tests for repeated-run stability aggregation."""

from agentdiff.compare import compare_traces
from agentdiff.models import Step, Trace, Usage
from agentdiff.policy import Policy
from agentdiff.stability import score_stability


def _trace(tool: str = "search") -> Trace:
    """Build a trace with one tool call."""
    return Trace(schema_version=1, trace_id=tool, steps=[Step(tool=tool, arguments={})])


def _score(tools: list[str]) -> dict[str, object]:
    baseline = _trace()
    results = [compare_traces(baseline, _trace(tool)) for tool in tools]
    rules = [[] for _ in tools]
    return score_stability(results, rules, Policy())


def test_stability_known_fraction_four_of_five() -> None:
    summary = _score(["search"] * 4 + ["other"])
    assert summary["passed"] == 4
    assert summary["total"] == 5
    assert summary["score"] == 0.8


def test_stability_single_candidate() -> None:
    summary = _score(["search"])
    assert (summary["passed"], summary["total"], summary["score"]) == (1, 1, 1.0)


def test_stability_all_pass_and_all_fail() -> None:
    assert _score(["search"] * 3)["score"] == 1.0
    assert _score(["other"] * 3)["score"] == 0.0


def test_stability_reports_per_rule_rates_and_resource_deltas() -> None:
    baseline = Trace(
        schema_version=1,
        trace_id="baseline",
        steps=[
            Step(
                tool="search",
                arguments={},
                tokens=Usage(input=5, output=5),
                latency_ms=10,
            )
        ],
    )
    candidates = [
        Trace(
            schema_version=1,
            trace_id=str(input_count),
            steps=[
                Step(
                    tool="search",
                    arguments={},
                    tokens=Usage(input=input_count, output=5),
                    latency_ms=latency,
                )
            ],
        )
        for input_count, latency in ((6, 12), (8, 14), (5, 10))
    ]
    results = [compare_traces(baseline, candidate) for candidate in candidates]
    summary = score_stability(results, [[] for _ in candidates], Policy())
    assert summary["passed"] == 1
    assert summary["per_rule"]["input"] == {"passed": 1, "total": 3, "rate": 1 / 3}
    assert summary["resources"]["tokens"] == {"median_delta": 1.0, "maximum_delta": 3.0}
    assert summary["resources"]["latency"] == {
        "median_delta": 2.0,
        "maximum_delta": 4.0,
    }
