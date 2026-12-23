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
