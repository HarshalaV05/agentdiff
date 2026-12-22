"""Tests for the AgentDiff command line interface."""

from typer.testing import CliRunner

from agentdiff import __version__
from agentdiff.cli import app


def test_cli_version_option() -> None:
    """The version option prints the package version and exits cleanly."""
    runner = CliRunner()
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"agentdiff {__version__}" in result.output


def test_cli_without_arguments_prints_help() -> None:
    """Invoking the CLI without arguments prints usage help."""
    runner = CliRunner()
    result = runner.invoke(app)
    assert "Usage" in result.output
