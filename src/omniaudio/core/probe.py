"""Read what is inside a media file with ffprobe."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from omniaudio.core._process import run_capture
from omniaudio.core.errors import ProbeError
from omniaudio.core.ffmpeg_locator import FFmpegTools


@dataclass(frozen=True, slots=True)
class AudioStream:
    index: int
    codec: str
    sample_rate: int | None
    channels: int | None
    bit_rate: int | None  # bits per second
    sample_fmt: str | None
    bits_per_raw_sample: int | None


@dataclass(frozen=True, slots=True)
class Chapter:
    start: float  # seconds
    end: float
    title: str | None


@dataclass(frozen=True, slots=True)
class MediaInfo:
    path: Path
    container: str
    duration: float | None  # seconds
    audio: AudioStream  # the stream that will be converted (the first audio stream)
    has_video: bool
    tags: dict[str, str] = field(default_factory=dict)
    chapters: tuple[Chapter, ...] = ()


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_ffprobe_json(path: Path, raw: str) -> MediaInfo:
    """Turn ``ffprobe -print_format json`` output into a :class:`MediaInfo`."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProbeError(f"ffprobe returned invalid JSON for {path}: {exc}") from exc

    streams: list[dict[str, Any]] = data.get("streams") or []
    fmt: dict[str, Any] = data.get("format") or {}

    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if not audio_streams:
        raise ProbeError(f"{path} has no audio stream.")
    first = audio_streams[0]
    audio = AudioStream(
        index=_int(first.get("index")) or 0,
        codec=str(first.get("codec_name") or "unknown"),
        sample_rate=_int(first.get("sample_rate")),
        channels=_int(first.get("channels")),
        bit_rate=_int(first.get("bit_rate")) or _int(fmt.get("bit_rate")),
        sample_fmt=first.get("sample_fmt"),
        bits_per_raw_sample=_int(first.get("bits_per_raw_sample")),
    )

    # Cover art shows up as a video stream with the attached_pic disposition: not "video".
    has_video = any(
        s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")
        for s in streams
    )

    duration = _float(fmt.get("duration")) or _float(first.get("duration"))
    tags = {str(k).lower(): str(v) for k, v in (fmt.get("tags") or {}).items()}
    chapters = tuple(
        Chapter(
            start=_float(ch.get("start_time")) or 0.0,
            end=_float(ch.get("end_time")) or 0.0,
            title=(ch.get("tags") or {}).get("title"),
        )
        for ch in data.get("chapters") or []
    )
    return MediaInfo(
        path=path,
        container=str(fmt.get("format_name") or "unknown"),
        duration=duration,
        audio=audio,
        has_video=has_video,
        tags=tags,
        chapters=chapters,
    )


def probe(tools: FFmpegTools, path: Path) -> MediaInfo:
    """Inspect ``path`` and describe its first audio stream."""
    if not path.is_file():
        raise ProbeError(f"File not found: {path}")
    result = run_capture(
        [
            tools.ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            "-show_chapters",
            "-i",
            path,
        ],
        timeout=120,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit code {result.returncode}"
        raise ProbeError(f"Could not read {path}: {detail}")
    return parse_ffprobe_json(path, result.stdout)
