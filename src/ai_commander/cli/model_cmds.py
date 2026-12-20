"""Typer commands for model listing."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ai_commander.cli.cmd_completions import complete_model, complete_provider
from ai_commander.config import CONFIG_FILE, load_config_or_exit, save_config
from ai_commander.service.client import fetch_provider_models
from ai_commander.service.models import get_default_model
from ai_commander.service.providers import (
    get_providers,
    resolve_provider,
    set_provider_default_model,
)

models_app = typer.Typer(
    help="Manage models.",
    no_args_is_help=True,
)


def _render_model_table(
    provider: dict[str, str | None], model_ids: list[str], global_default: str | None
) -> None:
    """Print a table of a provider's models, marking the effective default model."""
    effective_default = provider.get("default_model") or global_default
    table = Table(title=f"{provider['name']} models ({len(model_ids)})")
    table.add_column("Model")
    table.add_column("Default")
    for model_id in sorted(model_ids):
        is_default = "*" if model_id == effective_default else ""
        table.add_row(model_id, is_default)
    Console().print(table)


@models_app.command("list", help="List all models from the specified provider. Aliased with `ls`.")
def models_command(
    provider_name: Annotated[
        str | None,
        typer.Argument(help="Provider name. Uses the default provider if omitted.", autocompletion=complete_provider),
    ] = None,
    all: Annotated[
        bool,
        typer.Option("--all", "-a", help="List models from all configured providers."),
    ] = False,
) -> None:
    """List the models available from a provider, or from all providers with --all."""
    config = load_config_or_exit()

    if all and provider_name is not None:
        typer.echo("Error: --all cannot be combined with a provider argument", err=True)
        raise typer.Exit(code=1)

    default_model = get_default_model(config)
    providers = [resolve_provider(config, provider_name)] if not all else get_providers(config)

    console = Console()
    for provider in providers:
        if all:
            console.line()
        try:
            model_ids = fetch_provider_models(provider["url"], provider["api_token"])
        except ValueError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        if not model_ids:
            typer.echo(f"Provider '{provider['name']}' has no models available.")
            continue
        _render_model_table(provider, model_ids, default_model)


@models_app.command("default")
def models_default_command(
    model: Annotated[str, typer.Argument(help="Model ID to set as the default.", autocompletion=complete_model)],
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Provider to validate against. Uses the default provider if omitted.", autocompletion=complete_provider),
    ] = None,
) -> None:
    """Validate a model against a provider and pin it as the default model."""

    config = load_config_or_exit()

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
        set_provider_default_model(config, resolved_provider["name"], model)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    save_config(config)
    typer.echo(f"Set '{model}' as the default model for provider '{resolved_provider['name']}'")


# Command alias
models_app.command("ls", hidden=True)(models_command)


def register(app: typer.Typer) -> None:
    """Register the models sub-app and its 'm' alias on the root Typer app."""
    app.add_typer(models_app, name="models")

    # Command alias
    app.add_typer(models_app, name="m", hidden=True)
