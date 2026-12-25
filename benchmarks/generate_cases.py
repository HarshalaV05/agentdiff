"""Generate deterministic one-change regression traces for the benchmark."""

import json
import random
from pathlib import Path
from typing import Any

SEED = 7421


def generate_cases(
    output: Path, seed: int = SEED
) -> tuple[Path, list[tuple[Path, bool]]]:
    """Write a baseline and balanced good/regression cases; bool marks regressions."""
    baseline: dict[str, Any] = {
        "schema_version": 1,
        "trace_id": "benchmark-baseline",
        "steps": [
            {
                "tool": "search",
                "arguments": {"query": {"text": "weather", "limit": 3}},
                "tokens": {"input": 10, "output": 5},
                "latency_ms": 20,
            },
            {
                "tool": "summarize",
                "arguments": {"style": "brief"},
                "tokens": {"input": 8, "output": 4},
                "latency_ms": 15,
            },
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    baseline_path = output / "baseline.json"
    baseline_path.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
    mutations = {
        "removed_tool": lambda steps: steps.pop(0),
        "extra_tool": lambda steps: steps.append({"tool": "extra", "arguments": {}}),
        "reordered_tools": lambda steps: steps.reverse(),
        "renamed_tool": lambda steps: steps[0].update(tool="lookup"),
        "nested_argument": lambda steps: steps[0]["arguments"]["query"].update(limit=4),
        "token_increase": lambda steps: steps[0]["tokens"].update(input=11),
        "latency_increase": lambda steps: steps[0].update(latency_ms=21),
        "missing_measurement": lambda steps: steps[0].pop("latency_ms"),
    }
    cases: list[tuple[Path, bool]] = []
    for name in mutations:
        good = output / f"{name}_good.json"
        good.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
        cases.append((good, False))
        changed = json.loads(json.dumps(baseline))
        mutations[name](changed["steps"])
        changed["trace_id"] = name
        path = output / f"{name}_regression.json"
        path.write_text(json.dumps(changed, indent=2) + "\n", encoding="utf-8")
        cases.append((path, True))
    random.Random(seed).shuffle(cases)
    return baseline_path, cases


if __name__ == "__main__":
    generate_cases(Path(__file__).parent / "generated")
