"""Entry point of the ``omniaudio`` command."""

import io
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from omniaudio import __version__
from omniaudio.cli.parsing import looks_like_url, parse_bitrate, parse_sample_rate
from omniaudio.cli.progress import RichReporter, ok_mark
from omniaudio.core import ffmpeg_locator, pipeline
from omniaudio.core.errors import ConversionCancelledError, OmniAudioError
from omniaudio.core.events import CancelToken
from omniaudio.core.formats import FORMATS
from omniaudio.core.models import ConversionOptions, ConversionPlan, ConversionRequest, Mode

EXIT_ERROR = 1
EXIT_CANCELLED = 130

app = typer.Typer(
    name="omniaudio",
    help="Convert YouTube links or local media files to audio with full bitrate "
    "and sample-rate control.",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)
ffmpeg_app = typer.Typer(help="Inspect or install the FFmpeg build OmniAudio uses.")
app.add_typer(ffmpeg_app, name="ffmpeg")

console = Console()
err_console = Console(stderr=True)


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


def _fail(message: str, code: int = EXIT_ERROR) -> typer.Exit:
    err_console.print(f"[bold red]Error:[/] {message}", highlight=False)
    return typer.Exit(code)


def _describe(plan: ConversionPlan) -> str:
    if plan.mode is Mode.COPY:
        return "copied without re-encoding"
    parts = [plan.format.name]
    if plan.bitrate_kbps:
        parts.append(f"{plan.bitrate_kbps} kbps")
    if plan.sample_rate:
        parts.append(f"{plan.sample_rate} Hz")
    if plan.bit_depth:
        parts.append(f"{plan.bit_depth}-bit")
    return "encoded as " + ", ".join(parts)


@app.command()
def convert(
    source: Annotated[
        str, typer.Argument(help="Local audio or video file to convert.", show_default=False)
    ],
    fmt: Annotated[
        str,
        typer.Option(
            "--format",
            "-f",
            help=f"Output format: {', '.join(FORMATS)}.",
            case_sensitive=False,
        ),
    ] = "mp3",
    bitrate: Annotated[
        str | None,
        typer.Option("--bitrate", "-b", help="Bitrate for lossy formats, e.g. 128k or 320k."),
    ] = None,
    sample_rate: Annotated[
        str | None,
        typer.Option("--sample-rate", "-r", help="Sample rate, e.g. 44100, 48000 or 44.1k."),
    ] = None,
    bit_depth: Annotated[
        int | None,
        typer.Option("--bit-depth", help="Bit depth for lossless formats (flac, wav): 16 or 24."),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output", "-o", help="Output folder (default: next to the input).", file_okay=False
        ),
    ] = None,
    name: Annotated[
        str | None,
        typer.Option("--name", help="Output file name (default: the input's name)."),
    ] = None,
    no_copy: Annotated[
        bool,
        typer.Option("--no-copy", help="Always re-encode, even when copying would be possible."),
    ] = False,
    overwrite: Annotated[
        bool, typer.Option("--overwrite", "-y", help="Replace the output file if it exists.")
    ] = False,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Hide the progress bar.")] = False,
) -> None:
    """Convert a media file to audio."""
    if looks_like_url(source):
        raise _fail(
            "URL input (YouTube) is not available yet: it is planned for the next release. "
            "For now, pass a local file."
        )

    options = ConversionOptions(
        format=fmt,
        bitrate_kbps=parse_bitrate(bitrate) if bitrate else None,
        sample_rate=parse_sample_rate(sample_rate) if sample_rate else None,
        bit_depth=bit_depth,
        allow_copy=not no_copy,
        overwrite=overwrite,
    )
    request = ConversionRequest(
        input_path=Path(source).expanduser(),
        options=options,
        output_dir=output_dir,
        output_name=name,
    )

    cancel = CancelToken()
    with RichReporter(console, enabled=not quiet) as reporter:
        try:
            tools = ffmpeg_locator.locate(on_event=reporter)
            plan = pipeline.prepare(request, tools, on_event=reporter)
            if not quiet:
                console.print(f"[dim]{plan.input_path.name}: {plan.reason}[/]", highlight=False)
            result = pipeline.execute(plan, tools, on_event=reporter, cancel=cancel)
        except (KeyboardInterrupt, ConversionCancelledError):
            cancel.cancel()
            raise _fail("Cancelled. No output file was written.", EXIT_CANCELLED) from None
        except OmniAudioError as exc:
            raise _fail(str(exc)) from None

    speed = ""
    if result.duration and result.elapsed > 0:
        speed = f", {result.duration / result.elapsed:.0f}x realtime"
    console.print(
        f"[bold green]{ok_mark(console)}[/] {result.output_path} "
        f"[dim]({_describe(plan)} in {result.elapsed:.1f} s{speed})[/]",
        highlight=False,
    )


