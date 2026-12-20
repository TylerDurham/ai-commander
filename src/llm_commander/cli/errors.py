"""Shared error reporting for the CLI layer."""

from typing import NoReturn

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
import typer

console = Console()


def fail(message: str) -> NoReturn:
    """Print an error message to stderr and exit with a non-zero code.

    Use for errors that are not raised as exceptions (e.g. invalid
    argument combinations). For caught exceptions, prefer
    :func:`fail_on_value_error` inside an ``except ValueError`` block.
    """

    console.print(Panel(Text(message, style="bold red"), title="[bold] ⚠️ error occured!"))

    raise typer.Exit(code=1)


def fail_on_value_error(exc: ValueError) -> NoReturn:
    """Print a caught ValueError to stderr and exit with a non-zero code.

    Intended for use as the entire body of an ``except ValueError`` block,
    preserving the exception context via ``raise ... from exc``.
    """

    console.print(Panel(Text(f"{exc}", style="bold red"), title="[bold] ⚠️ error occured!"))
    raise typer.Exit(code=1) from exc
