"""Aggregate repeated candidate comparisons into a stability score."""

from collections import defaultdict
from statistics import median
from typing import Any

from agentdiff.models import ComparisonResult, Finding
from agentdiff.policy import Policy


def score_stability(
    results: list[ComparisonResult],
    policy_findings: list[list[Finding]],
    policy: Policy,
) -> dict[str, Any]:
    """Summarize pass rate, per-rule rates, and resource deltas for candidate runs."""
    total = len(results)
    if total == 0:
        raise ValueError("At least one candidate result is required")
    passed = [
        result.passed and all(finding.passed for finding in rules)
        for result, rules in zip(results, policy_findings, strict=True)
    ]
    rule_runs: dict[str, list[bool]] = defaultdict(lambda: [True] * total)
    deltas: dict[str, list[float]] = defaultdict(list)
    for index, (result, rules) in enumerate(zip(results, policy_findings, strict=True)):
        for finding in [*result.findings, *rules]:
            rule_runs[finding.rule][index] = (
                rule_runs[finding.rule][index] and finding.passed
            )
            if isinstance(finding.observed_delta, (int, float)):
                if finding.rule == "total":
                    deltas["tokens"].append(float(finding.observed_delta))
                elif finding.rule == "latency":
                    deltas["latency"].append(float(finding.observed_delta))
    rates = {
        rule: {"passed": sum(values), "total": total, "rate": sum(values) / total}
        for rule, values in sorted(rule_runs.items())
    }
    resources: dict[str, dict[str, float | None]] = {}
    for metric in ("tokens", "latency"):
        values = deltas[metric]
        resources[metric] = {
            "median_delta": median(values) if values else None,
            "maximum_delta": max(values) if values else None,
        }
    count = sum(passed)
    score = count / total
    return {
        "passed": count,
        "total": total,
        "score": score,
        "minimum_score": policy.stability.minimum_score,
        "meets_minimum": score >= policy.stability.minimum_score,
        "per_rule": rates,
        "resources": resources,
    }
