"""Config file storage for AI Commander."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import typer

CONFIG_DIR = Path.home() / ".config" / "ai-commander"
CONFIG_FILE = CONFIG_DIR / "config.json"
CONFIG_MODE = 0o600
DEFAULT_CONFIG = {"providers": [], "default_provider": None, "default_model": None}


def load_config() -> dict[str, Any]:
    """Load the config file, returning an empty dict if it doesn't exist."""
    if not CONFIG_FILE.exists():
        return {}

    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {CONFIG_FILE}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Config in {CONFIG_FILE} must be a JSON object")

    return data


def load_config_or_exit() -> dict[str, object]:
    """Load the config file, exiting with an error message if it is invalid."""
    try:
        return load_config()
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


def save_config(config: dict[str, Any]) -> Path:
    """Write the config atomically with owner-only permissions."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp_file = CONFIG_FILE.with_name(CONFIG_FILE.name + ".tmp")
    tmp_file.write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.chmod(tmp_file, CONFIG_MODE)
    tmp_file.replace(CONFIG_FILE)
    return CONFIG_FILE


def ensure_config() -> Path:
    """Create the config file with default contents if it doesn't exist."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
    os.chmod(CONFIG_FILE, CONFIG_MODE)
    return CONFIG_FILE
