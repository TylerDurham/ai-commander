"""Typer command for executing prompts against OpenAI-compatible models."""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlparse, urlunparse

import typer
from rich.console import Console
from rich.table import Table

from ai_commander.config import load_config
from ai_commander.models.client import fetch_provider_models
from ai_commander.models.service import get_default_model
from ai_commander.provider.service import get_providers, resolve_provider

EXEC_TIMEOUT_SECONDS = 30


@dataclass
class StreamStats:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    chunks: int = 0
    content_chars: int = 0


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


def _update_usage(stats: StreamStats, usage: object) -> None:
    if not isinstance(usage, dict):
        return
    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    total_tokens = usage.get("total_tokens")
    if isinstance(prompt_tokens, int):
        stats.prompt_tokens = prompt_tokens
    if isinstance(completion_tokens, int):
        stats.completion_tokens = completion_tokens
    if isinstance(total_tokens, int):
        stats.total_tokens = total_tokens


def stream_prompt(
    url: str, api_token: str, model: str, prompt: str, stats: StreamStats
) -> Iterator[str]:
    """POST a streaming chat-completions payload and yield reply content chunks."""
    endpoint = chat_completions_endpoint(url)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream, application/json",
        },
        method="POST",
    )

    try:
        response = urllib.request.urlopen(request, timeout=EXEC_TIMEOUT_SECONDS)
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

    with response:
        raw_lines: list[str] = []
        saw_sse = False
        try:
            for raw_line in response:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                if line.startswith("data:"):
                    saw_sse = True
                    data = line[len("data:") :].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError as exc:
                        raise ValueError(
                            f"Provider endpoint {endpoint} returned invalid SSE JSON: {data[:200]}"
                        ) from exc
                    _update_usage(stats, chunk.get("usage"))
                    choices = chunk.get("choices") if isinstance(chunk, dict) else None
                    if not isinstance(choices, list):
                        raise ValueError(
                            f"Provider endpoint {endpoint} SSE chunk must contain a 'choices' list"
                        )
                    if not choices:
                        continue
                    delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
                    content = delta.get("content") if isinstance(delta, dict) else None
                    if isinstance(content, str) and content:
                        stats.chunks += 1
                        stats.content_chars += len(content)
                        yield content
                elif not saw_sse:
                    raw_lines.append(line)
        except TimeoutError as exc:
            raise ValueError(f"Provider endpoint {endpoint} timed out") from exc

        if not saw_sse:
            body = "\n".join(raw_lines)
            try:
                response_payload = json.loads(body)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Provider endpoint {endpoint} returned invalid JSON") from exc

            choices = response_payload.get("choices") if isinstance(response_payload, dict) else None
            if not isinstance(choices, list) or not choices:
                raise ValueError(
                    f"Provider endpoint {endpoint} response must contain a non-empty 'choices' list"
                )

            _update_usage(stats, response_payload.get("usage"))
            message = choices[0].get("message") if isinstance(choices[0], dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str):
                raise ValueError(
                    f"Provider endpoint {endpoint} choice message must contain string content"
                )
            stats.chunks += 1
            stats.content_chars += len(content)
            yield content


def display_stats(stats: StreamStats, elapsed: float) -> None:
    """Print a summary table of execution timing and token statistics."""
    if stats.completion_tokens is not None:
        completion_tokens = stats.completion_tokens
        completion_label = str(completion_tokens)
    else:
        completion_tokens = max(1, round(stats.content_chars / 4)) if stats.content_chars else 0
        completion_label = f"~{completion_tokens}"

    tokens_per_second = completion_tokens / elapsed if elapsed > 0 else 0.0

    table = Table(title="Execution stats")
    table.add_column("Metric")
    table.add_column("Value")
    table.add_row("Total time", f"{elapsed:.2f} s")
    table.add_row("Tokens/sec", f"{tokens_per_second:.1f}")
    table.add_row("Completion tokens", completion_label)
    if stats.prompt_tokens is not None:
        table.add_row("Prompt tokens", str(stats.prompt_tokens))
    if stats.total_tokens is not None:
        table.add_row("Total tokens", str(stats.total_tokens))
    table.add_row("Chunks", str(stats.chunks))
    Console().print(table)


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
    status = console.status("Waiting for model response...", spinner="dots")
    status.start()
    stopped = False
    printed = False
    stats = StreamStats()
    start_time = time.perf_counter()
    try:
        for chunk in stream_prompt(
            resolved_provider["url"], resolved_provider["api_token"], model_name, prompt, stats
        ):
            if not stopped:
                status.stop()
                stopped = True
            typer.echo(chunk, nl=False)
            printed = True
    except ValueError as exc:
        if not stopped:
            status.stop()
            stopped = True
        if printed:
            typer.echo()
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        if not stopped:
            status.stop()
    elapsed = time.perf_counter() - start_time
    if printed:
        typer.echo()
    display_stats(stats, elapsed)


def register(app: typer.Typer) -> None:
    """Register the exec command on the root Typer app."""
    app.command("exec")(exec_command)
