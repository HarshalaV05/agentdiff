"""Run the deterministic trace regression benchmark and write measured results."""

import time
from pathlib import Path

from generate_cases import generate_cases

from agentdiff.compare import compare_traces
from agentdiff.policy import Policy, comparison_options, evaluate_policy_rules
from agentdiff.trace_io import load_trace


def run_benchmark(root: Path) -> Path:
    """Generate cases, measure detection metrics and runtime, and save Markdown."""
    generated = root / "generated"
    baseline_path, cases = generate_cases(generated)
    baseline = load_trace(baseline_path)
    policy = Policy()
    regressions = 0
    false_positives = 0
    regression_total = sum(is_regression for _, is_regression in cases)
    good_total = len(cases) - regression_total
    started = time.perf_counter()
    for path, is_regression in cases:
        candidate = load_trace(path)
        result = compare_traces(baseline, candidate, comparison_options(policy))
        detected = not result.passed or any(
            not finding.passed for finding in evaluate_policy_rules(policy, candidate)
        )
        if is_regression and detected:
            regressions += 1
        elif not is_regression and detected:
            false_positives += 1
    runtime = time.perf_counter() - started
    detection_rate = regressions / regression_total
    false_positive_rate = false_positives / good_total
    result_path = root / "RESULTS.md"
    result_path.write_text(
        "# AgentDiff regression benchmark\n\n"
        f"- Seed: `{7421}`\n"
        f"- Regression cases detected: {regressions}/{regression_total}\n"
        f"- Detection rate: {detection_rate:.3%}\n"
        f"- False positives: {false_positives}/{good_total}\n"
        f"- False-positive rate: {false_positive_rate:.3%}\n"
        f"- Runtime: {runtime:.6f} seconds\n",
        encoding="utf-8",
    )
    return result_path


if __name__ == "__main__":
    print(run_benchmark(Path(__file__).parent))
