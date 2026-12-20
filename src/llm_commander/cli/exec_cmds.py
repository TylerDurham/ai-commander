"""Typer command for executing prompts against OpenAI-compatible models."""

import csv
import json
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from llm_commander.cli.cmd_completions import complete_model, complete_provider
from llm_commander.cli.errors import fail, fail_on_value_error
from llm_commander.config import load_config_or_exit
from llm_commander.service.client import chat_completions_endpoint
from llm_commander.service.prompts import (
    extract_extra_params,
    extract_system_prompt,
    extract_user_prompt,
    load_prompt_file,
    load_tools_file,
)
from llm_commander.service.providers import resolve_model, resolve_provider

EXEC_TIMEOUT_SECONDS = 30


@dataclass
class StreamStats:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    chunks: int = 0
    content_chars: int = 0
    tool_calls: list[ParsedToolCall] = field(default_factory=list)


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


@dataclass
class ParsedToolCall:
    """A single tool call returned by the model."""

    id: str
    name: str
    arguments: str


def _accumulate_tool_call_deltas(
    accum: dict[tuple[int, int], dict], choice_index: int, tool_calls: object
) -> None:
    """Fold streaming tool_call deltas into the accumulator.

    OpenAI streams each tool call as a sequence of deltas: the first carries
    ``id`` and ``function.name``, later ones append ``function.arguments``
    fragments. We key by (choice index, call index) and concatenate.
    """
    if not isinstance(tool_calls, list):
        return
    for call_index, tool_call in enumerate(tool_calls):
        if not isinstance(tool_call, dict):
            continue
        key = (choice_index, call_index)
        entry = accum.setdefault(key, {"id": "", "name": "", "arguments": ""})
        if isinstance(tool_call.get("id"), str):
            entry["id"] = tool_call["id"]
        function = tool_call.get("function")
        if isinstance(function, dict):
            name = function.get("name")
            if isinstance(name, str):
                entry["name"] += name
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                entry["arguments"] += arguments


def _finalize_tool_calls(
    accum: dict[tuple[int, int], dict], stats: StreamStats
) -> None:
    """Move accumulated streaming tool calls into stats.tool_calls."""
    for (choice_index, _call_index), entry in sorted(accum.items()):
        if not entry["name"]:
            continue
        stats.tool_calls.append(
            ParsedToolCall(id=entry["id"], name=entry["name"], arguments=entry["arguments"])
        )


def _parse_tool_calls(tool_calls: object, stats: StreamStats) -> None:
    """Parse a fully-formed (non-streaming) tool_calls list into stats."""
    if not isinstance(tool_calls, list):
        return
    for tool_call in tool_calls:
        if not isinstance(tool_call, dict):
            continue
        function = tool_call.get("function")
        if not isinstance(function, dict):
            continue
        name = function.get("name")
        if not isinstance(name, str) or not name:
            continue
        stats.tool_calls.append(
            ParsedToolCall(
                id=tool_call.get("id") or "",
                name=name,
                arguments=function.get("arguments") or "",
            )
        )


