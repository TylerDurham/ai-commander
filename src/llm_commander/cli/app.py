"""Root Typer app assembly for LLM Commander."""

from typing import Annotated

import typer

from llm_commander.cli.analyze_cmds import register as register_analyze
from llm_commander.cli.config_cmds import register as register_config
from llm_commander.cli.exec_cmds import register as register_exec
from llm_commander.cli.model_cmds import register as register_models
from llm_commander.cli.provider_cmds import register as register_provider

__version__ = "0.1.0"

app = typer.Typer(
    name="llm-commander",
    help="LLM Commander CLI.",
    no_args_is_help=True,
    invoke_without_command=True,
    rich_markup_mode="rich",
)


@app.callback()
def callback(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-v",
            help="Show the version and exit.",
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Global options for LLM Commander."""
    if version:
        typer.echo(f"llm-commander {__version__}")
        raise typer.Exit()


register_analyze(app)
register_config(app)
register_exec(app)
register_provider(app)
register_models(app)


def main() -> None:
    app()
