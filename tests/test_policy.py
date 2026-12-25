"""Tests for version 1 YAML policies."""

import pytest
import yaml

from agentdiff.models import Step, Trace
from agentdiff.policy import (
    Policy,
    PolicyError,
    comparison_options,
    dump_policy,
    evaluate_policy_rules,
    load_policy,
)


def test_valid_policy_defaults_and_conversion() -> None:
    policy = Policy.model_validate({"version": 1})
    assert policy.compare.output == "ignore"
    assert policy.stability.runs == 1
    options = comparison_options(policy)
    assert not options.compare_outputs
    assert options.tolerances["total"].allowed == 0


def test_relative_paths_resolve_from_policy_folder(tmp_path) -> None:
    folder = tmp_path / "policies"
    folder.mkdir()
    path = folder / "agentdiff.yaml"
    path.write_text(
        "version: 1\nbaseline: base.json\ncandidates: [one.json, two.json]\n",
        encoding="utf-8",
    )
    policy = load_policy(path)
    assert policy.baseline == folder.resolve() / "base.json"
    assert policy.candidates == [
        folder.resolve() / "one.json",
        folder.resolve() / "two.json",
    ]


def test_unknown_field_names_field(tmp_path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("version: 1\ncandidate: x.json\n", encoding="utf-8")
    with pytest.raises(PolicyError, match="candidate"):
        load_policy(path)


def test_malformed_yaml_and_missing_policy_have_clear_errors(tmp_path) -> None:
    """Malformed YAML and absent policy files become readable policy errors."""
    malformed = tmp_path / "malformed.yaml"
    malformed.write_text("version: [unterminated\n", encoding="utf-8")
    with pytest.raises(PolicyError, match="Could not read policy"):
        load_policy(malformed)
    with pytest.raises(PolicyError, match="Could not read policy"):
        load_policy(tmp_path / "missing.yaml")


@pytest.mark.parametrize(
    "raw",
    [
        {"version": 1, "compare": {"tokens": {"mode": "absolute", "value": -1}}},
        {"version": 1, "stability": {"minimum_score": 1.1}},
        {"version": 1, "stability": {"runs": 0}},
    ],
)
def test_invalid_ranges_rejected(tmp_path, raw) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(PolicyError):
        load_policy(path)


def test_forbidden_tool_hit_and_miss_and_max_steps_inclusive() -> None:
    policy = Policy(forbidden_tools=["shell"], max_steps=2)
    hit = Trace(schema_version=1, trace_id="hit", steps=[Step(tool="shell"), Step()])
    findings = evaluate_policy_rules(policy, hit)
    assert [(finding.rule, finding.passed) for finding in findings] == [
        ("forbidden_tools", False),
        ("max_steps", True),
    ]
    miss = Trace(schema_version=1, trace_id="miss", steps=[Step(tool="search")])
    assert all(finding.passed for finding in evaluate_policy_rules(policy, miss))


def test_yaml_round_trip() -> None:
    policy = Policy.model_validate(
        {
            "version": 1,
            "baseline": "base.json",
            "compare": {"tokens": {"mode": "percent", "value": 12}},
            "forbidden_tools": ["shell"],
        }
    )
    round_trip = Policy.model_validate(yaml.safe_load(dump_policy(policy)))
    assert round_trip == policy
