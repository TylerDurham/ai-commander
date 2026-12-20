"""Loading of exec prompt spec files (JSON)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_prompt_file(path: Path) -> dict[str, Any]:
    """Read and parse a JSON prompt spec file.

    Returns the parsed object. Raises ValueError with a human-readable
    message when the file is missing, unreadable, or not valid JSON.
    """
    if not path.exists():
        raise ValueError(f"Prompt file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Prompt path is not a file: {path}")

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Could not read prompt file {path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Prompt file {path} is not valid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Prompt file {path} must contain a JSON object")
    return data


def validate_tools(tools: list[Any]) -> list[dict[str, Any]]:
    """Validate a tools list for the OpenAI function-tool shape.

    Each tool must be ``{"type": "function", "function": {"name", ...}}``.
    Raises ValueError when a tool entry is malformed. Returns the validated
    list unchanged on success.
    """
    for tool in tools:
        if not isinstance(tool, dict):
            raise ValueError("Each tool must be a JSON object")
        function = tool.get("function")
        if not isinstance(function, dict) or not isinstance(function.get("name"), str):
            raise ValueError(
                "Each tool must have a 'function' object with a string 'name'"
            )
    return tools


def load_tools_file(path: Path) -> list[dict[str, Any]]:
    """Read and parse a standalone tools JSON file.

    The file must contain a JSON array of OpenAI function-tool objects.
    Returns the validated tools list. Raises ValueError when the file is
    missing, unreadable, not valid JSON, or not an array.
    """
    if not path.exists():
        raise ValueError(f"Tools file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Tools path is not a file: {path}")

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Could not read tools file {path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Tools file {path} is not valid JSON: {exc}") from exc

    if not isinstance(data, list):
        raise ValueError(f"Tools file {path} must contain a JSON array")
    if not data:
        raise ValueError(f"Tools file {path} must contain a non-empty array")
    return validate_tools(data)


def extract_extra_params(data: dict[str, Any]) -> dict[str, Any]:
    """Return any prompt-spec keys that are not handled by the CLI.

    These are passed through to the chat-completions request payload as-is,
    so you can set ``temperature``, ``max_tokens``, ``top_p``,
    ``reasoning_effort``, or any other provider-specific parameter without
    code changes.
    """
    reserved = {"prompt", "system", "messages", "tools"}
    return {key: value for key, value in data.items() if key not in reserved}


def extract_system_prompt(data: dict[str, Any]) -> str | None:
    """Return the system prompt from a parsed prompt spec, if present."""
    value = data.get("system")
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Prompt spec 'system' must be a string")
    return value


def extract_user_prompt(data: dict[str, Any]) -> str:
    """Return the user prompt from a parsed prompt spec.

    Accepts either a top-level "prompt" or a "messages" list ending in a
    user message. Raises ValueError when neither is present or valid.
    """
    if "messages" in data:
        return extract_from_messages(data["messages"])

    prompt = data.get("prompt")
    if prompt is None:
        raise ValueError(
            "Prompt spec must contain a 'prompt' string or a 'messages' list"
        )
    if not isinstance(prompt, str):
        raise ValueError("Prompt spec 'prompt' must be a string")
    if not prompt.strip():
        raise ValueError("Prompt spec 'prompt' must not be empty")
    return prompt


def extract_from_messages(messages: Any) -> str:
    """Extract the user prompt from a 'messages' list in a prompt spec."""
    if not isinstance(messages, list) or not messages:
        raise ValueError("Prompt spec 'messages' must be a non-empty list")

    last_user_content: str | None = None
    for message in messages:
        if not isinstance(message, dict):
            raise ValueError("Each message in 'messages' must be a JSON object")
        role = message.get("role")
        content = message.get("content")
        if role == "user" and isinstance(content, str):
            last_user_content = content

    if last_user_content is None:
        raise ValueError("Prompt spec 'messages' must include a user message")
    if not last_user_content.strip():
        raise ValueError("User message content in 'messages' must not be empty")
    return last_user_content
