"""Provider config management logic."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse


def get_providers(config: dict[str, Any]) -> list[dict[str, str]]:
    """Return the configured providers."""
    providers = config.get("providers", [])
    if not isinstance(providers, list):
        raise ValueError("Config 'providers' must be a list")

    normalized: list[dict[str, str]] = []
    for provider in providers:
        if not isinstance(provider, dict):
            raise ValueError("Each provider must be a JSON object")
        normalized.append(
            {
                "name": str(provider.get("name", "")),
                "url": str(provider.get("url", "")),
                "api_token": str(provider.get("api_token", "")),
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


def add_provider(config: dict[str, Any], name: str, url: str, api_token: str) -> bool:
    """Add or update a provider. Returns True if an existing provider was updated."""
    validate_provider_fields(name, url, api_token)
    providers = get_providers(config)
    entry = {"name": name, "url": url, "api_token": api_token}

    for index, provider in enumerate(providers):
        if provider["name"] == name:
            providers[index] = entry
            config["providers"] = providers
            return True

    providers.append(entry)
    config["providers"] = providers
    return False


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
