from pathlib import Path

import pytest

from omniaudio.core.errors import InvalidOptionsError
from omniaudio.core.models import ConversionOptions, ConversionRequest, Mode
from omniaudio.core.planner import plan_conversion
from tests.factories import fake_info


def _request(tmp_path: Path, **options: object) -> ConversionRequest:
    source = tmp_path / "input.m4a"
    source.write_bytes(b"")
    return ConversionRequest(
        input_path=source,
        options=ConversionOptions(**options),  # type: ignore[arg-type]
        output_dir=tmp_path / "out",
    )


def test_matching_codec_is_copied(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="m4b"), fake_info("aac"))
    assert plan.mode is Mode.COPY
    assert plan.encoder is None
    assert plan.output_path == tmp_path / "out" / "input.m4b"
    assert "without re-encoding" in plan.reason


def test_no_copy_forces_encoding(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="m4b", allow_copy=False), fake_info("aac"))
    assert plan.mode is Mode.ENCODE
    assert plan.bitrate_kbps == 128  # m4b default


def test_explicit_bitrate_forces_encoding(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="m4a", bitrate_kbps=96), fake_info("aac"))
    assert plan.mode is Mode.ENCODE
    assert plan.bitrate_kbps == 96
    assert "96 kbps" in plan.reason


def test_sample_rate_change_forces_encoding_and_resampling(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="m4a", sample_rate=48000), fake_info("aac"))
    assert plan.mode is Mode.ENCODE
    assert plan.resample
    assert plan.sample_rate == 48000


def test_different_codec_uses_defaults(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="mp3"), fake_info("opus", sample_rate=48000))
    assert plan.mode is Mode.ENCODE
    assert plan.encoder == "libmp3lame"
    assert plan.bitrate_kbps == 192
    assert plan.sample_rate == 48000
    assert not plan.resample


def test_opus_target_resamples_to_48k(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="opus"), fake_info("aac", sample_rate=44100))
    assert plan.sample_rate == 48000
    assert plan.resample


def test_mp3_default_bitrate_is_clamped_at_low_sample_rates(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="mp3", sample_rate=11025), fake_info("aac"))
    assert plan.bitrate_kbps == 64  # 192 is not valid for MPEG-2.5


def test_invalid_combinations_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(InvalidOptionsError, match="at 22050 Hz"):
        plan_conversion(
            _request(tmp_path, format="mp3", bitrate_kbps=320, sample_rate=22050),
            fake_info("aac"),
        )


def test_wav_bit_depth_selects_codec(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="wav", bit_depth=24), fake_info("aac"))
    assert plan.encoder == "pcm_s24le"
    assert plan.bit_depth == 24


def test_wav_copy_keeps_matching_pcm(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="wav"), fake_info("pcm_s24le", bits=24))
    assert plan.mode is Mode.COPY


def test_lossless_defaults_keep_24_bit_sources(tmp_path: Path) -> None:
    plan = plan_conversion(_request(tmp_path, format="wav"), fake_info("flac", bits=24))
    assert plan.bit_depth == 24
    plan = plan_conversion(_request(tmp_path, format="flac"), fake_info("aac"))
    assert plan.bit_depth == 16


def test_flac_explicit_bit_depth_change_forces_encoding(tmp_path: Path) -> None:
    plan = plan_conversion(
        _request(tmp_path, format="flac", bit_depth=16), fake_info("flac", bits=24)
    )
    assert plan.mode is Mode.ENCODE


def test_custom_name_is_sanitized_and_extension_not_doubled(tmp_path: Path) -> None:
    request = ConversionRequest(
        input_path=tmp_path / "input.m4a",
        options=ConversionOptions(format="mp3"),
        output_dir=tmp_path,
        output_name='My: "Song".mp3',
    )
    plan = plan_conversion(request, fake_info("aac"))
    assert plan.output_path == tmp_path / "My_ _Song_.mp3"


def test_refuses_to_overwrite_the_input(tmp_path: Path) -> None:
    request = ConversionRequest(
        input_path=tmp_path / "input.m4a", options=ConversionOptions(format="m4a")
    )
    with pytest.raises(InvalidOptionsError, match="overwrite the input"):
        plan_conversion(request, fake_info("aac"))


def test_existing_output_needs_overwrite(tmp_path: Path) -> None:
    request = _request(tmp_path, format="mp3")
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "input.mp3").write_bytes(b"old")
    with pytest.raises(InvalidOptionsError, match="already exists"):
        plan_conversion(request, fake_info("aac"))
    plan = plan_conversion(_request(tmp_path, format="mp3", overwrite=True), fake_info("aac"))
    assert plan.output_path.name == "input.mp3"
