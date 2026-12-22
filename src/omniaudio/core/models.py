"""Plain data passed between the interfaces and the pipeline."""

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from omniaudio.core.formats import AudioFormat
from omniaudio.core.probe import MediaInfo


@dataclass(frozen=True, slots=True)
class ConversionOptions:
    """What the user asked for. ``None`` means "pick a sensible value"."""

    format: str = "mp3"
    bitrate_kbps: int | None = None
    sample_rate: int | None = None
    bit_depth: int | None = None
    allow_copy: bool = True  # copy the audio without re-encoding when possible
    overwrite: bool = False


@dataclass(frozen=True, slots=True)
class ConversionRequest:
    input_path: Path
    options: ConversionOptions = field(default_factory=ConversionOptions)
    output_dir: Path | None = None  # default: next to the input
    output_name: str | None = None  # default: the input's name


class Mode(StrEnum):
    COPY = "copy"  # stream copy: no quality loss, very fast
    ENCODE = "encode"


@dataclass(frozen=True, slots=True)
class ConversionPlan:
    """Exactly what will be done, decided before FFmpeg runs."""

    input_path: Path
    output_path: Path
    format: AudioFormat
    mode: Mode
    source: MediaInfo
    reason: str
    encoder: str | None = None  # None in copy mode
    bitrate_kbps: int | None = None
    sample_rate: int | None = None
    bit_depth: int | None = None
    resample: bool = False  # sample rate differs from the source


@dataclass(frozen=True, slots=True)
class ConversionResult:
    output_path: Path
    mode: Mode
    duration: float | None  # seconds of audio
    elapsed: float  # wall-clock seconds
