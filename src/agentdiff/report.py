"""Pure text and JSON formatting for comparison command results."""

import json
from typing import Any

from agentdiff.models import ComparisonResult, Finding


def _markdown_cell(value: Any) -> str:
    """Neutralize Markdown syntax and line breaks in one table cell."""
    text = str(value)
    replacements = {
        "&": "&amp;",
        "|": "&#124;",
        "`": "&#96;",
        "\n": "&#10;",
        "\r": "&#13;",
        "[": "&#91;",
        "]": "&#93;",
        "<": "&lt;",
        ">": "&gt;",
        "@": "&#64;",
        "\\": "&#92;",
    }
    return "".join(replacements.get(char, char) for char in text)


def _finding_text(finding: Finding) -> str:
    """Format one finding as a concise human-readable line."""
    if finding.rule == "max_steps":
        before = finding.old_value
        after = finding.new_value
        allowed = finding.allowed_delta
        limit = f"{allowed:g}" if isinstance(allowed, (int, float)) else allowed
        return (
            f"max_steps: {before} -> {after} (max {limit}) "
            f"{'PASS' if finding.passed else 'FAIL'}"
        )
    if finding.metric_name is not None:
        delta = finding.observed_delta
        signed_delta = f"{delta:+g}" if isinstance(delta, (int, float)) else str(delta)
        allowed = (
            f"{finding.allowed_delta:g}"
            if isinstance(finding.allowed_delta, (int, float))
            else str(finding.allowed_delta)
        )
        before = (
            f"{finding.old_value:g}"
            if finding.old_value is not None
            else "unavailable"
        )
        after = (
            f"{finding.new_value:g}"
            if finding.new_value is not None
            else "unavailable"
        )
        return (
            f"{finding.metric_name or finding.rule} steps=-: {before} -> {after} "
            f"(delta {signed_delta}, allowed {allowed}, "
            f"{finding.tolerance_mode.value if finding.tolerance_mode else 'exact'}) "
            f"{'PASS' if finding.passed else 'FAIL'}"
        )
    baseline_step = (
        "-" if finding.baseline_step_index is None else str(finding.baseline_step_index)
    )
    candidate_step = (
        "-"
        if finding.candidate_step_index is None
        else str(finding.candidate_step_index)
    )
    steps = f"baseline={baseline_step} candidate={candidate_step}"
    detail = (
        f"{finding.old_value!r} -> {finding.new_value!r}"
        if (
            finding.path is not None
            or finding.old_value is not None
            or finding.new_value is not None
        )
        else f"observed={finding.observed_delta!r} allowed={finding.allowed_delta!r}"
    )
    return (
        f"{finding.change.value} {steps} path={finding.path or '-'} {detail} "
        f"{'PASS' if finding.passed else 'FAIL'}"
    )


def render_text(title: str, findings: list[Finding], passed: bool) -> str:
    """Render a verdict followed by one line for each finding."""
    lines = [f"{title}: {'PASS' if passed else 'FAIL'}"]
    lines.extend(_finding_text(finding) for finding in findings)
    return "\n".join(lines)


def render_json(data: Any) -> str:
    """Serialize report data with deterministic key ordering."""
    if hasattr(data, "model_dump"):
        data = data.model_dump(mode="json")
    return json.dumps(data, indent=2, sort_keys=True)


def render_markdown(
    title: str,
    findings: list[Finding],
    passed: bool,
    stability: dict[str, Any] | None = None,
) -> str:
    """Render a comparison or check result as a concise Markdown report."""
    heading = "AgentDiff report" if title == "check" else title
    lines = [f"# {heading}", "", f"**Verdict: {'PASS' if passed else 'FAIL'}**", ""]
    lines.extend(
        ["| Rule | Change | Steps | Delta / detail | Result |", "|---|---|---|---|---|"]
    )
    if findings:
        for finding in findings:
            steps = (
                "-"
                if finding.metric_name is not None
                else f"{finding.baseline_step_index} / {finding.candidate_step_index}"
            )
            mode = (
                finding.tolerance_mode.value
                if finding.tolerance_mode is not None
                else "exact"
            )
            if finding.rule == "max_steps":
                limit = (
                    f"{finding.allowed_delta:g}"
                    if isinstance(finding.allowed_delta, (int, float))
                    else finding.allowed_delta
                )
                detail = f"{finding.old_value} → {finding.new_value} (max {limit})"
            else:
                detail = (
                    (
                        f"{finding.old_value} → {finding.new_value} "
                        f"(delta {finding.observed_delta:+g}, "
                        f"allowed {finding.allowed_delta:g}, "
                        f"{mode})"
                    )
                    if isinstance(finding.observed_delta, (int, float))
                    else f"{finding.observed_delta} (allowed {finding.allowed_delta})"
                    if finding.observed_delta is not None
                    else f"{finding.old_value!r} → {finding.new_value!r}"
                )
            if finding.path is not None:
                detail = f"path={finding.path}; {detail}"
            lines.append(
                "| "
                + " | ".join(
                    _markdown_cell(value)
                    for value in (
                        finding.metric_name or finding.rule,
                        finding.change.value,
                        steps,
                        detail,
                        "PASS" if finding.passed else "FAIL",
                    )
                )
                + " |"
            )
    else:
        lines.append("| — | — | — | No findings | PASS |")
    if stability is not None:
        lines.extend(
            [
                "",
                "## Stability",
                "",
                f"Passing runs: **{stability['passed']}/{stability['total']}** "
                f"(score {stability['score']:.3f}; "
                f"minimum {stability['minimum_score']:.3f})",
                "",
                "| Rule | Passed | Total | Rate |",
                "|---|---:|---:|---:|",
            ]
        )
        for rule, row in stability["per_rule"].items():
            lines.append(
                "| "
                + " | ".join(
                    _markdown_cell(value)
                    for value in (
                        rule,
                        row["passed"],
                        row["total"],
                        f"{row['rate']:.3f}",
                    )
                )
                + " |"
            )
        for metric, row in stability["resources"].items():
            lines.append(
                f"- {metric} delta: median {row['median_delta']}, "
                f"maximum {row['maximum_delta']}"
            )
    return "\n".join(lines)


def comparison_report(
    result: ComparisonResult, policy_findings: list[Finding]
) -> dict[str, Any]:
    """Build the stable JSON payload for one comparison."""
    return {
        "comparison": result.model_dump(mode="json"),
        "policy_findings": [
            finding.model_dump(mode="json") for finding in policy_findings
        ],
        "passed": result.passed and all(finding.passed for finding in policy_findings),
    }
