"""End-to-end conversions with a real FFmpeg (marker: ``ffmpeg``)."""

from pathlib import Path

import pytest

from omniaudio.core import pipeline
from omniaudio.core.errors import ConversionCancelledError, ProbeError
from omniaudio.core.events import CancelToken, ProgressEvent, Stage
from omniaudio.core.ffmpeg_locator import FFmpegTools
from omniaudio.core.models import ConversionOptions, ConversionRequest, ConversionResult, Mode
from omniaudio.core.probe import probe
from tests.conftest import MakeSource

pytestmark = pytest.mark.ffmpeg


def _convert(
    tools: FFmpegTools, source: Path, out: Path, **options: object
) -> tuple[ConversionResult, list[ProgressEvent]]:
    events: list[ProgressEvent] = []
    request = ConversionRequest(
        input_path=source,
        options=ConversionOptions(**options),  # type: ignore[arg-type]
        output_dir=out,
    )
    result = pipeline.convert(request, tools=tools, on_event=events.append)
    return result, events


@pytest.mark.parametrize(
    ("options", "codec", "sample_rate"),
    [
        ({"format": "mp3", "bitrate_kbps": 128}, "mp3", 44100),
        ({"format": "mp3", "bitrate_kbps": 64, "sample_rate": 22050}, "mp3", 22050),
        ({"format": "m4a", "bitrate_kbps": 96}, "aac", 44100),
        ({"format": "m4b", "allow_copy": False}, "aac", 44100),
        ({"format": "aac", "allow_copy": False}, "aac", 44100),
        ({"format": "opus", "bitrate_kbps": 64}, "opus", 48000),
        ({"format": "ogg", "bitrate_kbps": 128}, "vorbis", 44100),
        ({"format": "flac", "bit_depth": 24}, "flac", 44100),
        ({"format": "wav", "sample_rate": 48000}, "pcm_s16le", 48000),
        ({"format": "wav", "bit_depth": 24}, "pcm_s24le", 44100),
    ],
)
def test_encode_to_every_format(
    tools: FFmpegTools,
    make_source: MakeSource,
    tmp_path: Path,
    options: dict[str, object],
    codec: str,
    sample_rate: int,
) -> None:
    source = make_source("aac", seconds=2)
    result, events = _convert(tools, source, tmp_path / "out", **options)

    assert result.mode is Mode.ENCODE
    info = probe(tools, result.output_path)
    assert info.audio.codec == codec
    assert info.audio.sample_rate == sample_rate
    if options.get("format") != "aac":  # ffprobe only estimates raw ADTS durations
        assert info.duration == pytest.approx(2, abs=0.15)
    if options.get("format") == "flac":
        assert info.audio.bits_per_raw_sample == 24
    assert any(e.stage is Stage.CONVERTING for e in events)
    assert events[-1].stage is Stage.DONE
    assert not list((tmp_path / "out").glob("*.part"))


def test_copy_keeps_audio_and_tags(
    tools: FFmpegTools, make_source: MakeSource, tmp_path: Path
) -> None:
    source = make_source("aac", seconds=2)
    result, _ = _convert(tools, source, tmp_path / "out", format="m4b")
    assert result.mode is Mode.COPY
    info = probe(tools, result.output_path)
    assert info.audio.codec == "aac"
    assert info.tags.get("title") == "Test Tone"
    assert info.tags.get("artist") == "OmniAudio"


def test_mp3_tags_are_kept(tools: FFmpegTools, make_source: MakeSource, tmp_path: Path) -> None:
    source = make_source("flac", seconds=1, extension=".flac")
    result, _ = _convert(tools, source, tmp_path / "out", format="mp3")
    assert probe(tools, result.output_path).tags.get("title") == "Test Tone"


def test_video_input_keeps_only_audio(
    tools: FFmpegTools, make_source: MakeSource, tmp_path: Path
) -> None:
    source = make_source(
        "aac",
        seconds=1,
        extension=".mp4",
        extra_inputs=("-f", "lavfi", "-i", "color=c=black:s=64x64:d=1"),
        extra=("-c:v", "mpeg4", "-shortest"),
    )
    assert probe(tools, source).has_video
    result, _ = _convert(tools, source, tmp_path / "out", format="mp3")
    assert not probe(tools, result.output_path).has_video


def test_cancel_leaves_no_files(
    tools: FFmpegTools, make_source: MakeSource, tmp_path: Path
) -> None:
    source = make_source("flac", seconds=600, extension=".flac")
    out = tmp_path / "out"
    cancel = CancelToken()

    def on_event(event: ProgressEvent) -> None:
        if event.stage is Stage.CONVERTING and event.completed > 0:
            cancel.cancel()

    request = ConversionRequest(
        input_path=source, options=ConversionOptions(format="ogg"), output_dir=out
    )
    with pytest.raises(ConversionCancelledError):
        pipeline.convert(request, tools=tools, on_event=on_event, cancel=cancel)
    assert list(out.iterdir()) == []


def test_not_a_media_file(tools: FFmpegTools, tmp_path: Path) -> None:
    bogus = tmp_path / "notes.txt"
    bogus.write_text("hello", encoding="utf-8")
    request = ConversionRequest(input_path=bogus, options=ConversionOptions(format="mp3"))
    with pytest.raises(ProbeError):
        pipeline.convert(request, tools=tools)


def test_tools_capabilities(tools: FFmpegTools) -> None:
    assert tools.version
    assert {"aac", "flac", "pcm_s16le"} <= tools.encoders
