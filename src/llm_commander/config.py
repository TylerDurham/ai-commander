"""Config file storage for LLM Commander."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import typer

CONFIG_DIR = Path.home() / ".config" / "llm-commander"
CONFIG_FILE = CONFIG_DIR / "config.json"
CONFIG_MODE = 0o600
DEFAULT_CONFIG = {"providers": [], "default_provider": None}

# A string of the form {env:MY_ENV_VAR} is replaced with the value of
# the named environment variable, either when the config is loaded or when
# passed on the command line (e.g. `p add ... -t {env:VAR}`).
_ENV_VALUE_RE = re.compile(r"^\{env:([A-Za-z_][A-Za-z0-9_]*)\}$")


def _env_var_name(value: str) -> str | None:
    """Return the variable name if value is exactly an {env:VAR} reference."""
    match = _ENV_VALUE_RE.match(value)
    return match.group(1) if match else None


def resolve_env_value(value: str, key_path: str = "value") -> str:
    """Resolve an {env:VAR} reference to the variable's value, or pass value through.

    Only strings that consist entirely of a single ``{env:VAR}`` reference
    are resolved; anything else is returned unchanged. Raises ValueError when
    a referenced environment variable is not set.
    """
    var = _env_var_name(value)
    if var is None:
        return value
    if var not in os.environ:
        raise ValueError(
            f"Value at '{key_path}' references environment variable {var}, "
            "which is not set"
        )
    return os.environ[var]


def _resolve_env_values(data: Any, key_path: str) -> Any:
    """Recursively replace {env:VAR} string values with their environment values.

    Only string values that consist entirely of a single ``{env:VAR}``
    reference are replaced; other values, including strings that merely
    contain such a reference, are left untouched. Raises ValueError when a
    referenced environment variable is not set.
    """
    if isinstance(data, dict):
        return {key: _resolve_env_values(value, f"{key_path}.{key}") for key, value in data.items()}
    if isinstance(data, list):
        return [_resolve_env_values(item, f"{key_path}[{index}]") for index, item in enumerate(data)]
    if isinstance(data, str):
        return resolve_env_value(data, key_path)
    return data


def load_config() -> dict[str, Any]:
    """Load the config file, resolving {env:VAR} values from the environment.

    Returns an empty dict if the file doesn't exist. Raises ValueError if the
    file is invalid JSON, is not a JSON object, or references an environment
    variable that is not set.
    """
    if not CONFIG_FILE.exists():
        return {}

    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {CONFIG_FILE}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Config in {CONFIG_FILE} must be a JSON object")

    return _resolve_env_values(data, "$")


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
