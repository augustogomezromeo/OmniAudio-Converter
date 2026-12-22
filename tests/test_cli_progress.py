import io

from rich.console import Console

from omniaudio.cli.progress import RichReporter
from omniaudio.core.events import ProgressEvent, Stage


def _console() -> tuple[Console, io.StringIO]:
    buffer = io.StringIO()
    return Console(file=buffer, force_terminal=True, width=100), buffer


def test_reporter_draws_conversion_and_download() -> None:
    console, buffer = _console()
    with RichReporter(console) as reporter:
        reporter(ProgressEvent(Stage.INSTALLING_FFMPEG, completed=10, total=100))
        reporter(ProgressEvent(Stage.CONVERTING, completed=1, total=10, speed=25.0))
        reporter(ProgressEvent(Stage.CONVERTING, completed=5, total=10, speed=30.0))
        reporter(ProgressEvent(Stage.PROBING, message="ignored"))
    output = buffer.getvalue()
    assert "Downloading FFmpeg" in output
    assert "Converting" in output


def test_disabled_reporter_prints_nothing() -> None:
    console, buffer = _console()
    with RichReporter(console, enabled=False) as reporter:
        reporter(ProgressEvent(Stage.CONVERTING, completed=1, total=10))
    assert buffer.getvalue() == ""
