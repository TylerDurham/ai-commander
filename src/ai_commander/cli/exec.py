"""Typer command for executing prompts against OpenAI-compatible models."""

import json
import urllib.error
import urllib.request
from typing import Annotated
from urllib.parse import urlparse, urlunparse

import typer
from rich.console import Console

from ai_commander.config import load_config
from ai_commander.models.client import fetch_provider_models
from ai_commander.models.service import get_default_model
from ai_commander.provider.service import get_providers, resolve_provider

EXEC_TIMEOUT_SECONDS = 30


def _load_or_exit() -> dict[str, object]:
    try:
        return load_config()
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc


def chat_completions_endpoint(url: str) -> str:
    """Build the OpenAI-compatible POST /chat/completions URL from a provider URL."""
    parsed = urlparse(url.rstrip("/"))
    path = parsed.path.rstrip("/")

    if path.endswith("/chat/completions"):
        chat_path = path
    elif path.endswith("/models"):
        base_path = path[: -len("/models")]
        chat_path = f"{base_path or '/v1'}/chat/completions"
    elif not path:
        chat_path = "/v1/chat/completions"
    else:
        chat_path = f"{path}/chat/completions"

    return urlunparse(
        (parsed.scheme, parsed.netloc, chat_path, parsed.params, parsed.query, parsed.fragment)
    )


def complete_provider(incomplete: str) -> list[tuple[str, str]]:
    """Autocomplete configured provider names with their URLs as descriptions."""
    try:
        providers = get_providers(load_config())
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


def execute_prompt(url: str, api_token: str, model: str, prompt: str) -> str:
    """POST the prompt payload to the endpoint and return the model's reply."""
    endpoint = chat_completions_endpoint(url)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=EXEC_TIMEOUT_SECONDS) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").strip()
        message = f"Provider endpoint {endpoint} returned HTTP {exc.code}"
        if detail:
            message += f": {detail[:500]}"
        raise ValueError(message) from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"Could not reach provider endpoint {endpoint}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise ValueError(f"Provider endpoint {endpoint} timed out") from exc

    try:
        response_payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Provider endpoint {endpoint} returned invalid JSON") from exc

    choices = response_payload.get("choices") if isinstance(response_payload, dict) else None
    if not isinstance(choices, list) or not choices:
        raise ValueError(f"Provider endpoint {endpoint} response must contain a non-empty 'choices' list")

    first_choice = choices[0]
    message = first_choice.get("message") if isinstance(first_choice, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise ValueError(f"Provider endpoint {endpoint} choice message must contain string content")

    return content


def exec_command(
    prompt: Annotated[str, typer.Argument(help="Prompt to send to the model.")],
    provider: Annotated[
        str | None,
        typer.Option(
            "--provider",
            "-p",
            help="Provider name. Uses the default provider if omitted.",
            autocompletion=complete_provider,
        ),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option(
            "--model",
            "-m",
            help="Model name. Uses the default model if omitted.",
            autocompletion=complete_model,
        ),
    ] = None,
) -> None:
    """Execute a prompt against an OpenAI-compatible model and print the reply."""
    config = _load_or_exit()
    try:
        resolved_provider = resolve_provider(config, provider)
        default_model = get_default_model(config)
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    model_name = model or default_model
    if model_name is None:
        typer.echo("Error: no model specified and no default model is set", err=True)
        raise typer.Exit(code=1)

    console = Console()
    try:
        with console.status("Waiting for model response...", spinner="dots"):
            reply = execute_prompt(
                resolved_provider["url"], resolved_provider["api_token"], model_name, prompt
            )
    except ValueError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(reply)


def register(app: typer.Typer) -> None:
    """Register the exec command on the root Typer app."""
    app.command("exec")(exec_command)
