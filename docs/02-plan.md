# AgentDiff plan

AgentDiff is **git diff for agent behavior**: it compares recorded runs, explains meaningful changes, and lets teams turn known-good behavior into a CI policy. The first version stays offline and deterministic. This is a product and implementation plan; details below are proposed defaults where the understanding notes mark behavior unverified.

## User stories

- As an agent developer, I can compare baseline and candidate JSON traces and see which tool calls, arguments, outputs, tokens, or latency changed.
- As a reviewer, I can allow known variability with explicit tolerances and inspect a readable diff with actionable failures.
- As a team onboarding an agent, I can provide several known-good traces and get a draft `agentdiff.yaml` policy to review and edit.
- As a CI owner, I can check a candidate against policy and fail the job on a regression without API keys or network access.
- As an evaluator, I can repeat runs and distinguish consistent behavior from a one-off match.
- As an operator, I can save a report artifact suitable for code review and debugging.

## Trace JSON

One trace is a JSON object. `steps` are ordered; a step may have an optional tool call and optional measured usage. Keep values as JSON so traces are portable and do not require a model-provider SDK.

```json
{
  "schema_version": 1,
  "trace_id": "run-001",
  "steps": [
    {
      "tool": "search",
      "arguments": {"query": "weather in Paris"},
      "output": {"temperature_c": 18},
      "tokens": {"input": 120, "output": 24},
      "latency_ms": 83
    },
    {
      "tool": null,
      "arguments": null,
      "output": "It is 18 C in Paris.",
      "tokens": {"input": 35, "output": 12},
      "latency_ms": 41
    }
  ]
}
```

`tool` is a string for a call or null for a non-tool step; `arguments` and `output` are arbitrary JSON values or null when unavailable. `tokens` has non-negative integer `input` and `output` counts, and `latency_ms` is a non-negative number. Missing measurements are allowed and reported as unavailable, never silently treated as zero. Tool-call steps preserve sequence order. Trace IDs are labels, not comparison keys.

## Package modules

- `models.py`: validated trace, step, usage, policy, comparison, and report models.
- `trace_io.py`: read/write JSON traces and validate schema versions.
- `policy.py`: load, validate, and serialize `agentdiff.yaml`.
- `compare.py`: deterministic step alignment and diff rules.
- `learn.py`: infer draft policy values from a set of good traces.
- `stability.py`: aggregate N-run outcomes and score stability.
- `report.py`: render text, JSON, and Markdown reports.
- `cli.py`: Typer commands and exit codes; keep command wiring thin.

## Diff rules and tolerances

Compare tool calls by ordered position. Default behavior is strict: a missing/extra call, changed tool name, changed argument value, or changed argument structure is a regression. Compare JSON arguments structurally, with object key order ignored and array order retained. For outputs, default to exact structural comparison; policy can ignore output or select JSON paths to compare. Report step insertions/deletions rather than shifting the rest of the trace into misleading mismatches.

Numeric and resource tolerances are explicit. Proposed options per metric are `exact`, `absolute` (maximum absolute delta), and `percent` (maximum relative delta); token and latency budgets can also use `max_increase` or `max_total`. Optional argument paths can be ignored or assigned numeric tolerances. Missing values are distinct from numeric zero. Tolerance boundaries are inclusive. Reports show observed delta, allowed delta, and the rule that decided pass/fail. Unknown tolerance keys and invalid ranges fail policy validation.

## Learning a draft policy

`learn` accepts two or more known-good traces. It aligns calls by position and derives a conservative common trajectory: calls present in every trace become required; differing sequences or tools are surfaced as ambiguity for review rather than guessed away. For arguments, stable values become exact expectations; varying numeric values can produce a range or spread-based tolerance only when enabled by the user. Outputs default to ignored unless the user opts into output comparison, since arbitrary output variability is common. For tokens and latency, infer observed maxima plus configurable headroom (default 0%); show sample count and observed range. The command writes a draft policy with comments/diagnostics where representable and prints any ambiguity. Learning does not label traces good or silently widen rules to fit future candidates.

## Policy file: `agentdiff.yaml`

```yaml
version: 1
baseline: traces/baseline.json
candidate: traces/candidate.json
compare:
  tool_sequence: exact
  arguments: exact
  output: ignore
  tokens:
    mode: max_increase
    percent: 10
  latency:
    mode: max_increase
    percent: 20
  ignore_argument_paths: []
stability:
  runs: 5
  minimum_score: 0.8
```

Paths are relative to the policy file. A learned policy may instead contain a `steps` list with expected tool names, argument match rules, and per-step resource budgets; the CLI accepts either explicit trace paths or policy defaults. Validate the schema and report unknown fields clearly. Keep the format versioned so future changes can be migrated deliberately.

## CLI

