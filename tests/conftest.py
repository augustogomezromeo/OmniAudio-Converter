"""Shared fixtures.

Tests marked ``ffmpeg`` need a real FFmpeg. They are skipped when none is found,
unless ``OMNIAUDIO_REQUIRE_FFMPEG=1`` (set in CI), which turns the skip into a failure.
"""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from omniaudio.core.errors import FFmpegNotFoundError
from omniaudio.core.ffmpeg_locator import FFmpegTools, locate

MakeSource = Callable[..., Path]


@pytest.fixture(scope="session")
def tools() -> FFmpegTools:
    try:
        return locate(install=False)
    except FFmpegNotFoundError as exc:
        if os.environ.get("OMNIAUDIO_REQUIRE_FFMPEG") == "1":
            pytest.fail(f"FFmpeg is required but missing: {exc}")
        pytest.skip("FFmpeg not available (run `omniaudio ffmpeg install`)")


@pytest.fixture
def make_source(tools: FFmpegTools, tmp_path: Path) -> MakeSource:
    """Generate a stereo test tone with FFmpeg: ``make_source("aac", seconds=3)``."""

    def _make(
        codec: str = "aac",
        *,
        seconds: float = 3,
        sample_rate: int = 44100,
        name: str | None = None,
        extension: str = ".m4a",
        extra_inputs: tuple[str, ...] = (),
        extra: tuple[str, ...] = (),
    ) -> Path:
        out = tmp_path / (name or f"source-{codec}-{sample_rate}{extension}")
        subprocess.run(  # noqa: S603 - trusted test command
            [
                str(tools.ffmpeg),
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=440:sample_rate={sample_rate}:duration={seconds}",
                *extra_inputs,
                "-ac",
                "2",
                "-c:a",
                codec,
                "-metadata",
                "title=Test Tone",
                "-metadata",
                "artist=OmniAudio",
                *extra,
                str(out),
            ],
            check=True,
        )
        return out

    return _make
