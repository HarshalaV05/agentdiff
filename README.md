i# AgentDiff

AgentDiff compares recorded AI agent traces and checks tool behavior and resource changes against a versioned policy.

## Why AgentDiff

[Watch a 30-second demo](https://asciinema.org/a/3B9DzegbY7OQUZSn)

Agent behavior can regress between versions, while a CI check needs a repeatable way to compare a baseline with candidate runs. AgentDiff reads local JSON traces and applies deterministic sequence, argument, and resource rules without calling an agent or a model service.

The supplied research notes describe promptfoo, DeepEval, LangSmith AgentEvals, dryfire, and rubricate as tools that check agent trajectories against expectations, with expectations written by hand in several of the reviewed workflows. AgentDiff is aimed at baseline-to-candidate trace comparison, tolerance rules, and repeated-run stability. The notes do not establish that the reviewed tools lack these combined workflows, so no exclusivity claim is made. See [the notes](https://github.com/HarshalaV05/agentdiff/blob/main/docs/01-understand.md) for the specific findings and their limits.

## 60-second quickstart

Install from PyPI:

```bash
pip install traceparity
```

The PyPI package is `traceparity`; it installs the `agentdiff` command.

From source:

```bash
git clone https://github.com/HarshalaV05/agentdiff.git
cd agentdiff
python -m pip install -e '.[dev]'
```

Compare the included traces:

```bash
agentdiff diff examples/baseline.json examples/candidate_ok.json --policy examples/agentdiff.yaml
agentdiff diff examples/baseline.json examples/candidate_regression.json --policy examples/agentdiff.yaml --format markdown
```

Without a policy, every measurement is compared exactly. Use a policy to set resource tolerances, as in the quickstart commands above.

Check a candidate using a policy. Save this as `agentdiff.yaml`:

```yaml
version: 1
baseline: examples/baseline.json
compare:
  tool_sequence: exact
  arguments: exact
  output: ignore
  tokens:
    mode: percent
    value: 10
  latency:
    mode: absolute
    value: 25
stability:
  runs: 1
  minimum_score: 1.0
```

Then run:

```bash
agentdiff check --policy agentdiff.yaml --candidate examples/candidate_ok.json --format markdown
```

Exit status is `0` for a passing check, `1` for a regression or a score below the policy minimum, and `2` for invalid input or policy.

## Example output

```text
# diff

**Verdict: FAIL**

| Rule | Change | Steps | Delta / detail | Result |
|---|---|---|---|---|
| arguments | argument | 0 / 0 | path=$.query; 'weather in Paris' → 'weather in Berlin' | FAIL |
| input tokens | metric | - | 155 → 280 (delta +125, allowed 15.5, percent) | FAIL |
| output tokens | metric | - | 36 → 64 (delta +28, allowed 3.6, percent) | FAIL |
| total tokens | metric | - | 191 → 344 (delta +153, allowed 19.1, percent) | FAIL |
| latency | metric | - | 124.0 → 312.0 (delta +188, allowed 25, absolute) | FAIL |
| max_steps | metric | 2 / 2 | 2 → 2 (max 20) | PASS |
```

## Benchmark

The seeded benchmark is a regression self-test on injected cases. Its results do not claim real-world detection rates:

- Seed: `7421`
- Injected regressions detected: 8/8
- False positives: 0/8
- False-positive rate: 0.000%

Run `python benchmarks/run_benchmark.py` to regenerate benchmark cases and measured results.

## Policy reference

Version 1 YAML fields, defaults, tolerance modes, and path behavior are documented in [docs/policy-format.md](https://github.com/HarshalaV05/agentdiff/blob/main/docs/policy-format.md). Trace schema and optional measurement semantics are in [docs/trace-format.md](https://github.com/HarshalaV05/agentdiff/blob/main/docs/trace-format.md). `check` accepts repeated `--candidate` flags or a directory containing JSON traces. Stability `runs` sets the minimum candidate count; extra candidates are allowed. Stability scores passing runs over all supplied candidates and checks `minimum_score`.

## Learn a draft policy

`agentdiff learn` builds a policy draft from known-good traces for human review:

```bash
agentdiff learn traces/good-1.json traces/good-2.json traces/good-3.json --output agentdiff.yaml
```

At least two traces are required; 3 or more are recommended because the sample
size affects the inferred tolerances. Use `--headroom-percent N` to add that
percentage of headroom to inferred metric tolerances and the maximum step count.
Use `--force` to overwrite an existing output file.

Learning requires every trace to contain tool calls and requires their tool
sequences to match exactly. It selects a baseline trace whose token total (or
step count when token measurements are unavailable) is closest to the sample
median. The draft keeps tool sequence and arguments exact, ignores output,
ignores argument paths that vary across the traces, and infers absolute token
and latency tolerances from the observed spread plus any requested headroom.
When a measurement is missing from a trace, its tolerance stays exact. The
maximum step count is based on the largest observed count plus headroom.

The command does not infer semantic equivalence between tools, output rules,
argument transformations, or a policy for alternate tool sequences. Sequence
disagreement is ambiguous and produces no policy. Treat the generated policy
as a draft and review it before using it.

`learn` exits with `0` on success, `1` when tool sequences are ambiguous, and
`2` for invalid input or policy output (including too few traces, malformed
traces, invalid headroom, or an existing output without `--force`).

## Limitations

- AgentDiff evaluates supplied traces; it does not execute or instrument an agent.
- Traces must use the documented version 1 JSON format.
- Outputs are ignored by default; comparison supports exact output matching when enabled in policy.
- Missing token or latency measurements remain unavailable and can fail exact metric comparisons.
- Tool sequence alignment is deterministic but does not infer semantic equivalence between calls.
- The benchmark is a small synthetic suite, not evidence of performance on production agents or a comparison with other products.
- The research notes identify competitive workflow coverage as unverified; the notes recommend checking sources again before making broader claims.
- The repository includes fixes made after the 0.1.1 release (stability run count enforcement, non-tool output comparison, invalid UTF-8 handling); install from source to get them.

## GitHub Actions

The reusable [composite action](https://github.com/HarshalaV05/agentdiff/blob/main/action.yml) runs `agentdiff check --format markdown` and can post its report to a pull request. After checking out your repository and setting up Python, use:

```yaml
permissions:
  contents: read
  pull-requests: write

steps:
  - uses: actions/checkout@v4
  - uses: actions/setup-python@v5
    with:
      python-version: "3.12"
  - uses: HarshalaV05/agentdiff@v0.1.1
    with:
      policy: agentdiff.yaml
      candidates: |
        traces/candidate-1.json
        traces/candidate-2.json
      pr-number: ${{ github.event.pull_request.number }}
      github-token: ${{ github.token }}
```

The action installs AgentDiff from the referenced action checkout, prints the Markdown report, and comments on the supplied PR number. Omit `pr-number` to skip commenting; the token then is not needed.