- `agentdiff diff BASELINE CANDIDATE [--policy agentdiff.yaml] [--format text|json|markdown]`: compare two traces and return nonzero on a policy violation.
- `agentdiff learn TRACE... --output agentdiff.yaml [--headroom-percent N]`: write a draft policy from good traces; never overwrite an existing file without an explicit `--force`.
- `agentdiff check --policy agentdiff.yaml [--candidate PATH]`: CI entry point; validate inputs, compare, and return stable pass/fail exit codes.
- `agentdiff report --policy agentdiff.yaml --input results.json [--format markdown|json] [--output PATH]`: format a saved comparison or stability result. Reports include trace references, matched/mismatched steps, metric deltas, policy decisions, and stability summary.

## N-run stability scoring

Run or collect N candidate traces for the same scenario and compare each against the same baseline/policy. A run passes when it has no hard trajectory violation and meets configured resource budgets. Define `stability_score = passing_runs / N`; report the raw count as well as score. Gate on `minimum_score`, and report per-rule pass rates to reveal flaky dimensions. Require N >= 1; reject mixed scenarios and malformed traces. Do not average away tool-sequence failures. If costs are present, report median and maximum token/latency deltas in addition to per-run budget outcomes. AgentDiff scores supplied traces; executing an agent is out of scope for the initial CLI.

## Build order

Each milestone is scoped to one Codex session and produces a reviewable increment.

1. **Trace model and IO:** versioned models, JSON validation, fixtures, and schema docs.
2. **Deterministic diff core:** ordered tool/argument/output comparison, structured diff results, and unit coverage.
3. **Policy format:** YAML validation, defaults, path resolution, and policy examples.
4. **`diff` and `check`:** CLI wiring, exit codes, text/JSON output, and offline integration coverage.
5. **`learn`:** consensus and ambiguity handling, draft YAML output, and fixtures with variable good traces.
6. **Stability:** N-run aggregation and scoring, policy gates, and deterministic cases.
7. **Reports and regression benchmark:** Markdown report plus benchmark suite and CI-facing summary.
8. **Docs and release hardening:** usage docs, examples, error messages, and package/CI checks.

## Test strategy

All tests use checked-in synthetic traces and run offline. Unit-test schema validation, structural JSON comparison, alignment, tolerance boundaries, missing metrics, policy parsing, learning, scoring, and exit codes. Add end-to-end CLI tests that create temporary trace and policy files. The regression benchmark starts from a known-good baseline and injects one change at a time: reordered/removed/extra tool, renamed tool, changed argument (including nested and array values), changed output, token increase, latency increase, and missing measurement. It must assert which cases are caught, which pass within tolerance, and the report's named rule and delta. Add repeated-run fixtures with known passing fractions (for example 4/5 => 0.8) to pin the stability calculation. Benchmark results should be deterministic and require no LLM or network.

## Risks

- Real traces can vary naturally, so strict defaults may create noisy failures; permissive defaults may hide regressions. Keep tolerances visible and reviewable.
- Matching by position can misattribute changes after insertions; make insertions/deletions explicit and avoid pretending to infer semantic correspondence.
- Providers report token and latency values differently; label these as captured measurements, permit missing values, and avoid claiming dollar cost without a documented pricing source.
- Draft learning can overfit a small sample or encode an accidental behavior. Preserve sample ranges and ambiguity, and require human review of generated policy.
- Trace outputs may contain sensitive data. Document local file handling and avoid logging full payloads by default.
- The product gap against existing tools is unverified in the understanding notes; validate it before making strong competitive claims.

## Cut list

Drop first, in this order, if scope or schedule tightens:

1. **Playground**: static interactive demo is not needed for the offline CLI value.
2. **LLM judge**: it breaks the deterministic, offline core and adds provider/key dependencies.
3. **MCP server**: defer until the trace, policy, and CLI contracts are stable.

Also keep agent execution, automatic instrumentation, provider-specific pricing, and semantic output judging out of the first release. The initial product compares recorded behavior.

## Decisions after review

- The tool sequence consists of steps with a non-null `tool`. Non-tool steps count only toward token and latency totals.
- Tool sequences are aligned with a sequence-alignment algorithm (difflib.SequenceMatcher on tool names). Arguments are compared only for matched pairs; unmatched steps are reported as insertions or deletions.
- v0.1 tolerance modes: exact, absolute, percent (tokens and latency), plus optional ignore_argument_paths. max_total is deferred.
- Policy gains optional `forbidden_tools` and `max_steps`.
- `check` accepts repeated `--candidate` flags or a directory of traces. One candidate means N = 1.
- Exit codes: 0 pass, 1 regression or policy violation, 2 invalid input or policy file.
- Milestone 8 includes: GitHub Actions CI (ruff, mypy, pytest on Python 3.11 and 3.12), a reusable action that posts the Markdown report as a PR comment, and a PyPI release.
