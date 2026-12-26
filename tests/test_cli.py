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
    missing = runner.invoke(app, ["diff", str(baseline), str(tmp_path / "missing")])
    assert missing.exit_code == 2
    bad_policy = tmp_path / "bad.yaml"
    bad_policy.write_text("unknown: true\n")
    invalid = runner.invoke(
        app,
        ["diff", str(baseline), str(candidate), "--policy", str(bad_policy)],
    )
    assert invalid.exit_code == 2


def test_invalid_utf8_trace_prints_short_error_without_traceback(tmp_path) -> None:
    baseline, candidate = tmp_path / "base.json", tmp_path / "candidate.json"
    baseline.write_bytes(b"\xff")
    _trace(candidate)
    result = CliRunner().invoke(app, ["diff", str(baseline), str(candidate)])
    assert result.exit_code == 2
    assert "Could not read trace" in result.output
    assert "Traceback" not in result.output


def test_invalid_utf8_policy_prints_short_error_without_traceback(tmp_path) -> None:
    baseline, candidate, policy = (
        tmp_path / "base.json",
        tmp_path / "candidate.json",
        tmp_path / "policy.yaml",
    )
    _trace(baseline)
    _trace(candidate)
    policy.write_bytes(b"\xff")
    result = CliRunner().invoke(
        app, ["diff", str(baseline), str(candidate), "--policy", str(policy)]
    )
    assert result.exit_code == 2
    assert "Could not read policy" in result.output
    assert "Traceback" not in result.output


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


def test_check_stability_threshold_and_markdown(tmp_path) -> None:
    baseline = tmp_path / "base.json"
    _trace(baseline)
    candidates = [tmp_path / f"candidate-{index}.json" for index in range(5)]
    for path in candidates[:4]:
        _trace(path)
    _trace(candidates[4], "other")
    policy = tmp_path / "policy.yaml"
    policy.write_text(
        f"version: 1\nbaseline: {baseline.name}\n"
        "stability:\n  runs: 5\n  minimum_score: 0.8\n"
    )
    args = ["check", "--policy", str(policy), "--format", "markdown"]
    for path in candidates:
        args.extend(["--candidate", str(path)])
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0
    assert "Passing runs: **4/5**" in result.stdout
    assert "Verdict: PASS" in result.stdout


def test_check_requires_at_least_policy_runs_candidates(tmp_path) -> None:
    baseline, one, two, three = (
        tmp_path / name for name in ("base.json", "one.json", "two.json", "three.json")
    )
    for path in (baseline, one, two, three):
        _trace(path)
    policy = tmp_path / "policy.yaml"
    runner = CliRunner()

    def check(runs: int, candidates: list) -> object:
        policy.write_text(
            f"version: 1\nbaseline: {baseline.name}\nstability:\n  runs: {runs}\n",
            encoding="utf-8",
        )
        args = ["check", "--policy", str(policy)]
        for candidate in candidates:
            args.extend(["--candidate", str(candidate)])
        return runner.invoke(app, args)

    insufficient = check(5, [one])
    assert insufficient.exit_code == 2
    assert "requires at least 5 candidates" in insufficient.output
    assert check(1, [one]).exit_code == 0
    assert check(2, [one, two, three]).exit_code == 0


def test_diff_markdown_lists_verdict_and_rule(tmp_path) -> None:
    baseline, candidate = tmp_path / "base.json", tmp_path / "candidate.json"
    _trace(baseline)
    _trace(candidate, "other")
    result = CliRunner().invoke(
        app, ["diff", str(baseline), str(candidate), "--format", "markdown"]
    )
    assert result.exit_code == 1
    assert "Verdict: FAIL" in result.stdout
    assert "tool_sequence" in result.stdout


def test_example_policy_accepts_good_and_rejects_regression() -> None:
    """The checked in example policy gates its two documented candidates."""
    runner = CliRunner()
    base = [
        "diff",
        "examples/baseline.json",
        "examples/candidate_ok.json",
        "--policy",
        "examples/agentdiff.yaml",
    ]
    good = runner.invoke(app, base)
    bad = runner.invoke(
        app, [*base[:2], "examples/candidate_regression.json", *base[3:]]
    )
    assert good.exit_code == 0
    assert bad.exit_code == 1


def test_check_uses_repository_example_paths_without_baseline() -> None:
    """The check command resolves example paths from the repository root."""
    runner = CliRunner()
    base = ["check", "--policy", "examples/agentdiff.yaml"]
    good = runner.invoke(app, [*base, "--candidate", "examples/candidate_ok.json"])
    bad = runner.invoke(
        app, [*base, "--candidate", "examples/candidate_regression.json"]
    )
    assert good.exit_code == 0
    assert bad.exit_code == 1


def test_metric_findings_name_metric_and_tolerance_in_all_formats() -> None:
    """Metric output includes values, deltas, tolerance mode, and JSON labels."""
    runner = CliRunner()
    args = [
        "diff",
        "examples/baseline.json",
        "examples/candidate_ok.json",
        "--policy",
        "examples/agentdiff.yaml",
    ]
    text = runner.invoke(app, args)
    assert (
        "total tokens steps=-: 191 -> 193 (delta +2, allowed 19.1, percent) PASS"
        in text.stdout
    )
    markdown = runner.invoke(app, [*args, "--format", "markdown"])
    assert "total tokens" in markdown.stdout
    payload = runner.invoke(app, [*args, "--format", "json"])
    metrics = [
        finding
        for finding in json.loads(payload.stdout)["comparison"]["findings"]
        if finding["change"] == "metric"
    ]
    assert metrics[0]["metric_name"] == "input tokens"
    assert metrics[0]["tolerance_mode"] == "percent"


def test_max_steps_markdown_shows_baseline_and_candidate_counts(tmp_path) -> None:
    baseline = tmp_path / "baseline.json"
    candidate = tmp_path / "candidate.json"
    baseline.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "trace_id": "baseline",
                "steps": [{"tool": "a"}, {"tool": "b"}],
            }
        )
    )
    candidate.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "trace_id": "candidate",
                "steps": [{"tool": "a"}, {"tool": "b"}, {"tool": "c"}],
            }
        )
    )
    policy = tmp_path / "policy.yaml"
    policy.write_text(f"version: 1\nbaseline: {baseline.name}\nmax_steps: 4\n")

    result = CliRunner().invoke(
        app,
        [
            "diff",
            str(baseline),
            str(candidate),
            "--policy",
            str(policy),
            "--format",
            "markdown",
        ],
    )

    assert "| max_steps | metric | 2 / 3 | 2 → 3 (max 4) | PASS |" in result.stdout
