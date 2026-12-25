"""Tests for the AgentDiff command line interface."""

import json

from typer.testing import CliRunner

from agentdiff import __version__
from agentdiff.cli import app


def _trace(path, tool: str = "search") -> None:
    """Write a minimal trace fixture."""
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "trace_id": path.stem,
                "steps": [{"tool": tool, "arguments": {}}],
            }
        )
    )


def test_cli_version_option() -> None:
    """The version option prints the package version and exits cleanly."""
    runner = CliRunner()
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"agentdiff {__version__}" in result.output


def test_cli_without_arguments_prints_help() -> None:
    """Invoking the CLI without arguments prints usage help."""
    runner = CliRunner()
    result = runner.invoke(app)
    assert "Usage" in result.output


def test_diff_identical_and_json_output(tmp_path) -> None:
    """Identical traces pass and JSON output is parseable."""
    baseline, candidate = tmp_path / "base.json", tmp_path / "candidate.json"
    _trace(baseline)
    _trace(candidate)
    runner = CliRunner()
    assert runner.invoke(app, ["diff", str(baseline), str(candidate)]).exit_code == 0
    result = runner.invoke(
        app, ["diff", str(baseline), str(candidate), "--format", "json"]
    )
    assert result.exit_code == 0
    assert json.loads(result.stdout)["passed"] is True


def test_diff_regression_and_invalid_files_exit_codes(tmp_path) -> None:
    """Regressions fail and invalid traces or policies use exit code 2."""
    baseline, candidate = tmp_path / "base.json", tmp_path / "candidate.json"
    _trace(baseline)
    _trace(candidate, "other")
    runner = CliRunner()
    assert runner.invoke(app, ["diff", str(baseline), str(candidate)]).exit_code == 1
    missing = runner.invoke(
        app, ["diff", str(baseline), str(tmp_path / "missing")]
    )
    assert missing.exit_code == 2
    bad_policy = tmp_path / "bad.yaml"
    bad_policy.write_text("unknown: true\n")
    invalid = runner.invoke(
        app,
        ["diff", str(baseline), str(candidate), "--policy", str(bad_policy)],
    )
    assert invalid.exit_code == 2


def test_check_multiple_candidates_reports_summary(tmp_path) -> None:
    """Check evaluates two candidates and fails when either regresses."""
    baseline, good, bad = (
        tmp_path / name for name in ("base.json", "good.json", "bad.json")
    )
    _trace(baseline)
    _trace(good)
    _trace(bad, "other")
    policy = tmp_path / "policy.yaml"
    policy.write_text(f"version: 1\nbaseline: {baseline.name}\n")
    result = CliRunner().invoke(
        app,
        [
            "check",
            "--policy",
            str(policy),
            "--candidate",
            str(good),
            "--candidate",
            str(bad),
        ],
    )
    assert result.exit_code == 1
    assert "1/2 passed" in result.stdout
