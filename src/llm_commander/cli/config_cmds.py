"""Typer commands for inspecting and editing config."""

import json
from typing import Annotated

import typer

from llm_commander.config import CONFIG_FILE, ensure_config, load_config_or_exit, save_config

config_app = typer.Typer(
    help="Manage the LLM Commander configuration.",
    no_args_is_help=True,
)


@config_app.command("show")
def config_show() -> None:
    """Show the config file location and its contents."""
    ensure_config()
    typer.echo(f"Config file: {CONFIG_FILE}")
    typer.echo(load_config_or_exit())


@config_app.command("set")
def config_set(
    key: Annotated[str, typer.Argument(help="Config key to set.")],
    value: Annotated[str, typer.Argument(help="Value to store (JSON or plain string).")],
) -> None:
    """Set a key in the config file."""
    try:
        parsed: object = json.loads(value)
    except json.JSONDecodeError:
        parsed = value

    config = load_config_or_exit()
    config[key] = parsed
    save_config(config)
    typer.echo(f"Set {key} in {CONFIG_FILE}")


def register(app: typer.Typer) -> None:
    """Register config commands on the root Typer app."""
    app.add_typer(config_app, name="config")
