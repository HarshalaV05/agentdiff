"""Version 1 policy loading, serialization, and rule evaluation."""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from agentdiff.models import (
    ChangeType,
    ComparisonOptions,
    Finding,
    Tolerance,
    ToleranceMode,
    Trace,
)


class PolicyError(ValueError):
    """Raised when a policy cannot be read or validated."""


class MetricPolicy(BaseModel):
    """Tolerance rule for a resource metric."""

    model_config = ConfigDict(extra="forbid")

    mode: ToleranceMode = ToleranceMode.EXACT
    value: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_value(self) -> "MetricPolicy":
        """Require a non-negative value exactly when the mode needs one."""
        if self.mode == ToleranceMode.EXACT and self.value is not None:
            raise ValueError("value is only allowed for absolute or percent mode")
        if self.mode != ToleranceMode.EXACT and self.value is None:
            raise ValueError("value is required for absolute or percent mode")
        return self


class ComparePolicy(BaseModel):
    """Comparison settings stored in a policy file."""

    model_config = ConfigDict(extra="forbid")

    tool_sequence: Literal["exact"] = "exact"
    arguments: Literal["exact"] = "exact"
    output: Literal["ignore", "exact"] = "ignore"
    tokens: MetricPolicy = Field(default_factory=MetricPolicy)
    latency: MetricPolicy = Field(default_factory=MetricPolicy)
    ignore_argument_paths: list[str] = Field(default_factory=list)


class StabilityPolicy(BaseModel):
    """Run count and pass score threshold for stability checks."""

    model_config = ConfigDict(extra="forbid")

    runs: int = Field(default=1, ge=1)
    minimum_score: float = Field(default=1.0, ge=0, le=1)


class Policy(BaseModel):
    """Validated version 1 AgentDiff policy."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    baseline: Path | None = None
    candidates: list[Path] | None = None
    compare: ComparePolicy = Field(default_factory=ComparePolicy)
    forbidden_tools: list[str] | None = None
    max_steps: int | None = Field(default=None, ge=1)
    stability: StabilityPolicy = Field(default_factory=StabilityPolicy)


def _unknown_fields(raw: Any, model: type[BaseModel], prefix: str = "") -> None:
    """Raise a readable error naming the first unknown policy field."""
    if not isinstance(raw, dict):
        return
    known = set(model.model_fields)
    for key, value in raw.items():
        if key not in known:
            raise PolicyError(f"Unknown policy field: {prefix}{key}")
        if key == "compare" and isinstance(value, dict):
            _unknown_fields(value, ComparePolicy, f"{prefix}compare.")
            for name in ("tokens", "latency"):
                if name in value:
                    _unknown_fields(value[name], MetricPolicy, f"compare.{name}.")
        elif key == "stability":
            _unknown_fields(value, StabilityPolicy, f"{prefix}stability.")


def load_policy(path: str | Path) -> Policy:
    """Load a YAML policy and resolve its paths from the policy directory."""
    policy_path = Path(path)
    try:
        raw: Any = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise PolicyError(f"Could not read policy {policy_path}: {exc}") from exc
    policy = validate_policy_data(raw, policy_path)
    folder = policy_path.resolve().parent
    if policy.baseline is not None and not policy.baseline.is_absolute():
        policy.baseline = folder / policy.baseline
    if policy.candidates is not None:
        policy.candidates = [
            item if item.is_absolute() else folder / item for item in policy.candidates
        ]
    return policy


def validate_policy_data(raw: Any, label: str | Path = "<policy>") -> Policy:
    """Validate raw version 1 policy data without resolving its paths."""
    _unknown_fields(raw, Policy)
    try:
        policy = Policy.model_validate(raw or {})
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise PolicyError(f"Invalid policy {label}: {details}") from exc
    return policy


def validate_policy_text(text: str, label: str | Path = "<policy>") -> Policy:
    """Parse and validate serialized policy text using the loader's rules."""
    try:
        raw: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PolicyError(f"Invalid policy {label}: {exc}") from exc
    return validate_policy_data(raw, label)


def dump_policy(policy: Policy) -> str:
    """Serialize a policy as readable YAML."""
    data = policy.model_dump(mode="json", exclude_none=True)
    return yaml.safe_dump(data, sort_keys=False)


def comparison_options(policy: Policy) -> ComparisonOptions:
    """Convert policy comparison settings to compare.py options."""
    tolerances: dict[str, Tolerance] = {}
    rules = (
        ("input", policy.compare.tokens),
        ("output", policy.compare.tokens),
        ("total", policy.compare.tokens),
        ("latency", policy.compare.latency),
    )
    for name, rule in rules:
        tolerances[name] = Tolerance(
            mode=rule.mode,
            allowed=0 if rule.value is None else rule.value,
        )
    return ComparisonOptions(
        compare_outputs=policy.compare.output == "exact",
        ignore_argument_paths=policy.compare.ignore_argument_paths,
        tolerances=tolerances,
    )


def evaluate_policy_rules(policy: Policy, trace: Trace) -> list[Finding]:
    """Return findings for forbidden tools and the maximum step count."""
    findings: list[Finding] = []
    forbidden = set(policy.forbidden_tools or [])
    for index, step in enumerate(trace.steps):
        if step.tool is not None and step.tool in forbidden:
            findings.append(
                Finding(
                    change=ChangeType.REPLACEMENT,
                    rule="forbidden_tools",
                    candidate_step_index=index,
                    new_value=step.tool,
                    passed=False,
                )
            )
    if policy.max_steps is not None:
        count = step_count(trace)
        findings.append(
            Finding(
                change=ChangeType.METRIC,
                rule="max_steps",
                observed_delta=count,
                allowed_delta=policy.max_steps,
                passed=count <= policy.max_steps,
            )
        )
    return findings


def step_count(trace: Trace) -> int:
    """Return the total number of recorded steps in a trace."""
    return len(trace.steps)
