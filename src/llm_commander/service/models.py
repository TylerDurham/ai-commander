"""Default model config logic (per-provider)."""

from __future__ import annotations

from typing import Any


def get_provider_default_model(provider: dict[str, Any]) -> str | None:
    """Return a provider's default model, if set."""
    model = provider.get("default_model")
    if model is None or model == "":
        return None
    if not isinstance(model, str):
        raise ValueError("Provider 'default_model' must be a string or null")
    return model
