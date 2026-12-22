"""Build the FFmpeg command for a plan and run it with progress and cancellation."""

import contextlib
import subprocess
import threading
import time
from collections import deque
from collections.abc import Iterable
from pathlib import Path

from omniaudio.core._process import as_args, creation_flags
from omniaudio.core.errors import ConversionCancelledError, TranscodeError
from omniaudio.core.events import CancelToken, EventCallback, ProgressEvent, Stage
from omniaudio.core.ffmpeg_locator import FFmpegTools
from omniaudio.core.models import ConversionPlan, Mode

_STDERR_LINES_KEPT = 40
_CANCEL_POLL_SECONDS = 0.1


def build_command(tools: FFmpegTools, plan: ConversionPlan, output: Path) -> list[str]:
    """The full FFmpeg argument list that writes ``plan`` to ``output``."""
    fmt = plan.format
    args: list[str | Path] = [
        tools.ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-nostats",
        "-progress",
        "pipe:1",
        "-i",
        plan.input_path,
        "-map",
        f"0:{plan.source.audio.index}",
        "-map_metadata",
        "0",
    ]

    if plan.mode is Mode.COPY:
        args += ["-c:a", "copy"]
    else:
        assert plan.encoder is not None  # noqa: S101 - guaranteed by the planner
        args += ["-c:a", plan.encoder]
        if plan.bitrate_kbps is not None:
            args += ["-b:a", f"{plan.bitrate_kbps}k"]
        if plan.resample and tools.has_soxr:
            args += ["-af", "aresample=resampler=soxr"]
        if plan.sample_rate is not None:
            args += ["-ar", str(plan.sample_rate)]
        if fmt.name == "flac" and plan.bit_depth is not None:
            args += ["-sample_fmt", "s16" if plan.bit_depth == 16 else "s32"]
            args += ["-bits_per_raw_sample", str(plan.bit_depth)]

    if fmt.name == "mp3":
        args += ["-id3v2_version", "3"]  # ID3v2.3: best compatibility (Windows, car stereos)

    args += ["-f", fmt.muxer, "-y", output]
    return as_args(args)


def parse_progress(lines: Iterable[str]) -> Iterable[tuple[float | None, float | None, bool]]:
    """Turn ``-progress`` key=value lines into ``(seconds, speed, finished)`` updates.

    FFmpeg prints a block of keys and ends each block with ``progress=continue``
    (or ``progress=end`` for the last one).
    """
    seconds: float | None = None
    speed: float | None = None
    for raw in lines:
        key, _, value = raw.strip().partition("=")
        if key in ("out_time_us", "out_time_ms"):  # both are microseconds
            with contextlib.suppress(ValueError):
                seconds = max(int(value), 0) / 1_000_000
        elif key == "speed":
            try:
                speed = float(value.rstrip("x"))
            except ValueError:
                speed = None
        elif key == "progress":
            yield seconds, speed, value == "end"


def run_ffmpeg(
    command: list[str],
    *,
    total_seconds: float | None,
    on_event: EventCallback,
    cancel: CancelToken,
) -> None:
    """Run FFmpeg, reporting progress, until it finishes, fails or is cancelled."""
    process = subprocess.Popen(  # noqa: S603 - argument list built by build_command
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creation_flags(),
    )
    assert process.stdout is not None  # noqa: S101 - set by stdout=PIPE
    assert process.stderr is not None  # noqa: S101 - set by stderr=PIPE
    stderr_tail: deque[str] = deque(maxlen=_STDERR_LINES_KEPT)

    def drain_stderr() -> None:
        assert process.stderr is not None  # noqa: S101
        for line in process.stderr:
            stderr_tail.append(line.rstrip())

    def watch_cancel() -> None:
        while process.poll() is None:
            if cancel.cancelled:
                process.terminate()
                return
            time.sleep(_CANCEL_POLL_SECONDS)

    threads = [
        threading.Thread(target=drain_stderr, daemon=True),
        threading.Thread(target=watch_cancel, daemon=True),
    ]
    for thread in threads:
        thread.start()

    try:
        for seconds, speed, _finished in parse_progress(process.stdout):
            on_event(
                ProgressEvent(
                    Stage.CONVERTING,
                    completed=seconds or 0.0,
                    total=total_seconds,
                    speed=speed,
                )
            )
        process.wait()
    except BaseException:
        # Includes KeyboardInterrupt: never leave FFmpeg running behind us.
        process.kill()
        process.wait()
        raise
    finally:
        for thread in threads:
            thread.join(timeout=5)

    if cancel.cancelled:
        raise ConversionCancelledError("The conversion was cancelled.")
    if process.returncode != 0:
        detail = "\n".join(stderr_tail) or f"exit code {process.returncode}"
        raise TranscodeError(f"FFmpeg failed (exit code {process.returncode}):\n{detail}")
