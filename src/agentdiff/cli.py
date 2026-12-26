"""Command line interface for AgentDiff."""

import math
from pathlib import Path
from typing import Any

import typer

from agentdiff import __version__
from agentdiff.compare import compare_traces
from agentdiff.learn import AmbiguousTracesError, learn_policy
from agentdiff.models import ComparisonResult, Finding
from agentdiff.policy import (
    Policy,
    PolicyError,
    comparison_options,
    dump_policy,
    evaluate_policy_rules,
    load_policy,
    validate_policy_text,
)
from agentdiff.report import (
    comparison_report,
    render_json,
    render_markdown,
    render_text,
)
from agentdiff.stability import score_stability
from agentdiff.trace_io import TraceIOError, load_trace

app = typer.Typer(no_args_is_help=True)


@app.command()
def learn(
    traces: list[Path] = typer.Argument(...),  # noqa: B008
    output: Path = typer.Option(..., "--output"),  # noqa: B008
    headroom_percent: float = typer.Option(0, "--headroom-percent"),
    force: bool = typer.Option(False, "--force"),
) -> None:
    """Learn a draft policy from known-good traces."""
    if len(traces) < 2:
        typer.echo("learn requires at least two traces", err=True)
        raise typer.Exit(2)
    if not math.isfinite(headroom_percent) or headroom_percent < 0:
        typer.echo(
            "headroom-percent must be a finite non-negative number", err=True
        )
        raise typer.Exit(2)
    if output.exists() and not force:
        typer.echo(
            f"Output already exists: {output} (use --force to overwrite)", err=True
        )
        raise typer.Exit(2)
    try:
        loaded = [load_trace(path) for path in traces]
        policy, notes, ignored = learn_policy(loaded, traces, output, headroom_percent)
    except AmbiguousTracesError as exc:
        typer.echo(f"Ambiguous tool sequences:\n{exc}", err=True)
        raise typer.Exit(1) from exc
    except (TraceIOError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    serialized = dump_policy(policy)
    try:
        validate_policy_text(serialized, output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(serialized, encoding="utf-8")
        load_policy(output)
    except (OSError, PolicyError) as exc:
        if output.exists() and not force:
            output.unlink(missing_ok=True)
        typer.echo(f"Could not write valid policy: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Learned policy from {len(traces)} traces.")
    if len(traces) == 2:
        typer.echo("Review note: 3 or more traces are recommended.")
    typer.echo(f"Baseline: {policy.baseline}")
    typer.echo(f"Ignored argument paths: {', '.join(ignored) if ignored else 'none'}")
    typer.echo(
        f"Tolerances: tokens={policy.compare.tokens.mode.value}"
        f"({policy.compare.tokens.value}), latency={policy.compare.latency.mode.value}"
        f"({policy.compare.latency.value}), max_steps={policy.max_steps}"
    )
    for note in notes:
        typer.echo(f"Review: {note}")


def version_callback(value: bool) -> None:
    """Print the installed version and exit when requested."""
    if value:
        typer.echo(f"agentdiff {__version__}")
        raise typer.Exit()


@app.callback()
def callback(
    version: bool = typer.Option(
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show the installed version and exit.",
    ),
) -> None:
    """Show AgentDiff command help."""


def _policy(path: Path | None) -> Policy | None:
    """Load an optional policy, converting known input errors to exit code 2."""
    if path is None:
        return None
    try:
        return load_policy(path)
    except PolicyError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc


def _run_comparison(
    baseline_path: Path, candidate_path: Path, policy: Policy | None
) -> tuple[ComparisonResult, list[Finding]]:
    """Load traces and evaluate comparison and candidate policy rules."""
    baseline = load_trace(baseline_path)
    candidate = load_trace(candidate_path)
    result = compare_traces(
        baseline, candidate, None if policy is None else comparison_options(policy)
    )
    policy_findings = [] if policy is None else evaluate_policy_rules(policy, candidate)
    for finding in policy_findings:
        if finding.rule == "max_steps":
            finding.baseline_step_index = len(baseline.steps)
            finding.candidate_step_index = len(candidate.steps)
            finding.old_value = len(baseline.steps)
            finding.new_value = len(candidate.steps)
    return result, policy_findings


def _emit(
    format: str,
    title: str,
    result: ComparisonResult,
    policy_findings: list[Finding],
) -> bool:
    """Print one comparison in the selected format and return its outcome."""
    passed = result.passed and all(item.passed for item in policy_findings)
    if format == "json":
        typer.echo(render_json(comparison_report(result, policy_findings)))
    elif format == "markdown":
        typer.echo(render_markdown(title, result.findings + policy_findings, passed))
    else:
        typer.echo(render_text(title, result.findings + policy_findings, passed))
    return passed


@app.command()
def diff(
    baseline: Path = typer.Argument(...),  # noqa: B008
    candidate: Path = typer.Argument(...),  # noqa: B008
    policy_path: Path | None = typer.Option(None, "--policy"),  # noqa: B008
    format: str = typer.Option("text", "--format"),  # noqa: B008
) -> None:
    """Compare a baseline trace with a candidate trace."""
    if format not in {"text", "json", "markdown"}:
        typer.echo("Format must be text, json, or markdown", err=True)
        raise typer.Exit(2)
    policy = _policy(policy_path)
    try:
        result, policy_findings = _run_comparison(baseline, candidate, policy)
    except TraceIOError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    if not _emit(format, "diff", result, policy_findings):
        raise typer.Exit(1)


@app.command()
def check(
    policy_path: Path = typer.Option(..., "--policy"),  # noqa: B008
    baseline_path: Path | None = typer.Option(None, "--baseline"),  # noqa: B008
    candidates: list[Path] | None = typer.Option(None, "--candidate"),  # noqa: B008
    format: str = typer.Option("text", "--format"),  # noqa: B008
) -> None:
    """Check candidate traces against a policy for CI."""
    if format not in {"text", "json", "markdown"}:
        typer.echo("Format must be text, json, or markdown", err=True)
        raise typer.Exit(2)
    policy = _policy(policy_path)
    baseline = baseline_path or (None if policy is None else policy.baseline)
    selected = candidates or (
        [] if policy is None or policy.candidates is None else policy.candidates
    )
    expanded: list[Path] = []
    for item in selected:
        if item.is_dir():
            expanded.extend(
                sorted(
                    path
                    for path in item.iterdir()
                    if path.is_file() and path.suffix.lower() == ".json"
                )
            )
        else:
            expanded.append(item)
    if baseline is None or not expanded:
        typer.echo("A baseline and at least one candidate are required", err=True)
        raise typer.Exit(2)
    if policy is not None and len(expanded) < policy.stability.runs:
        typer.echo(
            f"Policy requires at least {policy.stability.runs} candidates; "
            f"received {len(expanded)}",
            err=True,
        )
        raise typer.Exit(2)
    entries: list[dict[str, Any]] = []
    comparison_results: list[ComparisonResult] = []
    all_policy_findings: list[list[Finding]] = []
    passed_count = 0
    try:
        for candidate_path in expanded:
            result, rule_findings = _run_comparison(baseline, candidate_path, policy)
            comparison_results.append(result)
            all_policy_findings.append(rule_findings)
            outcome = result.passed and all(item.passed for item in rule_findings)
            passed_count += int(outcome)
            entries.append(
                {
                    "candidate": str(candidate_path),
                    **comparison_report(result, rule_findings),
                }
            )
    except TraceIOError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    stability = (
        None
        if policy is None
        else score_stability(comparison_results, all_policy_findings, policy)
    )
    overall = (
        passed_count == len(entries)
        if stability is None
        else bool(stability["meets_minimum"])
    )
    if format == "json":
        typer.echo(
            render_json(
                {
                    "candidates": entries,
                    "summary": {
                        "passed": passed_count,
                        "total": len(entries),
                        "passed_all": overall,
                    },
                    "stability": stability,
                }
            )
        )
    elif format == "markdown":
        findings = [
            Finding.model_validate(item, strict=False)
            for entry in entries
            for item in entry["comparison"]["findings"] + entry["policy_findings"]
        ]
        typer.echo(render_markdown("check", findings, overall, stability))
    else:
        for entry, candidate_path in zip(entries, expanded, strict=True):
            findings = [
                Finding.model_validate(item, strict=False)
                for item in (entry["comparison"]["findings"] + entry["policy_findings"])
            ]
            typer.echo(render_text(str(candidate_path), findings, entry["passed"]))
        typer.echo(
            f"Summary: {passed_count}/{len(entries)} passed: "
            f"{'PASS' if overall else 'FAIL'}"
        )
    if not overall:
        raise typer.Exit(1)
