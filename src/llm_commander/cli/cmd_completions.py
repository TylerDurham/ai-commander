"""Shared Typer autocompletion helpers."""

import typer

from llm_commander.config import load_config
from llm_commander.service.client import fetch_provider_models
from llm_commander.service.providers import get_providers, resolve_provider


def complete_provider(incomplete: str) -> list[tuple[str, str]]:
    """Autocomplete configured provider names with their URLs as descriptions."""
    try:
        config = load_config()
        providers = get_providers(config)
    except ValueError:
        return []
    return [
        (provider["name"], provider["url"])
        for provider in providers
        if provider["name"].startswith(incomplete)
    ]


def complete_model(ctx: typer.Context, incomplete: str) -> list[tuple[str, str]]:
    """Autocomplete model IDs from the selected provider or the default provider."""
    try:
        config = load_config()
        provider_name = ctx.params.get("provider") or None
        provider = resolve_provider(config, provider_name)
        model_ids = fetch_provider_models(provider["url"], provider["api_token"])
    except ValueError:
        return []
    return [
        (model_id, provider["name"])
        for model_id in sorted(model_ids)
        if model_id.startswith(incomplete)
    ]
