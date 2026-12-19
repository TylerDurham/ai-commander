"""Typer commands for model listing."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ai_commander.config import CONFIG_FILE, load_config, save_config
from ai_commander.models.client import fetch_provider_models
from ai_commander.models.service import get_default_model, set_default_model
from ai_commander.provider.service import resolve_provider

models_app = typer.Typer(
    help="Manage models.",
    no_args_is_help=True,
)


def _load_or_exit() -> dict[str, object]:
    try:
        return load_config()
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


@models_app.command("list", help="List all models from the specified provider. Aliased with `ls`.")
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
        default_model = get_default_model(config)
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
    table.add_column("Default")
    for model_id in sorted(model_ids):
        is_default = "*" if model_id == default_model else ""
        table.add_row(model_id, is_default)
    Console().print(table)


@models_app.command("default")
def models_default(
    model: Annotated[str, typer.Argument(help="Model ID to set as the default.")],
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Provider to validate against. Uses the default provider if omitted."),
    ] = None,
) -> None:
    """Validate a model against a provider and pin it as the default model."""
    config = _load_or_exit()
    try:
        resolved_provider = resolve_provider(config, provider)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    try:
        model_ids = fetch_provider_models(resolved_provider["url"], resolved_provider["api_token"])
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if model not in model_ids:
        typer.echo(
            f"Error: model '{model}' is not available from provider '{resolved_provider['name']}'",
            err=True,
        )
        raise typer.Exit(code=1)

    try:
        set_default_model(config, model)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    save_config(config)
    typer.echo(f"Set '{model}' as the default model in {CONFIG_FILE}")


models_app.command("ls", hidden=True)(models_command)


def register(app: typer.Typer) -> None:
    """Register the models sub-app and its 'm' alias on the root Typer app."""
    app.add_typer(models_app, name="models")
    app.add_typer(models_app, name="m", hidden=True)
