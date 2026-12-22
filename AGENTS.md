# AGENTS.md
Project: AgentDiff - regression testing for AI agent behavior (tool calls, args, order, cost). Python CLI + GitHub Action + MCP server + static playground.
Package name: agentdiff. CLI command: agentdiff. Policy file: agentdiff.yaml.
Stack: Python 3.11+, pydantic v2, typer, PyYAML, pytest, ruff, mypy (strict), MCP Python SDK.
Layout: src/agentdiff/, tests/, examples/, docs/, evidence/, playground/.
Rules:
- Every new function gets tests. Run `ruff check`, `mypy src`, and `pytest` before saying a task is done.
- Tests run fully offline. No real API calls, no secrets, no network.
- One logical change per commit. Do not commit .env or keys.
- Ask before adding dependencies. Keep them minimal.
- Public functions need type hints and short docstrings.
- Update docs/ when behavior changes.
- Do not implement anything beyond the task I name.
