# Research notes (read from each project's docs; verify links before relying on them)

## promptfoo
- Checks: deterministic trajectory assertions (tool-used, tool-args-match, tool-sequence, step-count) plus LLM-based graders
- Runs offline in CI without API keys: not stated; trajectory checks need trace data exported from an instrumented agent
- Tool-call order/argument assertions: yes
- Gaps for agent behavior: expectations written by hand; needs traces from a built, instrumented agent; its OpenAI Agents guide says it does not infer dollar cost on that path
- Source link: https://www.promptfoo.dev/docs/configuration/expected-outputs/deterministic/ and https://www.promptfoo.dev/docs/guides/evaluate-openai-agents-python/

## DeepEval
- Checks: ToolCorrectnessMetric compares tools called with expected tools; optional ordering, argument checks, and LLM-judged tool selection
- Runs offline in CI without API keys: unclear; one third-party tutorial says the default metric builds a judge model needing a key (verify)
- Tool-call order/argument assertions: yes, but ordering and argument checks are opt-in settings
- Gaps for agent behavior: expected tools must be written per test case; no baseline-vs-candidate diff stated
- Source link: https://deepeval.com/docs/metrics-tool-correctness

## LangSmith evals (AgentEvals)
- Checks: trajectory match against a reference trajectory (strict and subset/superset style modes, argument match modes) or an LLM judge
- Runs offline in CI without API keys: not stated
- Tool-call order/argument assertions: yes, against a reference trajectory
- Gaps for agent behavior: needs a hand-built reference trajectory; LangChain notes rigid trajectory checks break down
- Source link: https://docs.langchain.com/langsmith/trajectory-evals/index.html and https://langchain.com/resources/agent-evals

## dryfire (agent-specific tool)
- Checks: ordered tool calls (calls_tool, not_calls_tool, tool_args, call_order) with mocked tools
- Runs offline in CI without API keys: yes per its README (deterministic, no API key in CI), GitHub Action available
- Tool-call order/argument assertions: yes
- Gaps for agent behavior: assertions are written by hand; runs its own agent loop against a prompt and tool schema rather than recording your real agent; baseline-vs-candidate diff not stated
- Source link: https://github.com/getdryfire/dryfire

## rubricate (agent-specific tool)
- Checks: recorded agent runs against rubric assertions: tool-call order, forbidden/required calls, call budgets
- Runs offline in CI without API keys: yes for `check` per its description; GitHub Action available
- Tool-call order/argument assertions: order and required/forbidden calls stated; arguments not stated
- Gaps for agent behavior: rules written by hand in YAML; baseline-vs-candidate diff and policy inference not stated
- Source link: https://pypi.org/project/rubricate/

## My conclusion (to confirm)
Existing tools assert on trajectories against hand-written expectations. Not seen in what I read: baseline-vs-candidate diffing with tolerance, learning a draft policy from good runs, and N-run stability gating. Check GitHub once more for these before claiming a gap.
