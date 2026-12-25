"""Tests for human-readable report formatting."""

import json

from agentdiff.models import ChangeType, Finding
from agentdiff.report import render_json, render_markdown, render_text


def test_markdown_escapes_trace_values_in_table_cells() -> None:
    finding = Finding(
        change=ChangeType.REPLACEMENT,
        rule="tool_sequence",
        old_value="search|admin",
        new_value="[x](http://example.com) @someone `line1\nline2`",
        path="$.<field>",
        passed=False,
    )

    report = render_markdown("diff", [finding], False)

    assert "search&#124;admin" in report
    assert "&#91;x&#93;(http://example.com) &#64;someone" in report
    assert "&#96;line1&#92;nline2&#96;" in report
    assert "$.&lt;field&gt;" in report
    assert "| search|admin |" not in report
    assert "[x](http://example.com)" not in report
    assert "@someone" not in report


def test_metric_findings_use_dash_for_missing_step_indexes() -> None:
    finding = Finding(
        change=ChangeType.METRIC,
        rule="input",
        metric_name="input tokens",
        old_value=10,
        new_value=12,
        observed_delta=2,
        allowed_delta=0,
        passed=False,
    )

    text = render_text("diff", [finding], False)
    markdown = render_markdown("diff", [finding], False)
    payload = json.loads(render_json(finding))

    assert "input tokens steps=-:" in text
    assert "| input tokens | metric | - |" in markdown
    assert "None / None" not in markdown
    assert payload["baseline_step_index"] is None
    assert payload["candidate_step_index"] is None


def test_max_steps_markdown_row_shows_counts_and_limit_mode() -> None:
    finding = Finding(
        change=ChangeType.METRIC,
        rule="max_steps",
        baseline_step_index=3,
        candidate_step_index=5,
        old_value=3,
        new_value=5,
        observed_delta=5,
        allowed_delta=20,
        passed=True,
    )

    report = render_markdown("check", [finding], True)

    assert report.startswith("# AgentDiff report")
    assert "| max_steps | metric | 3 / 5 | 3 → 5 (max 20) | PASS |" in report
