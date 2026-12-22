import pytest
import typer

from omniaudio.cli.parsing import looks_like_url, parse_bitrate, parse_sample_rate
from omniaudio.core.paths import MAX_NAME_LENGTH, sanitize_filename


@pytest.mark.parametrize(
    ("value", "kbps"),
    [("192k", 192), ("192", 192), ("320kbps", 320), ("128 K", 128), ("0.32M", 320)],
)
def test_parse_bitrate(value: str, kbps: int) -> None:
    assert parse_bitrate(value) == kbps


@pytest.mark.parametrize("value", ["fast", "-128k", "128.5k", "0", ""])
def test_parse_bitrate_rejects(value: str) -> None:
    with pytest.raises(typer.BadParameter):
        parse_bitrate(value)


@pytest.mark.parametrize(
    ("value", "hz"),
    [("44100", 44100), ("44.1k", 44100), ("48kHz", 48000), ("22.05 khz", 22050), ("8000Hz", 8000)],
)
def test_parse_sample_rate(value: str, hz: int) -> None:
    assert parse_sample_rate(value) == hz


@pytest.mark.parametrize("value", ["cd", "44100.5", "0"])
def test_parse_sample_rate_rejects(value: str) -> None:
    with pytest.raises(typer.BadParameter):
        parse_sample_rate(value)


def test_looks_like_url() -> None:
    assert looks_like_url("https://www.youtube.com/watch?v=x")
    assert looks_like_url("HTTP://example.com")
    assert not looks_like_url("C:\\music\\song.mp3")
    assert not looks_like_url("./song.mp3")


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ('AC/DC: "Back in Black"?', "AC_DC_ _Back in Black__"),
        ("  spaced   out  ", "spaced out"),
        ("trailing dots...", "trailing dots"),
        ("CON", "_CON"),
        ("nul.txt", "_nul.txt"),
        ("", "audio"),
        ("...", "audio"),
        ("tab\there", "tab_here"),
    ],
)
def test_sanitize_filename(raw: str, clean: str) -> None:
    assert sanitize_filename(raw) == clean


def test_sanitize_filename_truncates() -> None:
    assert len(sanitize_filename("x" * 500)) == MAX_NAME_LENGTH
