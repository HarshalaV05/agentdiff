"""Command line interface for AgentDiff."""

import typer

from agentdiff import __version__

app = typer.Typer(no_args_is_help=True)


def version_callback(value: bool) -> None:
    """Print the installed version and exit when requested."""
    if value:
        typer.echo(f"agentdiff {__version__}")
        raise typer.Exit()


@app.callback()
def callback(
    version: bool = typer.Option(
        False,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show the installed version and exit.",
    ),
) -> None:
    """Show AgentDiff command help."""
