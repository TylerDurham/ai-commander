"""Typer commands for provider management."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ai_commander.cli.cmd_completions import complete_provider
from ai_commander.config import CONFIG_FILE, load_config_or_exit, save_config
from ai_commander.service.client import fetch_provider_models, validate_provider_endpoint
from ai_commander.service.providers import (
    add_provider,
    get_default_provider,
    get_providers,
    remove_provider,
    resolve_provider,
    set_default_provider,
)

provider_app = typer.Typer(
    help="Manage OpenAI-compatible providers.",
    no_args_is_help=True,
)


def _mask_token(token: str) -> str:
    if len(token) <= 4:
        return "****"
    return f"****{token[-4:]}"


@provider_app.command("add", help="Register an OpenAI-compatible provider.")
def provider_add(
    name: Annotated[str, typer.Argument(help="Provider name.")],
    url: Annotated[str, typer.Argument(help="Provider base URL.")],
    token: Annotated[
        str | None,
        typer.Option("--token", "-t", help="API token. Prompted securely if omitted."),
    ] = None,
    default: Annotated[
        bool,
        typer.Option("--default", help="Set this provider as the default."),
    ] = False,
    model: Annotated[
        str | None,
        typer.Option("--model", "-m", help="Set this model as the provider's default model."),
    ] = None,
) -> None:
    """Add a provider or update an existing one with the same name."""
    if token is None:
        token = typer.prompt("API token", hide_input=True)

    config = load_config_or_exit()
    try:
        updated = add_provider(config, name, url, token, default_model=model)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    try:
        model_count = validate_provider_endpoint(url, token)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if default:
        try:
            set_default_provider(config, name)
        except ValueError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=1) from exc

    if model is not None:
        try:
            model_ids = fetch_provider_models(url, token)
            if model not in model_ids:
                raise ValueError(f"model '{model}' is not available from this provider")
        except ValueError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(code=1) from exc

    save_config(config)
    action = "Updated" if updated else "Added"
    typer.echo(f"{action} provider '{name}' ({model_count} models available) in {CONFIG_FILE}")
    if default:
        typer.echo(f"Set '{name}' as the default provider.")
    if model is not None:
        typer.echo(f"Set '{model}' as the default model for provider '{name}'.")


@provider_app.command("list", help="List all registered providers. Aliased with `ls`.")
def provider_list(
    show_tokens: Annotated[
        bool,
        typer.Option("--show-tokens", help="Show full API tokens."),
    ] = False,
) -> None:
    """List configured providers."""
    config = load_config_or_exit()
    try:
        providers = get_providers(config)
        default_provider = get_default_provider(config)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if not providers:
        typer.echo("No providers configured.")
        return

    table = Table("Name", "URL", "API token", "Default model", "Default")
    for provider in providers:
        token = provider["api_token"] if show_tokens else _mask_token(provider["api_token"])
        is_default = "*" if provider["name"] == default_provider else ""
        default_model = provider.get("default_model") or ""
        table.add_row(provider["name"], provider["url"], token, default_model, is_default)

    Console().print(table)


@provider_app.command("validate")
def provider_validate(
    name: Annotated[str, typer.Argument(help="Provider name to validate.", autocompletion=complete_provider)],
) -> None:
    """Validate a stored provider by calling its /models endpoint."""
    config = load_config_or_exit()
    try:
        provider = resolve_provider(config, name)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    try:
        model_count = validate_provider_endpoint(provider["url"], provider["api_token"])
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"Provider '{name}' is reachable ({model_count} models available)")


@provider_app.command("remove", help="Remove a registered provider. Aliased with `rm`.")
def provider_remove_command(
    name: Annotated[str, typer.Argument(help="Provider name to remove.", autocompletion=complete_provider)],
) -> None:
    """Remove a configured provider."""
    config = load_config_or_exit()
    try:
        was_default = get_default_provider(config) == name
        removed = remove_provider(config, name)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if not removed:
        typer.echo(f"Error: provider '{name}' not found", err=True)
        raise typer.Exit(code=1)

    save_config(config)
    typer.echo(f"Removed provider '{name}' from {CONFIG_FILE}")
    if was_default:
        typer.echo(f"Cleared default provider '{name}'.")


# Aliased/shortcut subcommands. Don't show in help.
provider_app.command("rm", hidden=True)(provider_remove_command)
provider_app.command("ls", hidden=True)(provider_list)


def register(app: typer.Typer) -> None:
    """Register provider commands and the 'p' alias on the root Typer app."""
    app.add_typer(provider_app, name="providers", help="Manage OpenAI-compatible providers. Aliased with `p`.")
    app.add_typer(provider_app, name="p", hidden=True)
