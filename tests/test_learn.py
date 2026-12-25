"""Tests for learning policies from known-good traces."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentdiff.cli import app
from agentdiff.compare import compare_traces
from agentdiff.policy import comparison_options, evaluate_policy_rules, load_policy
from agentdiff.trace_io import load_trace


def write_trace(path: Path, steps: list[dict]) -> None:
    """Write a synthetic version 1 trace."""
    path.write_text(
        json.dumps({"schema_version": 1, "trace_id": path.stem, "steps": steps})
    )


def invoke_learn(paths: list[Path], output: Path, *options: str):
    args = ["learn", *map(str, paths), "--output", str(output), *options]
    return CliRunner().invoke(app, args)


@pytest.mark.parametrize(
    ("scenario", "trace_count", "headroom"),
    [
        ("identical", 2, 0),
        ("varying_tokens", 2, 0),
        ("varying_latency", 2, 0),
        ("missing_metrics", 2, 0),
        ("varying_tokens", 5, 25),
    ],
)
def test_learned_policy_accepts_every_input_trace(
    tmp_path: Path, scenario: str, trace_count: int, headroom: int
) -> None:
    traces: list[Path] = []
    for index in range(trace_count):
        step: dict = {"tool": "search", "arguments": {"query": "weather"}}
        if scenario != "missing_metrics":
            token_variation = index if scenario == "varying_tokens" else 0
            latency_variation = index if scenario == "varying_latency" else 0
            step["tokens"] = {
                "input": 10 + token_variation,
                "output": 5 + token_variation,
            }
            step["latency_ms"] = 20 + latency_variation
        path = tmp_path / f"{scenario}-{index}.json"
        write_trace(path, [step])
        traces.append(path)

    output = tmp_path / f"{scenario}-{trace_count}-{headroom}.yaml"
    result = invoke_learn(
        traces, output, "--headroom-percent", str(headroom)
    )

    assert result.exit_code == 0, result.output
    policy = load_policy(output)
    baseline = load_trace(policy.baseline)
    for path in traces:
        candidate = load_trace(path)
        comparison = compare_traces(baseline, candidate, comparison_options(policy))
        rules = evaluate_policy_rules(policy, candidate)
        assert comparison.passed, f"{scenario}: {path} failed comparison"
        assert all(item.passed for item in rules), f"{scenario}: {path} failed rules"


def test_learn_round_trip_with_variable_missing_argument(tmp_path) -> None:
    traces = sorted(Path("examples/good_runs").glob("*.json"))
    output = tmp_path / "agentdiff.yaml"
    result = invoke_learn(traces, output)
    assert result.exit_code == 0, result.output
    assert "3 traces" in result.output
    assert "$.region" in result.output
    policy = load_policy(output)
    baseline = load_trace(policy.baseline)
    for path in traces:
        candidate = load_trace(path)
        comparison = compare_traces(baseline, candidate, comparison_options(policy))
        rules = evaluate_policy_rules(policy, candidate)
        assert comparison.passed
        assert all(item.passed for item in rules)


def test_learn_ambiguous_sequences_exit_one_without_file(tmp_path) -> None:
    traces = sorted(Path("examples/good_runs_ambiguous").glob("*.json"))
    output = tmp_path / "policy.yaml"
    result = invoke_learn(traces, output)
    assert result.exit_code == 1
    assert "position 1" in result.output
    assert "<missing> vs fetch" in result.output
    assert not output.exists()


def test_learn_rejects_single_trace_and_guards_overwrite(tmp_path) -> None:
    trace = Path("examples/good_runs/run-1.json")
    output = tmp_path / "policy.yaml"
    assert invoke_learn([trace], output).exit_code == 2
    output.write_text("preserve me")
    result = invoke_learn([trace, trace], output)
    assert result.exit_code == 2
    assert output.read_text() == "preserve me"


def test_learn_rejects_trace_without_tool_calls(tmp_path) -> None:
    empty = tmp_path / "empty.json"
    nonempty = tmp_path / "nonempty.json"
    write_trace(empty, [{"arguments": {"note": "not a tool call"}}])
    write_trace(nonempty, [{"tool": "x", "arguments": {}}])
    output = tmp_path / "policy.yaml"

    result = invoke_learn([empty, nonempty], output)

    assert result.exit_code == 2
    assert str(empty) in result.output
    assert "no tool-call steps" in result.output
    assert not output.exists()


def test_learn_rejects_non_finite_or_negative_headroom(tmp_path) -> None:
    traces = sorted(Path("examples/good_runs").glob("*.json"))[:2]
    for index, value in enumerate(("nan", "inf", "-inf", "-1")):
        output = tmp_path / f"policy-{index}.yaml"

        result = invoke_learn(
            traces, output, "--headroom-percent", value
        )

        assert result.exit_code == 2
        assert "headroom-percent must be a finite non-negative number" in result.output
        assert "Traceback" not in result.output
        assert not output.exists()


def test_learn_headroom_and_missing_measurement_notes(tmp_path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    write_trace(
        first,
        [
            {
                "tool": "x",
                "arguments": {},
                "tokens": {"input": 10, "output": 5},
                "latency_ms": 10,
            }
        ],
    )
    write_trace(
        second,
        [
            {
                "tool": "x",
                "arguments": {},
                "tokens": {"input": 12, "output": 7},
                "latency_ms": 12,
            }
        ],
    )
    output = tmp_path / "policy.yaml"
    result = invoke_learn([first, second], output, "--headroom-percent", "10")
    assert result.exit_code == 0, result.output
    policy = load_policy(output)
    assert policy.compare.tokens.value == 5.9
    assert policy.compare.latency.value == 3.2
    assert policy.max_steps == 2

    missing = tmp_path / "missing.json"
    write_trace(missing, [{"tool": "x", "arguments": {}}])
    output2 = tmp_path / "missing-policy.yaml"
    result = invoke_learn([first, missing], output2)
    assert result.exit_code == 0, result.output
    policy2 = load_policy(output2)
    assert policy2.compare.tokens.mode.value == "exact"
    assert policy2.compare.latency.mode.value == "exact"
    assert "measurement missing" in result.output


def test_learn_invalid_trace_exits_two(tmp_path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    result = invoke_learn(
        [bad, Path("examples/good_runs/run-1.json")], tmp_path / "x.yaml"
    )
    assert result.exit_code == 2