def stream_prompt(
    url: str,
    api_token: str,
    model: str,
    prompt: str,
    stats: StreamStats,
    system_prompt: str | None = None,
    tools: list[dict] | None = None,
    extra_params: dict | None = None,
) -> Iterator[str]:
    """POST a streaming chat-completions payload and yield reply content chunks.

    Returns an iterator of reply content. Tool calls returned by the model are
    not yielded as content; they are accumulated in ``stats.tool_calls`` and
    rendered after the reply completes.

    ``extra_params`` is merged into the request payload as-is, allowing
    provider-specific parameters (temperature, max_tokens, reasoning_effort,
    etc.) to be set from the prompt spec file.
    """
    endpoint = chat_completions_endpoint(url)
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        payload["tools"] = tools
    if extra_params:
        payload.update(extra_params)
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

    # Accumulates streaming tool_call deltas keyed by (choice index, call index).
    tool_call_accum: dict[tuple[int, int], dict] = {}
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
                    for choice_index, choice in enumerate(choices):
                        delta = choice.get("delta") if isinstance(choice, dict) else None
                        if not isinstance(delta, dict):
                            continue
                        content = delta.get("content")
                        if isinstance(content, str) and content:
                            stats.chunks += 1
                            stats.content_chars += len(content)
                            yield content
                        _accumulate_tool_call_deltas(
                            tool_call_accum, choice_index, delta.get("tool_calls")
                        )
                elif not saw_sse:
                    raw_lines.append(line)
        except TimeoutError as exc:
            raise ValueError(f"Provider endpoint {endpoint} timed out") from exc

        _finalize_tool_calls(tool_call_accum, stats)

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
            if not isinstance(message, dict):
                raise ValueError(
                    f"Provider endpoint {endpoint} choice must contain a 'message' object"
                )
            _parse_tool_calls(message.get("tool_calls"), stats)
            content = message.get("content")
            if content is None:
                if not stats.tool_calls:
                    raise ValueError(
                        f"Provider endpoint {endpoint} choice message must contain content or tool_calls"
                    )
                return
            if not isinstance(content, str):
                raise ValueError(
                    f"Provider endpoint {endpoint} choice message content must be a string"
                )
            stats.chunks += 1
            stats.content_chars += len(content)
            yield content


def display_tool_calls(stats: StreamStats) -> None:
    """Print the tool calls the model requested, if any."""
    if not stats.tool_calls:
        return
    console = Console()
    console.line()
    panel_body = "\n\n".join(
        f"[bold]{call.name}[/bold]({call.arguments})" for call in stats.tool_calls
    )
    console.print(
        Panel(panel_body, title=f"Tool calls requested ({len(stats.tool_calls)})", expand=False)
    )


def display_stats(stats: StreamStats, elapsed: float) -> None:
    """Print a summary table of execution timing and token statistics."""
    completion_tokens = _estimate_completion_tokens(stats)
    if stats.completion_tokens is not None:
        completion_label = str(completion_tokens)
    else:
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


TIMING_CSV_HEADER = [
    "provider",
    "model",
    "Total Time",
    "Tokens per Second",
    "Completion Tokens",
    "Prompt Tokens",
    "Total Tokens",
    "Chunks",
    "Prompt",
]


def _estimate_completion_tokens(stats: StreamStats) -> int:
    """Return the completion token count, estimated from output length if absent."""
    if stats.completion_tokens is not None:
        return stats.completion_tokens
    if stats.content_chars:
        return max(1, round(stats.content_chars / 4))
    return 0


def append_timing_csv(
    path: Path,
    provider: str,
    model: str,
    elapsed: float,
    stats: StreamStats,
    prompt: str,
) -> None:
    """Append a timing row to a CSV file, creating it (with a header) if needed.

    The row captures provider, model, total time, tokens/sec, completion,
    prompt, total, and chunk counts, plus the first 100 characters of the
    prompt used. Prompt/total token fields are left blank when the provider
    did not report usage.
    """
    completion_tokens = _estimate_completion_tokens(stats)
    tokens_per_second = completion_tokens / elapsed if elapsed > 0 else 0.0
    row = [
        provider,
        model,
        f"{elapsed:.2f}",
        f"{tokens_per_second:.1f}",
        str(completion_tokens),
        "" if stats.prompt_tokens is None else str(stats.prompt_tokens),
        "" if stats.total_tokens is None else str(stats.total_tokens),
        str(stats.chunks),
        prompt[:100],
    ]

    exists = path.exists()
    if exists and path.stat().st_size == 0:
        exists = False  # an empty file gets a header, too
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, quoting=csv.QUOTE_ALL)
        if not exists:
            writer.writerow(TIMING_CSV_HEADER)
        writer.writerow(row)


