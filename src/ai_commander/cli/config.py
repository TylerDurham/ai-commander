"""Typer commands for inspecting and editing config."""

import json
from typing import Annotated

import typer

from ai_commander.config import CONFIG_FILE, ensure_config, load_config, save_config

config_app = typer.Typer(
    help="Manage the AI Commander configuration.",
    no_args_is_help=True,
)


def _load_or_exit() -> dict[str, object]:
    try:
        return load_config()
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


@config_app.command("show")
def config_show() -> None:
    """Show the config file location and its contents."""
    ensure_config()
    typer.echo(f"Config file: {CONFIG_FILE}")
    typer.echo(_load_or_exit())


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

    config = _load_or_exit()
    config[key] = parsed
    save_config(config)
    typer.echo(f"Set {key} in {CONFIG_FILE}")


def register(app: typer.Typer) -> None:
    """Register config commands on the root Typer app."""
    app.add_typer(config_app, name="config")
