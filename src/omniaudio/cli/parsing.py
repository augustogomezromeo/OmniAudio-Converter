"""Parse human-friendly CLI values such as ``192k`` or ``44.1kHz``."""

import re

import typer

_BITRATE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(k|kb|kbps|kbit/s|m|mbps)?\s*$", re.IGNORECASE)
_SAMPLE_RATE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(hz|k|khz)?\s*$", re.IGNORECASE)


def parse_bitrate(value: str) -> int:
    """``192k``, ``192``, ``192kbps`` -> 192 (kbps); ``0.32M`` -> 320."""
    match = _BITRATE.match(value)
    if not match:
        raise typer.BadParameter(f"{value!r} is not a bitrate. Examples: 128k, 192, 320kbps.")
    number = float(match.group(1))
    unit = (match.group(2) or "k").lower()
    kbps = number * 1000 if unit.startswith("m") else number
    if kbps <= 0 or kbps != int(kbps):
        raise typer.BadParameter(f"{value!r} must be a whole number of kbps.")
    return int(kbps)


def parse_sample_rate(value: str) -> int:
    """``44100``, ``44.1k``, ``48kHz`` -> Hz."""
    match = _SAMPLE_RATE.match(value)
    if not match:
        raise typer.BadParameter(
            f"{value!r} is not a sample rate. Examples: 44100, 48000, 44.1k, 48kHz."
        )
    number = float(match.group(1))
    unit = (match.group(2) or "hz").lower()
    hz = round(number * 1000) if unit.startswith("k") else number
    if hz <= 0 or hz != int(hz):
        raise typer.BadParameter(f"{value!r} must be a whole number of Hz.")
    return int(hz)


def looks_like_url(value: str) -> bool:
    return bool(re.match(r"^[a-z][a-z0-9+.-]*://", value, re.IGNORECASE))
