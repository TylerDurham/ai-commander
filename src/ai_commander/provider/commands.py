"""Typer commands for provider management."""

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ai_commander.completions import complete_provider
from ai_commander.config import CONFIG_FILE, load_config, save_config
from ai_commander.provider.service import (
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


def _load_or_exit() -> dict[str, object]:
    try:
        return load_config()
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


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
) -> None:
    """Add a provider or update an existing one with the same name."""
    if token is None:
        token = typer.prompt("API token", hide_input=True)

    config = _load_or_exit()
    try:
        updated = add_provider(config, name, url, token)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    from ai_commander.models.client import validate_provider_endpoint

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

    save_config(config)
    action = "Updated" if updated else "Added"
    typer.echo(f"{action} provider '{name}' ({model_count} models available) in {CONFIG_FILE}")
    if default:
        typer.echo(f"Set '{name}' as the default provider.")


@provider_app.command("list", help="List all registered providers. Aliased with `ls`.")
def provider_list(
    show_tokens: Annotated[
        bool,
        typer.Option("--show-tokens", help="Show full API tokens."),
    ] = False,
) -> None:
    """List configured providers."""
    config = _load_or_exit()
    try:
        providers = get_providers(config)
        default_provider = get_default_provider(config)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if not providers:
        typer.echo("No providers configured.")
        return

    table = Table("Name", "URL", "API token", "Default")
    for provider in providers:
        token = provider["api_token"] if show_tokens else _mask_token(provider["api_token"])
        is_default = "*" if provider["name"] == default_provider else ""
        table.add_row(provider["name"], provider["url"], token, is_default)

    Console().print(table)


@provider_app.command("validate")
def provider_validate(
    name: Annotated[str, typer.Argument(help="Provider name to validate.", autocompletion=complete_provider)],
) -> None:
    """Validate a stored provider by calling its /models endpoint."""
    config = _load_or_exit()
    try:
        provider = resolve_provider(config, name)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    from ai_commander.models.client import validate_provider_endpoint

    try:
        model_count = validate_provider_endpoint(provider["url"], provider["api_token"])
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"Provider '{name}' is reachable ({model_count} models available)")


@provider_app.command("remove", help="Remove a registered provider. Aliased with `rm`.")
def provider_remove(
    name: Annotated[str, typer.Argument(help="Provider name to remove.")],
) -> None:
    """Remove a configured provider."""
    config = _load_or_exit()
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
provider_app.command("rm", hidden=True)(provider_remove)
provider_app.command("ls", hidden=True)(provider_list)


def register(app: typer.Typer) -> None:
    """Register provider commands and the 'p' alias on the root Typer app."""
    app.add_typer(provider_app, name="providers", help="Manage OpenAI-compatible providers. Aliased with `p`.")
    app.add_typer(provider_app, name="p", hidden=True)
