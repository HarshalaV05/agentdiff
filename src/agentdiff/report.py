"""Pure text and JSON formatting for comparison command results."""

import json
from typing import Any

from agentdiff.models import ComparisonResult, Finding


def _finding_text(finding: Finding) -> str:
    """Format one finding as a concise human-readable line."""
    steps = (
        f"baseline={finding.baseline_step_index} "
        f"candidate={finding.candidate_step_index}"
    )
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
