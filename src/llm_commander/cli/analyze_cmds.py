"""Typer command for analyzing exec timing CSVs with a model."""

from pathlib import Path
from typing import Annotated

import typer

from llm_commander.cli.cmd_completions import complete_model, complete_provider
from llm_commander.cli.errors import fail, fail_on_value_error
from llm_commander.cli.exec_cmds import _stream_reply
from llm_commander.config import load_config_or_exit
from llm_commander.service.providers import resolve_model, resolve_provider

DEFAULT_ANALYZE_PROMPT = (
    "You are an AI performance analyst. Below is a CSV log of execution timings "
    "and token statistics captured from one or more runs of an LLM CLI. "
    "Perform a basic analysis of the data: summarize overall speed and token "
    "usage, compare runs against each other (total time, tokens/sec, completion/"
    "prompt/total tokens, chunk count), and flag anything that looks anomalous "
    "(outliers, very slow or very fast runs, large prompt-to-completion ratios, "
    "missing usage data). Then provide concise, actionable insights and "
    "recommendations. Be specific and reference the numbers."
)


def _build_analyze_prompt(analysis_prompt: str, csv_content: str) -> str:
    """Combine the analysis prompt with the CSV contents for the model."""
    return f"{analysis_prompt}\n\nTimings data (CSV):\n{csv_content}"


def _resolve_output_path(output: Path | None, timings_file: Path) -> Path | None:
    """Return the markdown output path.

    When ``output`` is given, use it verbatim. Otherwise derive a markdown
    filename from the timings file's stem (e.g. ``timings.csv`` →
    ``timings.md``) in the same directory.
    """
    if output is not None:
        return output
    return timings_file.with_suffix(".md")


def analyze_command(
    timings_file: Annotated[
        Path,
        typer.Argument(help="Path to the timings CSV file produced by `exec -T`."),
    ],
    prompt: Annotated[
        str | None,
        typer.Argument(help="Analysis prompt to send with the CSV. Uses a default if omitted."),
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
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            help="Write the analysis to this markdown file. Defaults to the "
            "timings file's name with a .md extension in the same directory.",
        ),
    ] = None,
) -> None:
    """Send a timings CSV to a model for analysis and print its reply."""
    config = load_config_or_exit()
    try:
        resolved_provider = resolve_provider(config, provider)
        model_name = resolve_model(resolved_provider, model)
        csv_content = timings_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        fail(f"Timings file not found: {timings_file}")
    except OSError as exc:
        fail(f"Could not read timings file {timings_file}: {exc}")
    except ValueError as exc:
        fail_on_value_error(exc)

    analysis_prompt = prompt if prompt is not None else DEFAULT_ANALYZE_PROMPT
    user_prompt = _build_analyze_prompt(analysis_prompt, csv_content)

    _stats, _elapsed, reply_text = _stream_reply(resolved_provider, model_name, user_prompt)

    output_path = _resolve_output_path(output, timings_file)
    if output_path is not None:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(reply_text + "\n", encoding="utf-8")
            typer.echo(f"Analysis written to {output_path}")
        except OSError as exc:
            fail(f"Could not write analysis to {output_path}: {exc}")


def register(app: typer.Typer) -> None:
    """Register the analyze command on the root Typer app."""
    app.command("analyze")(analyze_command)
