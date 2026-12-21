"""Entry point of the ``omniaudio`` command."""

from typing import Annotated

import typer
from rich.console import Console

from omniaudio import __version__

app = typer.Typer(
    name="omniaudio",
    help="Convert YouTube links or local media files to audio with full bitrate "
    "and sample-rate control.",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)

console = Console()


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"omniaudio {__version__}")
        raise typer.Exit


@app.callback()
def root(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            help="Show the version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Convert YouTube links or local media files to audio."""


def main() -> None:
    """Run the CLI (console-script entry point)."""
    app()
