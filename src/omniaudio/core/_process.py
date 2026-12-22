"""Small helpers to run external tools the same way on every OS."""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path


def creation_flags() -> int:
    """On Windows, keep child processes from opening a console window (matters for the GUI)."""
    if sys.platform == "win32":
        return subprocess.CREATE_NO_WINDOW
    return 0


def as_args(args: Sequence[str | Path]) -> list[str]:
    return [str(arg) for arg in args]


def run_capture(
    args: Sequence[str | Path], *, timeout: float | None = 60
) -> subprocess.CompletedProcess[str]:
    """Run a command to completion and capture its output as UTF-8 text."""
    return subprocess.run(  # noqa: S603 - args are built by us, never via a shell
        as_args(args),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
        creationflags=creation_flags(),
    )
