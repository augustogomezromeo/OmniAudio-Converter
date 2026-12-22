"""Progress events and cancellation, shared by the CLI and the GUI.

The core never prints anything: it reports what it is doing through an
:data:`EventCallback`, and each interface decides how to show it.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


class Stage(StrEnum):
    """What the pipeline is doing right now."""

    INSTALLING_FFMPEG = "installing-ffmpeg"
    PROBING = "probing"
    CONVERTING = "converting"
    FINALIZING = "finalizing"
    DONE = "done"


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    """A progress update.

    ``completed`` and ``total`` share a unit that depends on the stage:
    seconds of audio while converting, bytes while downloading FFmpeg.
    ``total`` is ``None`` when it is unknown.
    """

    stage: Stage
    completed: float = 0.0
    total: float | None = None
    speed: float | None = None  # x realtime while converting
    message: str = ""

    @property
    def fraction(self) -> float | None:
        """Progress between 0 and 1, or ``None`` if the total is unknown."""
        if not self.total:
            return None
        return min(max(self.completed / self.total, 0.0), 1.0)


EventCallback = Callable[[ProgressEvent], None]


def ignore_events(_event: ProgressEvent) -> None:
    """Default callback: drop every event."""


class CancelToken:
    """Thread-safe flag an interface sets to stop a running conversion."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()
