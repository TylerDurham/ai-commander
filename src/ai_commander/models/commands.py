"""Typer command for listing models."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ai_commander.config import load_config
from ai_commander.models.client import fetch_provider_models
from ai_commander.provider.service import resolve_provider


def _load_or_exit() -> dict[str, object]:
    try:
        return load_config()
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


def models_command(
    provider_name: Annotated[
        str | None,
        typer.Argument(help="Provider name. Uses the default provider if omitted."),
    ] = None,
) -> None:
    """List the models available from a provider."""
    config = _load_or_exit()
    try:
        provider = resolve_provider(config, provider_name)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    try:
        model_ids = fetch_provider_models(provider["url"], provider["api_token"])
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if not model_ids:
        typer.echo(f"Provider '{provider['name']}' has no models available.")
        return

    table = Table(title=f"{provider['name']} models ({len(model_ids)})")
    table.add_column("Model")
    for model_id in sorted(model_ids):
        table.add_row(model_id)
    Console().print(table)


def register(app: typer.Typer) -> None:
    """Register the models command on the root Typer app."""
    app.command("models")(models_command)
