"""Show core progress events as Rich progress bars."""

from types import TracebackType

from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from omniaudio.core.events import ProgressEvent, Stage


def supports_unicode(console: Console) -> bool:
    """Whether the console can print non-ASCII symbols (legacy Windows consoles can't)."""
    return console.encoding.lower().replace("-", "").replace("_", "") in {"utf8", "utf16"}


def ok_mark(console: Console) -> str:
    return "✓" if supports_unicode(console) else "OK"


class RichReporter:
    """An :data:`~omniaudio.core.events.EventCallback` that draws progress bars."""

    def __init__(self, console: Console, *, enabled: bool = True) -> None:
        self._console = console
        self._enabled = enabled
        self._convert = Progress(
            SpinnerColumn("dots" if supports_unicode(console) else "line"),
            TextColumn("[bold]{task.description}"),
            BarColumn(),
            TextColumn("{task.percentage:>5.1f}%"),
            TextColumn("[cyan]{task.fields[speed]}"),
            TimeElapsedColumn(),
            TextColumn("eta"),
            TimeRemainingColumn(),
            console=console,
            transient=True,
        )
        self._download = Progress(
            TextColumn("[bold]{task.description}"),
            BarColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            TimeRemainingColumn(),
            console=console,
            transient=True,
        )
        self._tasks: dict[Stage, TaskID] = {}
        self._started: list[Progress] = []

    def __enter__(self) -> "RichReporter":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        # Stopping a Progress that never started still prints a blank line.
        for progress in self._started:
            progress.stop()
        self._started.clear()

    def __call__(self, event: ProgressEvent) -> None:
        if not self._enabled:
            return
        if event.stage is Stage.INSTALLING_FFMPEG:
            self._update(self._download, event, "Downloading FFmpeg (one time only)")
        elif event.stage is Stage.CONVERTING:
            speed = f"{event.speed:.1f}x" if event.speed else ""
            self._update(self._convert, event, "Converting", speed=speed)

    def _update(
        self, progress: Progress, event: ProgressEvent, description: str, *, speed: str = ""
    ) -> None:
        task = self._tasks.get(event.stage)
        if task is None:
            if progress not in self._started:
                progress.start()
                self._started.append(progress)
            task = progress.add_task(description, total=event.total, speed=speed)
            self._tasks[event.stage] = task
        progress.update(task, completed=event.completed, total=event.total, speed=speed)