@app.command("formats")
def list_formats() -> None:
    """List the output formats and the values each one accepts."""
    table = Table(title="Output formats", title_justify="left")
    table.add_column("Format", style="bold")
    table.add_column("Description")
    table.add_column("Bitrate kbps")
    table.add_column("Default")
    table.add_column("Sample rates Hz")
    for fmt in FORMATS.values():
        if fmt.lossless:
            bitrate = "lossless"
            default = f"{'/'.join(map(str, fmt.bit_depths))}-bit"
        else:
            bounds = fmt.bitrate_bounds(44100)
            bitrate = f"{bounds[0]}–{bounds[1]}" if bounds else ""
            if fmt.bitrates_for(44100):
                bitrate += " (steps)"
            elif fmt.variable_bitrate:
                bitrate += " (VBR)"
            default = f"{fmt.default_bitrate}k"
        rates = f"{fmt.sample_rates[0]}–{fmt.sample_rates[-1]}"
        table.add_row(fmt.name, fmt.label, bitrate, default, rates)
    console.print(table)
    console.print(
        "[dim]steps: only fixed values are valid (e.g. 128, 192, 320). "
        "VBR: the bitrate is an average target.\n"
        "Without -b/-r the source sample rate is kept when the format allows it, and the "
        "audio is copied without re-encoding when the codec already matches.[/]"
    )


@ffmpeg_app.command("info")
def ffmpeg_info() -> None:
    """Show which FFmpeg is used and what it supports."""
    try:
        tools = ffmpeg_locator.locate(install=False)
    except OmniAudioError as exc:
        raise _fail(str(exc)) from None
    needed = sorted({f.encoder for f in FORMATS.values()} | {"pcm_s24le"})
    missing = [enc for enc in needed if enc not in tools.encoders]
    console.print(f"[bold]Source:[/]  {tools.source}")
    console.print(f"[bold]ffmpeg:[/]  {tools.ffmpeg}", highlight=False)
    console.print(f"[bold]ffprobe:[/] {tools.ffprobe}", highlight=False)
    console.print(f"[bold]Version:[/] {tools.version}", highlight=False)
    console.print(f"[bold]SoX resampler:[/] {'yes' if tools.has_soxr else 'no'}")
    if missing:
        console.print(f"[bold yellow]Missing encoders:[/] {', '.join(missing)}")
    else:
        console.print("[bold green]All required encoders are available.[/]")


@ffmpeg_app.command("install")
def ffmpeg_install(
    force: Annotated[
        bool, typer.Option("--force", help="Download again even if installed.")
    ] = False,
) -> None:
    """Download the managed FFmpeg build (LGPL) for this computer."""
    with RichReporter(console) as reporter:
        try:
            tools = ffmpeg_locator.install_managed(force=force, on_event=reporter)
        except OmniAudioError as exc:
            raise _fail(str(exc)) from None
    console.print(
        f"[bold green]{ok_mark(console)}[/] FFmpeg {tools.version} ready at {tools.ffmpeg.parent}"
    )


def _never_crash_on_encoding() -> None:
    """On consoles that are not UTF-8 (e.g. cp1252 on Windows with Python < 3.15),
    replace characters the console can't show instead of crashing."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")


def main() -> None:
    """Run the CLI (console-script entry point)."""
    _never_crash_on_encoding()
    app()
