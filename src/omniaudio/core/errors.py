"""Exception hierarchy shared by every interface."""


class OmniAudioError(Exception):
    """Base class for every error the core raises on purpose."""


class InvalidOptionsError(OmniAudioError):
    """The requested conversion options are not valid for the target format."""


class FFmpegNotFoundError(OmniAudioError):
    """No usable FFmpeg/ffprobe could be found or installed."""


class FFmpegInstallError(OmniAudioError):
    """Downloading or installing the managed FFmpeg build failed."""


class ProbeError(OmniAudioError):
    """ffprobe could not read the input, or it has no audio stream."""


class TranscodeError(OmniAudioError):
    """FFmpeg exited with an error while converting."""


class ConversionCancelledError(OmniAudioError):
    """The conversion was cancelled by the user."""
