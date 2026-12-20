"""Provider config management logic."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from ai_commander.service.models import get_default_model


def get_providers(config: dict[str, Any]) -> list[dict[str, str]]:
    """Return the configured providers."""
    providers = config.get("providers", [])
    if not isinstance(providers, list):
        raise ValueError("Config 'providers' must be a list")

    normalized: list[dict[str, str | None]] = []
    for provider in providers:
        if not isinstance(provider, dict):
            raise ValueError("Each provider must be a JSON object")
        default_model: object = provider.get("default_model")
        if default_model is not None and not isinstance(default_model, str):
            raise ValueError("Provider 'default_model' must be a string or null")
        normalized.append(
            {
                "name": str(provider.get("name", "")),
                "url": str(provider.get("url", "")),
                "api_token": str(provider.get("api_token", "")),
                "default_model": default_model,
            }
        )
    return normalized


def validate_provider_fields(name: str, url: str, api_token: str) -> None:
    """Validate provider fields, raising ValueError if invalid."""
    if not name.strip():
        raise ValueError("Provider name must not be empty")

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Provider URL must be an http:// or https:// URL")

    if not api_token.strip():
        raise ValueError("API token must not be empty")


def add_provider(
    config: dict[str, Any],
    name: str,
    url: str,
    api_token: str,
    default_model: str | None = None,
) -> bool:
    """Add or update a provider. Returns True if an existing provider was updated.

    When updating an existing provider, ``default_model`` of None preserves the
    provider's current default model.
    """
    validate_provider_fields(name, url, api_token)
    providers = get_providers(config)

    for index, provider in enumerate(providers):
        if provider["name"] == name:
            if default_model is None:
                default_model = provider["default_model"]
            entry = {"name": name, "url": url, "api_token": api_token, "default_model": default_model}
            providers[index] = entry
            config["providers"] = providers
            return True

    entry = {"name": name, "url": url, "api_token": api_token, "default_model": default_model}
    providers.append(entry)
    config["providers"] = providers
    return False


def set_provider_default_model(
    config: dict[str, Any], provider_name: str, model: str | None
) -> None:
    """Set (or clear) the default model on a provider, requiring it to exist."""
    if model is not None and not model.strip():
        raise ValueError("Model name must not be empty")
    providers = get_providers(config)
    provider = next((p for p in providers if p["name"] == provider_name), None)
    if provider is None:
        raise ValueError(f"Provider '{provider_name}' not found")
    provider["default_model"] = model
    config["providers"] = providers


def get_provider_default_model(config: dict[str, Any], provider: dict[str, str | None]) -> str | None:
    """Return the provider's default model, if set."""
    model = provider.get("default_model")
    if model is None or model == "":
        return None
    if not isinstance(model, str):
        raise ValueError("Provider 'default_model' must be a string or null")
    return model


def remove_provider(config: dict[str, Any], name: str) -> bool:
    """Remove a provider by name. Returns True if it was removed."""
    providers = get_providers(config)
    remaining = [provider for provider in providers if provider["name"] != name]
    removed = len(remaining) != len(providers)
    config["providers"] = remaining
    if removed and config.get("default_provider") == name:
        config["default_provider"] = None
    return removed


def get_default_provider(config: dict[str, Any]) -> str | None:
    """Return the configured default provider name, if any."""
    value = config.get("default_provider")
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("Config 'default_provider' must be a string or null")
    return value


def set_default_provider(config: dict[str, Any], name: str) -> None:
    """Set the default provider, requiring that it exists in config."""
    providers = get_providers(config)
    if not any(provider["name"] == name for provider in providers):
        raise ValueError(f"Provider '{name}' is not configured")
    config["default_provider"] = name


def resolve_provider(config: dict[str, Any], name: str | None = None) -> dict[str, str]:
    """Find a provider by name, falling back to the default provider."""
    providers = get_providers(config)
    provider_name = name or get_default_provider(config)
    if provider_name is None:
        raise ValueError("No provider specified and no default provider is set")

    provider = next((p for p in providers if p["name"] == provider_name), None)
    if provider is None:
        raise ValueError(f"Provider '{provider_name}' not found")
    return provider


def resolve_model(
    config: dict[str, Any], provider: dict[str, str | None], model: str | None = None
) -> str:
    """Resolve the model to use: explicit model, then the provider's default model,
    then the global default model."""
    if model:
        return model
    provider_model = get_provider_default_model(config, provider)
    if provider_model is not None:
        return provider_model
    global_model = get_default_model(config)
    if global_model is not None:
        return global_model
    raise ValueError(
        "No model specified and no default model is set for this provider or globally"
    )
