import json
from pathlib import Path

import pytest

from omniaudio.core.errors import ProbeError
from omniaudio.core.ffmpeg_locator import FFmpegTools
from omniaudio.core.formats import get_format
from omniaudio.core.models import ConversionPlan, Mode
from omniaudio.core.probe import parse_ffprobe_json
from omniaudio.core.transcode import build_command, parse_progress
from tests.factories import fake_info

FFPROBE_SAMPLE = {
    "streams": [
        {
            "index": 0,
            "codec_type": "video",
            "codec_name": "mjpeg",
            "disposition": {"attached_pic": 1},
        },
        {
            "index": 1,
            "codec_type": "audio",
            "codec_name": "aac",
            "sample_rate": "44100",
            "channels": 2,
            "bit_rate": "128000",
            "sample_fmt": "fltp",
        },
    ],
    "format": {
        "format_name": "mov,mp4,m4a,3gp,3g2,mj2",
        "duration": "54000.5",
        "bit_rate": "130000",
        "tags": {"TITLE": "Long Talk", "artist": "Someone"},
    },
    "chapters": [
        {"start_time": "0.000000", "end_time": "600.0", "tags": {"title": "Intro"}},
        {"start_time": "600.0", "end_time": "54000.5", "tags": {}},
    ],
}


def test_parse_ffprobe_json() -> None:
    info = parse_ffprobe_json(Path("talk.m4a"), json.dumps(FFPROBE_SAMPLE))
    assert info.duration == pytest.approx(54000.5)
    assert info.audio.index == 1
    assert info.audio.codec == "aac"
    assert info.audio.sample_rate == 44100
    assert not info.has_video  # cover art is not video
    assert info.tags == {"title": "Long Talk", "artist": "Someone"}
    assert [c.title for c in info.chapters] == ["Intro", None]


def test_parse_ffprobe_json_real_video_and_fallback_bitrate() -> None:
    data = {
        "streams": [
            {"index": 0, "codec_type": "video", "codec_name": "h264"},
            {"index": 1, "codec_type": "audio", "codec_name": "opus", "sample_rate": "48000"},
        ],
        "format": {"format_name": "matroska,webm", "bit_rate": "999"},
    }
    info = parse_ffprobe_json(Path("v.webm"), json.dumps(data))
    assert info.has_video
    assert info.audio.bit_rate == 999
    assert info.duration is None


def test_parse_ffprobe_json_without_audio() -> None:
    data = {"streams": [{"index": 0, "codec_type": "video"}], "format": {}}
    with pytest.raises(ProbeError, match="no audio stream"):
        parse_ffprobe_json(Path("silent.mp4"), json.dumps(data))


def test_parse_ffprobe_json_invalid() -> None:
    with pytest.raises(ProbeError, match="invalid JSON"):
        parse_ffprobe_json(Path("x"), "not json")


def test_parse_progress_blocks() -> None:
    lines = [
        "out_time_us=N/A",
        "speed=N/A",
        "progress=continue",
        "out_time_us=1500000",
        "speed=42.5x",
        "progress=continue",
        "out_time_ms=3000000",
        "speed=40x",
        "progress=end",
    ]
    assert list(parse_progress(lines)) == [
        (None, None, False),
        (1.5, 42.5, False),
        (3.0, 40.0, True),
    ]


def _fake_tools(*, soxr: bool) -> FFmpegTools:
    tools = FFmpegTools(ffmpeg=Path("ffmpeg"), ffprobe=Path("ffprobe"), source="system")
    tools.__dict__["has_soxr"] = soxr  # pre-fill the cached_property
    return tools


def _plan(**overrides: object) -> ConversionPlan:
    defaults: dict[str, object] = {
        "input_path": Path("in.m4a"),
        "output_path": Path("out.mp3"),
        "format": get_format("mp3"),
        "mode": Mode.ENCODE,
        "source": fake_info("aac"),
        "reason": "test",
        "encoder": "libmp3lame",
        "bitrate_kbps": 192,
        "sample_rate": 48000,
        "resample": True,
    }
    defaults.update(overrides)
    return ConversionPlan(**defaults)  # type: ignore[arg-type]


def test_build_command_encode() -> None:
    cmd = build_command(_fake_tools(soxr=True), _plan(), Path("out.mp3.part"))
    joined = " ".join(cmd)
    assert "-progress pipe:1" in joined
    assert "-map 0:0" in joined
    assert "-c:a libmp3lame -b:a 192k -af aresample=resampler=soxr -ar 48000" in joined
    assert "-id3v2_version 3" in joined
    assert cmd[-4:] == ["-f", "mp3", "-y", "out.mp3.part"]


def test_build_command_without_soxr_skips_filter() -> None:
    cmd = build_command(_fake_tools(soxr=False), _plan(), Path("o"))
    assert "aresample=resampler=soxr" not in cmd


def test_build_command_copy() -> None:
    plan = _plan(format=get_format("m4b"), mode=Mode.COPY, encoder=None, bitrate_kbps=None)
    cmd = build_command(_fake_tools(soxr=True), plan, Path("o.m4b.part"))
    assert "-c:a copy" in " ".join(cmd)
    assert "-b:a" not in cmd
    assert cmd[-4:] == ["-f", "ipod", "-y", "o.m4b.part"]


def test_build_command_flac_24_bit() -> None:
    plan = _plan(
        format=get_format("flac"),
        encoder="flac",
        bitrate_kbps=None,
        bit_depth=24,
        resample=False,
        sample_rate=44100,
    )
    joined = " ".join(build_command(_fake_tools(soxr=True), plan, Path("o")))
    assert "-sample_fmt s32 -bits_per_raw_sample 24" in joined
    assert "-b:a" not in joined
