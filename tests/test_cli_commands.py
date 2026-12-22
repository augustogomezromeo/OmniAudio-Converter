import os
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from omniaudio.cli.app import EXIT_ERROR, app
from omniaudio.core.ffmpeg_locator import FFmpegTools
from tests.conftest import MakeSource

runner = CliRunner()


def _flat(text: str) -> str:
    """Rich wraps long lines; compare text with whitespace collapsed."""
    return " ".join(text.split())


def test_formats_command_lists_every_format() -> None:
    result = runner.invoke(app, ["formats"])
    assert result.exit_code == 0
    for name in ("mp3", "m4a", "m4b", "aac", "opus", "ogg", "flac", "wav"):
        assert name in result.stdout


def test_url_input_is_rejected_for_now() -> None:
    result = runner.invoke(app, ["convert", "https://www.youtube.com/watch?v=abc"])
    assert result.exit_code == EXIT_ERROR
    assert "not available yet" in _flat(result.output)


def test_bad_bitrate_is_a_usage_error() -> None:
    result = runner.invoke(app, ["convert", "song.wav", "-b", "loud"])
    assert result.exit_code == 2
    assert "not a bitrate" in _flat(result.output)


@pytest.mark.ffmpeg
def test_convert_end_to_end(tools: FFmpegTools, make_source: MakeSource, tmp_path: Path) -> None:
    source = make_source("aac", seconds=1)
    out = tmp_path / "out"
    args = ["convert", str(source), "-f", "mp3", "-b", "128k", "-o", str(out), "-q"]
    result = runner.invoke(
        app,
        args,
        env={"OMNIAUDIO_FFMPEG": str(tools.ffmpeg), "OMNIAUDIO_FFPROBE": str(tools.ffprobe)},
    )
    assert result.exit_code == 0, result.output
    assert (out / f"{source.stem}.mp3").is_file()
    assert "encoded as mp3, 128 kbps" in _flat(result.output)

    again = runner.invoke(
        app,
        args,
        env={"OMNIAUDIO_FFMPEG": str(tools.ffmpeg), "OMNIAUDIO_FFPROBE": str(tools.ffprobe)},
    )
    assert again.exit_code == EXIT_ERROR
    assert "already exists" in _flat(again.output)


@pytest.mark.ffmpeg
def test_ffmpeg_info(tools: FFmpegTools) -> None:
    env = {"OMNIAUDIO_FFMPEG": str(tools.ffmpeg), "OMNIAUDIO_FFPROBE": str(tools.ffprobe)}
    result = runner.invoke(app, ["ffmpeg", "info"], env=env)
    assert result.exit_code == 0
    assert "Source:" in _flat(result.output)


def _run_cp1252(
    *args: str, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the real CLI with a cp1252 stdout, like a legacy Windows console."""
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0", **(extra_env or {})}
    return subprocess.run(  # noqa: S603 - trusted test command
        [sys.executable, "-m", "omniaudio", *args],
        capture_output=True,
        text=True,
        encoding="cp1252",
        errors="replace",
        env=env,
        check=False,
    )


def test_formats_on_a_cp1252_console() -> None:
    result = _run_cp1252("formats")
    assert result.returncode == 0, result.stderr
    assert "mp3" in result.stdout


@pytest.mark.ffmpeg
def test_convert_on_a_cp1252_console(
    tools: FFmpegTools, make_source: MakeSource, tmp_path: Path
) -> None:
    source = make_source("aac", seconds=1)
    result = _run_cp1252(
        "convert",
        str(source),
        "-f",
        "mp3",
        "-o",
        str(tmp_path / "out"),
        extra_env={"OMNIAUDIO_FFMPEG": str(tools.ffmpeg), "OMNIAUDIO_FFPROBE": str(tools.ffprobe)},
    )
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out" / f"{source.stem}.mp3").is_file()
