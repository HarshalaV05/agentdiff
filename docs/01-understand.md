# Understanding the problem

## Problem

AgentDiff tests AI agent behavior from recorded traces, offline in CI. The behavior under test includes tool-call sequence, tool-call arguments, policy rules, and cost. This framing comes from the task description; the research notes below do not contain supporting detail.

## Who has the problem

People who need to catch regressions in AI agent behavior in CI are the intended audience. **Unverified:** the notes do not identify specific roles, teams, or organizations that have this problem.

## Tools in the notes

The notes list these projects but leave every evaluation field empty. All capability comparisons are therefore **unverified**.

| Tool | What it checks | Offline in CI without API keys | Tool-call order/argument assertions | Notes on gaps for agent behavior | Source link |
|---|---|---|---|---|---|
| promptfoo | Unverified | Unverified | Unverified | Unverified | Unverified |
| DeepEval | Unverified | Unverified | Unverified | Unverified | Unverified |
| LangSmith evals | Unverified | Unverified | Unverified | Unverified | Unverified |
| Agent-specific tool (name not filled in) | Unverified | Unverified | Unverified | Unverified | Unverified |

## Gap AgentDiff fills

Based on the task description, AgentDiff addresses regression testing for agent behavior from recorded traces in offline CI, covering tool-call sequence, arguments, policy rules, and cost. **Unverified:** the notes do not establish which of the listed tools lack these capabilities, so the comparative market gap is not confirmed.

## Three differentiators

These are differentiators in the requested product framing, not verified comparisons against the listed tools:

1. **Recorded-trace testing:** tests agent behavior from recorded traces.
2. **Behavior-level assertions:** covers tool-call sequence and arguments, along with policy rules.
3. **Cost regression checks in offline CI:** includes cost among the tested behavior and is intended to run offline in CI.

The notes do not verify whether these are unique to AgentDiff. **Unverified:** uniqueness against other tools.

## Biggest risk

**Unverified:** the biggest risk is not established by the notes. The most immediate research risk is that the comparison is incomplete: all tool fields are blank, the agent-specific tool is unnamed, and no source links are provided. This prevents a supported claim about the size or uniqueness of AgentDiff’s gap.
