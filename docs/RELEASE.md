# Release preparation

This checklist prepares a release but does not publish it.

1. Choose and document the project license; keep the package metadata and
   `LICENSE` file consistent.
2. Confirm the version in `pyproject.toml`, update `CHANGELOG.md`, and inspect
   the README quickstart and action example.
   The PyPI project is `behaviordiff`; it installs the `agentdiff` command.
3. Run `ruff check`, `mypy src`, `pytest`, and `python benchmarks/run_benchmark.py`.
4. Build and inspect both distributions locally:

   ```bash
   python -m build
   python -m twine check dist/*
   ```

5. Review the wheel and source archive contents, including metadata, README,
   license, and changelog.
6. Create a version tag only after review. Publishing to an index and creating
   a public release are separate actions and are intentionally outside this
   checklist.

The repository currently has no declared license file. Do not publish a
distribution until the license choice and corresponding metadata are settled.
