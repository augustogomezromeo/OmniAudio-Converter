"""Test data builders."""

from pathlib import Path

from omniaudio.core.probe import AudioStream, MediaInfo


def fake_info(
    codec: str = "aac",
    *,
    sample_rate: int | None = 44100,
    bits: int | None = None,
    duration: float | None = 60.0,
    path: Path = Path("input.m4a"),
) -> MediaInfo:
    """A probed-looking MediaInfo for planner tests (no FFmpeg needed)."""
    return MediaInfo(
        path=path,
        container="mov,mp4,m4a,3gp,3g2,mj2",
        duration=duration,
        audio=AudioStream(
            index=0,
            codec=codec,
            sample_rate=sample_rate,
            channels=2,
            bit_rate=128_000,
            sample_fmt="fltp",
            bits_per_raw_sample=bits,
        ),
        has_video=False,
    )