def _resolve_prompts(
    prompt: str | None, file: Path | None, tools_file: Path | None
) -> tuple[str, str | None, list[dict], dict]:
    """Resolve prompts, tools, and extra params from a file and/or inline prompt.

    Returns ``(user_prompt, system_prompt, tools, extra_params)``. Raises
    ValueError with a human-readable message when the inputs are missing or
    invalid.

    Tools are loaded from ``tools_file`` when provided; otherwise the tools
    list is empty. Extra params are any prompt-spec keys other than
    ``prompt``, ``system``, ``messages``, and ``tools`` — they are passed
    through to the chat-completions request as-is.
    """
    tools: list[dict] = []
    if tools_file is not None:
        tools = load_tools_file(tools_file)

    if file is not None:
        spec = load_prompt_file(file)
        system_prompt = extract_system_prompt(spec)
        file_prompt = extract_user_prompt(spec)
        extra_params = extract_extra_params(spec)
        if prompt is not None:
            return f"{file_prompt}\n\n{prompt}", system_prompt, tools, extra_params
        return file_prompt, system_prompt, tools, extra_params

    if prompt is None:
        raise ValueError(
            "Provide a prompt argument or a prompt file with --file (-f)"
        )
    return prompt, None, tools, {}


def exec_command(
    prompt: Annotated[
        str | None,
        typer.Argument(help="Prompt to send to the model. Omit when using --file."),
    ] = None,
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
    file: Annotated[
        Path | None,
        typer.Option(
            "--file",
            "-f",
            help="Path to a JSON prompt spec file (system/prompt). Makes the prompt argument optional.",
        ),
    ] = None,
    tools_file: Annotated[
        Path | None,
        typer.Option(
            "--tools",
            "-t",
            help="Path to a JSON file containing a tools list (array of OpenAI function-tool objects).",
        ),
    ] = None,
    timings: Annotated[
        Path | None,
        typer.Option(
            "--timings",
            "-T",
            help="Append execution timing/token stats to this CSV file (created if missing).",
        ),
    ] = None,
) -> None:
    """Execute a prompt against an OpenAI-compatible model and print the reply."""
    if prompt is None and file is None:
        fail("Provide a prompt argument or a prompt file with --file (-f)")

    config = load_config_or_exit()
    try:
        resolved_provider = resolve_provider(config, provider)
        model_name = resolve_model(resolved_provider, model)
        user_prompt, system_prompt, tools, extra_params = _resolve_prompts(
            prompt, file, tools_file
        )
    except ValueError as exc:
        fail_on_value_error(exc)

    stats, elapsed, _reply_text = _stream_reply(
        resolved_provider,
        model_name,
        user_prompt,
        system_prompt=system_prompt,
        tools=tools,
        extra_params=extra_params,
    )
    display_tool_calls(stats)
    display_stats(stats, elapsed)

    if timings is not None:
        try:
            append_timing_csv(
                timings, resolved_provider["name"], model_name, elapsed, stats, user_prompt
            )
            typer.echo(f"Timing stats appended to {timings}")
        except OSError as exc:
            fail(f"Could not write timing stats to {timings}: {exc}")


def _stream_reply(
    provider: dict,
    model: str,
    prompt: str,
    system_prompt: str | None = None,
    tools: list[dict] | None = None,
    extra_params: dict | None = None,
) -> tuple[StreamStats, float, str]:
    """Stream a chat reply to the terminal, returning (stats, elapsed, text).

    Shows a spinner until the first chunk, then prints content chunks as they
    arrive. The full reply text is also returned so callers can persist it.
    Raises ValueError on provider or stream errors.
    """
    console = Console()
    status = console.status("Waiting for model response...", spinner="dots")
    status.start()
    stopped = False
    printed = False
    stats = StreamStats()
    start_time = time.perf_counter()
    pieces: list[str] = []
    try:
        for chunk in stream_prompt(
            provider["url"],
            provider["api_token"],
            model,
            prompt,
            stats,
            system_prompt=system_prompt,
            tools=tools,
            extra_params=extra_params,
        ):
            if not stopped:
                status.stop()
                stopped = True
            typer.echo(chunk, nl=False)
            pieces.append(chunk)
            printed = True
    except ValueError as exc:
        if not stopped:
            status.stop()
            stopped = True
        if printed:
            typer.echo()
        fail_on_value_error(exc)
    finally:
        if not stopped:
            status.stop()
    elapsed = time.perf_counter() - start_time
    if printed:
        typer.echo()
    return stats, elapsed, "".join(pieces)


def register(app: typer.Typer) -> None:
    """Register the exec command on the root Typer app."""
    app.command("exec")(exec_command)
