# Codex evidence pack: AgentDiff (published on PyPI as `traceparity`)

AgentDiff compares recorded AI agent traces against a baseline and a versioned policy, offline and deterministically, and can learn a draft policy from known-good runs.

- Repository: https://github.com/HarshalaV05/agentdiff
- Release: https://github.com/HarshalaV05/agentdiff/releases/tag/v0.1.1
- PyPI: https://pypi.org/project/traceparity/ (`pip install traceparity` installs the `agentdiff` command)
- Demo recording: https://asciinema.org/a/3B9DzegbY7OQUZSn
- Full session log: [evidence/log.md](https://github.com/HarshalaV05/agentdiff/blob/main/evidence/log.md)

## How I used Codex

- Tool: Codex CLI v0.179.0, signed in with a ChatGPT Go plan. The only models my plan offered were GPT-6-Luna and a legacy GPT-5.6-Luna, so every session used GPT-6-Luna.
- I used default medium reasoning effort for all sessions. For the diff core and `learn`, I compensated by having Codex propose its design first and requesting changes before approving.
- `AGENTS.md` (created with `/init`, then rewritten) fixed the rules for every session: tests for every function, offline tests, ask before adding dependencies, one logical change per commit, no secrets.
- Design before code: for the diff core and `learn`, I made Codex propose its design first. I requested 8 changes on the diff core and 6 on `learn` before approving.
- Codex followed the rules: it paused to ask before adding PyYAML, and it refused to write the comparison doc from empty research notes instead of inventing facts.
- I used `/status` at the start and during work to check my limit, and `/model` to see what my plan offered.
- Token counts: I did not record per-session token usage. Codex printed totals at the end of some sessions, and /status showed 93% of my monthly limit left at the start.
- Not used: scheduled tasks and skills. `@codex review`: see the note under Review.

## Stage by stage

### Understand
Codex first refused to write the comparison because my notes file was empty, so I did the research myself. The notes cover promptfoo, DeepEval, LangSmith AgentEvals, dryfire, and rubricate, with source links. Codex then structured the comparison from those notes, marking unsupported claims as unverified. I found a closer competitor (`agent-trajectory-diff`) after the plan was written and recorded it in the notes. Files: `docs/01-understand-notes.md`, `docs/01-understand.md`.

### Plan
Codex drafted `docs/02-plan.md` (user stories, trace schema, modules, policy format, 8 milestones, cut list). I reviewed it, found seven gaps (alignment rule, tolerance modes, exit codes, stability inputs, missing CI and release work, and others), and recorded my decisions in the plan.

### Build
Milestones were one session each: trace models, diff core, policy format, `diff` and `check` commands with reports and stability scoring, benchmark, and `learn`. Early on Codex could not run the checks in its sandbox, so I ran ruff, mypy, and pytest myself. That found a real bug: the console script pointed at a plain function, so Typer never parsed arguments. I traced it and Codex fixed it.

### Test
66 tests pass at about 95% coverage. CI failed on my first push; I reproduced it with a fresh clone, found it was an older commit, and confirmed CI went green on Python 3.11 and 3.12. The benchmark injects 8 regressions and reports 8/8 detected with 0/8 false positives. It is a regression self-test, not a claim about real-world detection rates.

### Review
I opened a pull request for `learn`. I did not try @codex review on the pull request; I ran a strict review prompt in the Codex CLI instead. It raised 7 findings: empty traces writing `max_steps=0`, non-finite headroom crashing, a narrow self-acceptance test, unescaped Markdown cells, `None / None` metric rows, a mislabeled `max_steps` row, and missing docs. I fixed six in order of risk, each with a failing test first, and handled the seventh in the README. Pull request: https://github.com/HarshalaV05/agentdiff/pull/1

Before submitting I ran a read-only review of the whole repository in the Codex CLI. It found three more issues (stability.runs was not enforced, output comparison skipped non-tool steps, and invalid UTF-8 input produced a traceback), and I fixed all three with regression tests (commit 7285008). It found no secrets in the files or git history.

### Document
README (quickstart, example output, policy and `learn` reference, limitations, Actions usage), trace and policy format docs, changelog, release notes, and a terminal demo recording. I rendered the README on TestPyPI, found broken relative links and stale output, and fixed them before the real release.

### Ship
Dry run on TestPyPI (0.1.0, then 0.1.1). PyPI rejected `agentdiff` as too similar to an existing project, and `behaviordiff` was already taken. I checked every spelling variant and released as `traceparity` 0.1.1, tagged `v0.1.1`, with a GitHub release. A clean install in a fresh environment works.

### Automate
GitHub Actions CI runs ruff, mypy, and pytest on Python 3.11 and 3.12. A reusable composite action runs `agentdiff check` and posts the Markdown report as a pull request comment. Its demo workflow failed on its first run (a doubled path in the example policy and an empty report); I traced both from the run log and Codex fixed them with a regression test. Actions: https://github.com/HarshalaV05/agentdiff/actions

## Honest notes

- Codex could not run checks inside its sandbox, so I verified results locally.
- Competitor research was gathered outside Codex (web research in a chat assistant) and checked against the linked sources before use.
- The benchmark is a small synthetic suite. The README says so.
- `agent-trajectory-diff` is a close competitor found late; I make no exclusivity claim.

## Screenshots

![01-understand](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/01-understand.png)

![02-plan](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/02-plan.png)

![03-build-commits](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/03-build-commits.png)

![04-test-ci](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/04-test-ci.png)

![05-review-pr](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/05-review-pr.png)

![06-github-release](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/06-github-release.png)

![06-pypi-release](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/06-pypi-release.png)

![07-demo-recording](https://raw.githubusercontent.com/HarshalaV05/agentdiff/main/evidence/screenshots/07-demo-recording.png)

