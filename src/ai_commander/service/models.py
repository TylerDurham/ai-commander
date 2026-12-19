"""Default model config logic."""

from __future__ import annotations

from typing import Any


def get_default_model(config: dict[str, Any]) -> str | None:
    """Return the configured default model name, if any."""
    value = config.get("default_model")
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("Config 'default_model' must be a string or null")
    return value


def set_default_model(config: dict[str, Any], model: str) -> None:
    """Set the default model name."""
    if not model.strip():
        raise ValueError("Model name must not be empty")
    config["default_model"] = model
