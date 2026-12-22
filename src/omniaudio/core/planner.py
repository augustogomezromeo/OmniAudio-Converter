"""Decide how to convert a file: validate the options, pick defaults, copy or encode.

This module is pure (no FFmpeg calls), so every rule here is unit-tested directly.
"""

from pathlib import Path

from omniaudio.core.errors import InvalidOptionsError
from omniaudio.core.formats import DEFAULT_BIT_DEPTH, AudioFormat, get_format
from omniaudio.core.models import ConversionPlan, ConversionRequest, Mode
from omniaudio.core.paths import sanitize_filename
from omniaudio.core.probe import AudioStream, MediaInfo


def _source_bit_depth(audio: AudioStream) -> int | None:
    if audio.bits_per_raw_sample:
        return audio.bits_per_raw_sample
    return {"pcm_s16le": 16, "pcm_s24le": 24, "pcm_s32le": 32}.get(audio.codec)


def _default_bit_depth(fmt: AudioFormat, audio: AudioStream) -> int:
    """Keep 24-bit when the source has it; otherwise 16-bit."""
    source = _source_bit_depth(audio)
    if source and source >= 24 and 24 in fmt.bit_depths:
        return 24
    return DEFAULT_BIT_DEPTH


def output_codec(fmt: AudioFormat, bit_depth: int | None) -> str:
    """The codec the output stream will have (WAV's depends on the bit depth)."""
    if fmt.name == "wav":
        return f"pcm_s{bit_depth or DEFAULT_BIT_DEPTH}le"
    return fmt.codec


def output_path_for(request: ConversionRequest, fmt: AudioFormat) -> Path:
    input_path = request.input_path
    directory = request.output_dir or input_path.parent
    if request.output_name:
        name = request.output_name
        if name.lower().endswith(fmt.extension):
            name = name[: -len(fmt.extension)]
        stem = sanitize_filename(name)
    else:
        stem = input_path.stem
    return directory / f"{stem}{fmt.extension}"


def _copy_blocker(
    request: ConversionRequest,
    fmt: AudioFormat,
    audio: AudioStream,
    sample_rate: int,
    bit_depth: int | None,
) -> str | None:
    """Why the audio cannot be copied as-is, or ``None`` if it can."""
    options = request.options
    if not options.allow_copy:
        return "re-encoding was requested"
    target_codec = output_codec(fmt, bit_depth)
    if fmt.name == "wav":
        if audio.codec != target_codec:
            return f"source codec {audio.codec} differs from {target_codec}"
    elif audio.codec not in fmt.copy_from:
        return f"source codec {audio.codec} differs from {fmt.codec}"
    if options.bitrate_kbps is not None:
        return f"a bitrate of {options.bitrate_kbps} kbps was requested"
    if audio.sample_rate != sample_rate:
        return f"the sample rate changes from {audio.sample_rate} Hz to {sample_rate} Hz"
    if (
        fmt.name == "flac"
        and options.bit_depth is not None
        and _source_bit_depth(audio) != options.bit_depth
    ):
        return f"a bit depth of {options.bit_depth} bits was requested"
    return None


def plan_conversion(request: ConversionRequest, info: MediaInfo) -> ConversionPlan:
    """Validate ``request`` against the target format and the probed source."""
    options = request.options
    fmt = get_format(options.format)
    audio = info.audio

    if options.sample_rate is not None:
        fmt.validate_sample_rate(options.sample_rate)
    sample_rate = options.sample_rate or fmt.pick_sample_rate(audio.sample_rate)

    bit_depth: int | None = None
    if options.bit_depth is not None:
        fmt.validate_bit_depth(options.bit_depth)
        bit_depth = options.bit_depth
    elif fmt.lossless:
        bit_depth = _default_bit_depth(fmt, audio)

    if options.bitrate_kbps is not None:
        fmt.validate_bitrate(options.bitrate_kbps, sample_rate)

    output_path = output_path_for(request, fmt)
    if output_path.resolve() == request.input_path.resolve():
        raise InvalidOptionsError(
            f"The output would overwrite the input file ({output_path}). "
            "Choose another output folder or name."
        )
    if output_path.exists() and not options.overwrite:
        raise InvalidOptionsError(
            f"{output_path} already exists. Use the overwrite option to replace it."
        )

    blocker = _copy_blocker(request, fmt, audio, sample_rate, bit_depth)
    if blocker is None:
        return ConversionPlan(
            input_path=request.input_path,
            output_path=output_path,
            format=fmt,
            mode=Mode.COPY,
            source=info,
            reason=f"the source is already {audio.codec}: copying it without re-encoding",
            sample_rate=audio.sample_rate,
        )

    bitrate = None if fmt.lossless else options.bitrate_kbps or fmt.default_bitrate
    if bitrate is not None and options.bitrate_kbps is None:
        # The default must also be valid at the chosen sample rate (MP3 at low rates).
        allowed = fmt.bitrates_for(sample_rate)
        if allowed is not None and bitrate not in allowed:
            bitrate = (
                max(b for b in allowed if b <= bitrate) if allowed[0] <= bitrate else allowed[0]
            )

    return ConversionPlan(
        input_path=request.input_path,
        output_path=output_path,
        format=fmt,
        mode=Mode.ENCODE,
        source=info,
        reason=f"re-encoding because {blocker}",
        encoder=output_codec(fmt, bit_depth) if fmt.name == "wav" else fmt.encoder,
        bitrate_kbps=bitrate,
        sample_rate=sample_rate,
        bit_depth=bit_depth,
        resample=audio.sample_rate is not None and audio.sample_rate != sample_rate,
    )
