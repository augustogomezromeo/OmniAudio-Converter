"""Registry of output formats and the limits of each codec.

Everything an interface needs to offer valid choices (and everything the
planner needs to reject invalid ones) lives here, as plain data.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from omniaudio.core.errors import InvalidOptionsError

# Sample rates (Hz) accepted by each family of codecs.
_MP3_RATES = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000)
_AAC_RATES = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000, 64000, 88200, 96000)
_OPUS_RATES = (8000, 12000, 16000, 24000, 48000)
_VORBIS_RATES = (8000, 11025, 16000, 22050, 32000, 44100, 48000, 88200, 96000, 192000)
_LOSSLESS_RATES = (8000, 11025, 16000, 22050, 32000, 44100, 48000, 88200, 96000, 176400, 192000)

# MP3 only allows a fixed set of bitrates, and which ones depends on the
# MPEG version, i.e. on the sample rate (values in kbps, as LAME enforces them).
_MP3_BITRATES_MPEG1 = (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_MP3_BITRATES_MPEG2 = (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_MP3_BITRATES_MPEG25 = (8, 16, 24, 32, 40, 48, 56, 64)


@dataclass(frozen=True, slots=True)
class AudioFormat:
    """An output format the tool can produce."""

    name: str
    extension: str
    label: str
    codec: str  # codec name as ffprobe reports it for the output stream
    encoder: str  # FFmpeg encoder used when re-encoding
    muxer: str  # FFmpeg muxer (-f)
    lossless: bool
    sample_rates: tuple[int, ...]
    default_bitrate: int | None = None  # kbps; None for lossless formats
    bitrate_range: tuple[int, int] | None = None  # kbps; None for lossless or discrete
    bit_depths: tuple[int, ...] = ()  # only for lossless formats
    copy_from: frozenset[str] = frozenset()  # source codecs that can be stream-copied
    supports_chapters: bool = False
    supports_cover: bool = False
    variable_bitrate: bool = False  # the bitrate is an average target, not exact

    def bitrates_for(self, sample_rate: int | None) -> tuple[int, ...] | None:
        """The discrete bitrates allowed at ``sample_rate``, or ``None`` if any value in
        :attr:`bitrate_range` is valid (or the format is lossless)."""
        if self.name != "mp3":
            return None
        if sample_rate is None or sample_rate >= 32000:
            return _MP3_BITRATES_MPEG1
        if sample_rate >= 16000:
            return _MP3_BITRATES_MPEG2
        return _MP3_BITRATES_MPEG25

    def bitrate_bounds(self, sample_rate: int | None) -> tuple[int, int] | None:
        """Lowest and highest bitrate (kbps) allowed at ``sample_rate``."""
        discrete = self.bitrates_for(sample_rate)
        if discrete is not None:
            return discrete[0], discrete[-1]
        return self.bitrate_range

    def validate_bitrate(self, kbps: int, sample_rate: int | None) -> None:
        """Raise :class:`InvalidOptionsError` if ``kbps`` is not valid."""
        if self.lossless:
            raise InvalidOptionsError(
                f"{self.name} is lossless: it has no bitrate setting. "
                "Remove the bitrate option or pick a lossy format."
            )
        rate_note = f" at {sample_rate} Hz" if sample_rate else ""
        discrete = self.bitrates_for(sample_rate)
        if discrete is not None:
            if kbps not in discrete:
                raise InvalidOptionsError(
                    f"{kbps} kbps is not a valid {self.name} bitrate{rate_note}. "
                    f"Closest valid value: {nearest(discrete, kbps)} kbps. "
                    f"Valid values: {', '.join(map(str, discrete))}."
                )
            return
        bounds = self.bitrate_bounds(sample_rate)
        if bounds is not None and not bounds[0] <= kbps <= bounds[1]:
            raise InvalidOptionsError(
                f"{kbps} kbps is out of range for {self.name}{rate_note}: "
                f"use a value between {bounds[0]} and {bounds[1]} kbps."
            )

    def validate_sample_rate(self, hz: int) -> None:
        """Raise :class:`InvalidOptionsError` if ``hz`` is not valid."""
        if hz not in self.sample_rates:
            raise InvalidOptionsError(
                f"{hz} Hz is not a valid sample rate for {self.name}. "
                f"Closest valid value: {nearest(self.sample_rates, hz)} Hz. "
                f"Valid values: {', '.join(map(str, self.sample_rates))}."
            )

    def validate_bit_depth(self, bits: int) -> None:
        """Raise :class:`InvalidOptionsError` if ``bits`` is not valid."""
        if not self.bit_depths:
            raise InvalidOptionsError(
                f"{self.name} has no bit-depth setting (only lossless formats do)."
            )
        if bits not in self.bit_depths:
            raise InvalidOptionsError(
                f"{bits}-bit is not supported for {self.name}. "
                f"Valid values: {', '.join(map(str, self.bit_depths))}."
            )

    def pick_sample_rate(self, source_hz: int | None) -> int:
        """The sample rate to use when the user did not ask for one: keep the source's
        if the codec allows it, otherwise the closest valid value."""
        if source_hz is None:
            return 48000 if 48000 in self.sample_rates else self.sample_rates[-1]
        if source_hz in self.sample_rates:
            return source_hz
        return nearest(self.sample_rates, source_hz)


def nearest(values: Sequence[int], target: int) -> int:
    """The value closest to ``target`` (the higher one on ties)."""
    return min(values, key=lambda v: (abs(v - target), -v))


FORMATS: dict[str, AudioFormat] = {
    fmt.name: fmt
    for fmt in (
        AudioFormat(
            name="mp3",
            extension=".mp3",
            label="MP3",
            codec="mp3",
            encoder="libmp3lame",
            muxer="mp3",
            lossless=False,
            sample_rates=_MP3_RATES,
            default_bitrate=192,
            copy_from=frozenset({"mp3"}),
            supports_chapters=True,
            supports_cover=True,
        ),
        AudioFormat(
            name="m4a",
            extension=".m4a",
            label="M4A (AAC)",
            codec="aac",
            encoder="aac",
            muxer="ipod",
            lossless=False,
            sample_rates=_AAC_RATES,
            default_bitrate=192,
            bitrate_range=(16, 512),
            copy_from=frozenset({"aac"}),
            supports_chapters=True,
            supports_cover=True,
        ),
        AudioFormat(
            name="m4b",
            extension=".m4b",
            label="M4B audiobook (AAC)",
            codec="aac",
            encoder="aac",
            muxer="ipod",
            lossless=False,
            sample_rates=_AAC_RATES,
            default_bitrate=128,
            bitrate_range=(16, 512),
            copy_from=frozenset({"aac"}),
            supports_chapters=True,
            supports_cover=True,
        ),
        AudioFormat(
            name="aac",
            extension=".aac",
            label="AAC (raw ADTS)",
            codec="aac",
            encoder="aac",
            muxer="adts",
            lossless=False,
            sample_rates=_AAC_RATES,
            default_bitrate=192,
            bitrate_range=(16, 512),
            copy_from=frozenset({"aac"}),
        ),
        AudioFormat(
            name="opus",
            extension=".opus",
            label="Opus",
            codec="opus",
            encoder="libopus",
            muxer="opus",
            lossless=False,
            sample_rates=_OPUS_RATES,
            default_bitrate=128,
            bitrate_range=(6, 510),
            copy_from=frozenset({"opus"}),
            supports_chapters=True,
            supports_cover=True,
            variable_bitrate=True,
        ),
        AudioFormat(
            name="ogg",
            extension=".ogg",
            label="Ogg Vorbis",
            codec="vorbis",
            encoder="libvorbis",
            muxer="ogg",
            lossless=False,
            sample_rates=_VORBIS_RATES,
            default_bitrate=192,
            bitrate_range=(32, 500),
            copy_from=frozenset({"vorbis"}),
            supports_chapters=True,
            supports_cover=True,
            variable_bitrate=True,
        ),
        AudioFormat(
            name="flac",
            extension=".flac",
            label="FLAC (lossless)",
            codec="flac",
            encoder="flac",
            muxer="flac",
            lossless=True,
            sample_rates=_LOSSLESS_RATES,
            bit_depths=(16, 24),
            copy_from=frozenset({"flac"}),
            supports_chapters=True,
            supports_cover=True,
        ),
        AudioFormat(
            name="wav",
            extension=".wav",
            label="WAV (PCM, uncompressed)",
            codec="pcm_s16le",
            encoder="pcm_s16le",
            muxer="wav",
            lossless=True,
            sample_rates=_LOSSLESS_RATES,
            bit_depths=(16, 24),
            copy_from=frozenset({"pcm_s16le", "pcm_s24le"}),
        ),
    )
}

DEFAULT_BIT_DEPTH = 16


def get_format(name: str) -> AudioFormat:
    """Look up a format by name (case-insensitive, leading dot allowed)."""
    key = name.lower().lstrip(".")
    try:
        return FORMATS[key]
    except KeyError:
        raise InvalidOptionsError(
            f"Unknown format {name!r}. Available formats: {', '.join(FORMATS)}."
        ) from None
