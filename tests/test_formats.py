import pytest

from omniaudio.core.errors import InvalidOptionsError
from omniaudio.core.formats import FORMATS, get_format, nearest


def test_all_documented_formats_exist() -> None:
    assert set(FORMATS) == {"mp3", "m4a", "m4b", "aac", "opus", "ogg", "flac", "wav"}


@pytest.mark.parametrize("name", ["MP3", ".mp3", "mp3"])
def test_get_format_is_lenient(name: str) -> None:
    assert get_format(name).name == "mp3"


def test_get_format_unknown_lists_choices() -> None:
    with pytest.raises(InvalidOptionsError, match="Available formats: mp3"):
        get_format("wma")


def test_every_format_is_consistent() -> None:
    for fmt in FORMATS.values():
        assert fmt.extension.startswith(".")
        assert list(fmt.sample_rates) == sorted(fmt.sample_rates)
        if fmt.lossless:
            assert fmt.default_bitrate is None
            assert fmt.bit_depths
        else:
            assert fmt.default_bitrate is not None
            fmt.validate_bitrate(fmt.default_bitrate, 44100 if fmt.name != "opus" else 48000)


@pytest.mark.parametrize(
    ("sample_rate", "lowest", "highest"),
    [(44100, 32, 320), (48000, 32, 320), (22050, 8, 160), (11025, 8, 64)],
)
def test_mp3_bitrates_depend_on_sample_rate(sample_rate: int, lowest: int, highest: int) -> None:
    assert get_format("mp3").bitrate_bounds(sample_rate) == (lowest, highest)


def test_mp3_rejects_non_standard_bitrate_with_suggestion() -> None:
    with pytest.raises(InvalidOptionsError, match="Closest valid value: 320"):
        get_format("mp3").validate_bitrate(300, 44100)


def test_mp3_320_is_invalid_at_22khz() -> None:
    with pytest.raises(InvalidOptionsError, match="at 22050 Hz"):
        get_format("mp3").validate_bitrate(320, 22050)


def test_range_bitrate_validation() -> None:
    opus = get_format("opus")
    opus.validate_bitrate(6, 48000)
    opus.validate_bitrate(510, 48000)
    with pytest.raises(InvalidOptionsError, match="between 6 and 510"):
        opus.validate_bitrate(600, 48000)


def test_lossless_has_no_bitrate() -> None:
    with pytest.raises(InvalidOptionsError, match="lossless"):
        get_format("flac").validate_bitrate(320, 44100)


def test_sample_rate_validation_suggests_nearest() -> None:
    with pytest.raises(InvalidOptionsError, match="Closest valid value: 48000 Hz"):
        get_format("opus").validate_sample_rate(44100)


def test_bit_depth_validation() -> None:
    get_format("wav").validate_bit_depth(24)
    with pytest.raises(InvalidOptionsError, match="Valid values: 16, 24"):
        get_format("flac").validate_bit_depth(8)
    with pytest.raises(InvalidOptionsError, match="only lossless"):
        get_format("mp3").validate_bit_depth(16)


@pytest.mark.parametrize(
    ("fmt", "source", "expected"),
    [
        ("mp3", 44100, 44100),
        ("mp3", 96000, 48000),  # MP3 tops out at 48 kHz
        ("opus", 44100, 48000),  # Opus works at 48 kHz
        ("flac", 96000, 96000),
        ("m4a", None, 48000),
    ],
)
def test_pick_sample_rate(fmt: str, source: int | None, expected: int) -> None:
    assert get_format(fmt).pick_sample_rate(source) == expected


def test_nearest_prefers_higher_on_tie() -> None:
    assert nearest([100, 200], 150) == 200
    assert nearest([8000, 12000, 16000], 11025) == 12000
