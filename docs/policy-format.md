# Policy format

`agentdiff.yaml` is a versioned YAML file. Version 1 accepts only the fields shown
below; unknown fields are reported by name. Paths are resolved relative to the
directory containing the policy file.

```yaml
version: 1
baseline: traces/baseline.json
candidates:
  - traces/candidate.json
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
  ignore_argument_paths: []
forbidden_tools: [shell]
max_steps: 20
stability:
  runs: 5
  minimum_score: 0.8
```

`baseline` and `candidates` are optional. Comparison defaults to exact tool
sequence and arguments, ignored outputs, exact token and latency totals, and no
ignored argument paths. Metric modes are `exact`, `absolute`, or `percent`;
absolute and percent modes require a non-negative `value`. `forbidden_tools` and
`max_steps` are optional. `max_steps` is inclusive. Stability defaults to one run
and a minimum score of 1.0. Runs must be positive and the score must be in 0–1.
For `check`, `runs` is the minimum number of candidates that must be supplied;
fewer candidates produce an input error (exit code 2). Supplying more candidates
than `runs` is allowed, and the stability score uses all supplied candidates.

## Learning a policy draft

`agentdiff learn TRACE TRACE... --output POLICY` creates a policy from at least
two known-good traces. For example:

```bash
agentdiff learn traces/good-1.json traces/good-2.json traces/good-3.json --output agentdiff.yaml
```

The command accepts `--headroom-percent N` (default `0`) and `--force` to
overwrite an existing output file. Three or more traces are recommended:
sample size matters because learning estimates argument variation and resource
spread from the supplied traces. The result is a draft for human review.

Learning infers the following from traces with identical tool sequences:

- A baseline trace closest to the median token total, or to the median step
  count when token measurements are unavailable.
- Exact tool sequence and arguments, with argument paths that vary between
  traces added to `ignore_argument_paths`.
- Ignored output, as well as absolute token and latency tolerances based on
  observed spread plus the requested headroom. A tolerance stays exact when a
  required measurement is missing.
- `max_steps` from the largest observed step count plus headroom.

It does not infer semantic equivalence, output matching rules, argument
transformations, or support for alternate tool sequences. Different tool
sequences are ambiguous and do not produce a policy. Each trace must contain
tool calls.

Exit codes are `0` for success, `1` for ambiguous tool sequences, and `2` for
invalid input or output, including fewer than two traces, invalid traces,
invalid headroom, or an existing output file without `--force`.
