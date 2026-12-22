# Understanding the problem

## Problem

AI agent behavior can regress between versions. AgentDiff is intended to compare a baseline trace with a candidate trace using tolerance rules, learn a draft policy from several known-good traces, and gate CI using repeated-run stability and cost/token deltas. The project description says these workflows are offline. The notes do not specify the trace format, tolerance semantics, stability calculation, or which costs/tokens are recorded; those details are **unverified**.

## Who has the problem

The supported audience is anyone who needs to check agent behavior across a baseline and candidate, derive an initial policy from known-good runs, or gate CI on stability and cost/token changes. Specific job titles, team sizes, industries, and how often this problem occurs are **unverified**.

## Comparison of tools in the notes

| Tool | What it checks | Offline in CI without API keys | Tool-call order/argument assertions | Gaps noted for agent behavior |
|---|---|---|---|---|
| [promptfoo](https://www.promptfoo.dev/docs/configuration/expected-outputs/deterministic/) | Deterministic trajectory assertions (tool used, argument match, sequence, step count) and LLM-based graders | Not stated. Trajectory checks need trace data exported from an instrumented agent. | Yes | Expectations are written by hand; it needs traces from a built, instrumented agent. Its OpenAI Agents guide says it does not infer dollar cost on that path. |
| [DeepEval](https://deepeval.com/docs/metrics-tool-correctness) | ToolCorrectnessMetric compares called tools with expected tools; optional ordering, argument checks, and LLM-judged tool selection | Unclear; the notes cite a third-party tutorial saying the default metric builds a judge model that needs a key. | Yes; ordering and argument checks are opt-in. | Expected tools must be written per test case; baseline-versus-candidate diffing is not stated. |
| [LangSmith evals (AgentEvals)](https://docs.langchain.com/langsmith/trajectory-evals/index.html) | Trajectory match against a reference (strict and subset/superset modes, argument match modes) or an LLM judge | Not stated | Yes, against a reference trajectory | Needs a hand-built reference trajectory; LangChain notes rigid trajectory checks break down. |
| [dryfire](https://github.com/getdryfire/dryfire) | Ordered tool calls (`calls_tool`, `not_calls_tool`, `tool_args`, `call_order`) with mocked tools | Yes, per its README; deterministic, no API key in CI, and a GitHub Action is available. | Yes | Assertions are written by hand. It runs its own agent loop against a prompt and tool schema rather than recording the user's real agent; baseline-versus-candidate diffing is not stated. |
| [rubricate](https://pypi.org/project/rubricate/) | Recorded agent runs against rubric assertions: tool-call order, forbidden/required calls, and call budgets | Yes for `check`, per its description; a GitHub Action is available. | Order and required/forbidden calls are stated; argument assertions are not stated. | Rules are written by hand in YAML; baseline-versus-candidate diffing and policy inference are not stated. |

These rows summarize only the supplied research notes. Any capability or gap not stated there is **unverified**. The notes also say the source links should be verified before relying on them.

## The narrower gap AgentDiff targets

The notes observe that the tools reviewed assert on trajectories against hand-written expectations. AgentDiff targets a narrower workflow: compare a baseline trace with a candidate trace under tolerance rules, learn a draft policy from several known-good traces, and gate CI on N-run stability and cost/token deltas. The notes do not establish that the five tools lack all or any of these combined workflows. Whether this gap is real across the broader tool landscape is **unverified**; the notes explicitly recommend another GitHub check before making that claim.

## Three differentiators

1. **Baseline-to-candidate comparison with tolerance rules.** The described workflow compares two traces and applies tolerances. Whether any listed tool already supports this exact workflow is **unverified**.
2. **Draft policy learning from known-good traces.** The described workflow learns a draft policy from multiple good runs. Whether any listed tool already supports this is **unverified**.
3. **N-run stability and cost/token CI gates.** The described workflow gates CI on repeated-run stability and cost/token deltas. Whether any listed tool already supports this combination is **unverified**.

## Biggest risk

The biggest risk is that existing tools already cover most of the proposed workflow. The notes show that all five tools have some trajectory checks, several check tool order and arguments, and dryfire and rubricate describe offline CI support. They do not verify whether the tools already cover baseline-versus-candidate comparison with tolerances, policy learning from good runs, or N-run stability and cost/token gating. The amount of overlap, and therefore the size of AgentDiff's distinct gap, is **unverified**.
