# Changelog

All notable changes to AgentDiff are recorded here.

## 0.1.1

- README fixes for PyPI: absolute links, current example output, install instructions.
- The PyPI package is published as `behaviordiff` and installs the `agentdiff` command.

## 0.1.0

- Trace models and JSON loading, with explicit handling of missing measurements.
- Deterministic baseline-to-candidate diff: tool sequence alignment, structural argument comparison, and token and latency tolerances.
- Versioned YAML policy format with forbidden tools and a step limit.
- `diff` and `check` commands with text, JSON and Markdown output, and exit codes 0, 1 and 2.
- `learn` command that drafts a policy from known-good traces.
- Repeated-run stability scoring.
- Deterministic synthetic regression benchmark and measured results.
- Python 3.11 and 3.12 CI checks and a reusable pull request reporting action.
