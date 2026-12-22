"""Find the FFmpeg and ffprobe binaries, downloading a managed build when needed.

Resolution order:

1. ``OMNIAUDIO_FFMPEG`` (and optionally ``OMNIAUDIO_FFPROBE``) environment variables.
2. Binaries bundled inside a standalone executable (PyInstaller).
3. The managed build already installed in the user data directory.
4. Download and install the managed build (if allowed and available for this platform).
5. ``ffmpeg`` / ``ffprobe`` found on the system ``PATH``.

The managed build is an LGPL (v3) static build from BtbN/FFmpeg-Builds, pinned by
URL and SHA-256. Month-end builds are kept there for about two years; bump the pin
periodically (see ``docs/ROADMAP.md``).
"""

import hashlib
import os
import platform
import shutil
import stat
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import IO, Literal

import platformdirs

from omniaudio.core._process import run_capture
from omniaudio.core.errors import FFmpegInstallError, FFmpegNotFoundError
from omniaudio.core.events import EventCallback, ProgressEvent, Stage, ignore_events

ToolSource = Literal["env", "bundled", "managed", "system"]

ENV_FFMPEG = "OMNIAUDIO_FFMPEG"
ENV_FFPROBE = "OMNIAUDIO_FFPROBE"
ENV_HOME = "OMNIAUDIO_HOME"

_EXE = ".exe" if sys.platform == "win32" else ""

# ─── Managed build pin ───
_BTBN_TAG = "autobuild-2026-11-30-12-45"
_BTBN_VERSION = "n9.1-7-gb19b76de55"
_BTBN_BRANCH = "9.1"
MANAGED_BUILD_ID = f"btbn-{_BTBN_VERSION}-lgpl"

# (os, arch) -> (BtbN target, archive extension, sha256)
_BTBN_TARGETS: dict[tuple[str, str], tuple[str, str, str]] = {
    ("linux", "x64"): (
        "linux64",
        "tar.xz",
        "bf268ec74d429d326b1aabcce78012d463f383ada0a2d1c438f9343a753cb1d6",
    ),
    ("linux", "arm64"): (
        "linuxarm64",
        "tar.xz",
        "73e935cda863b75a3b6d7ff9e4ce69c6a07620de345f6bca4d4a1052ae011f34",
    ),
    ("windows", "x64"): (
        "win64",
        "zip",
        "b6542fbb6d391bab3c52f77210e2403b3804b90241c3099f8497d8f4ca772536",
    ),
    ("windows", "arm64"): (
        "winarm64",
        "zip",
        "9567d114632dff266a5a28af73f2a75aed3f363543f40c67b3286c37c436deb3",
    ),
}

_ARCH_ALIASES = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}


@dataclass(frozen=True, slots=True)
class ManagedBuild:
    """A downloadable FFmpeg build for one platform."""

    build_id: str
    url: str
    sha256: str
    archive_format: Literal["tar.xz", "zip"]
    archive_root: str  # top-level directory inside the archive


@dataclass(frozen=True)
class FFmpegTools:
    """Paths to a working ffmpeg/ffprobe pair and where they came from."""

    ffmpeg: Path
    ffprobe: Path
    source: ToolSource

    @cached_property
    def version(self) -> str:
        """First line of ``ffmpeg -version``, e.g. ``ffmpeg version n9.1 …``."""
        result = run_capture([self.ffmpeg, "-hide_banner", "-version"])
        first_line = result.stdout.splitlines()[0] if result.stdout else ""
        return first_line.removeprefix("ffmpeg version ").split(" Copyright")[0].strip()

    @cached_property
    def encoders(self) -> frozenset[str]:
        """Names of the audio encoders this FFmpeg provides."""
        result = run_capture([self.ffmpeg, "-hide_banner", "-encoders"])
        names: set[str] = set()
        started = False
        for line in result.stdout.splitlines():
            if line.strip().startswith("------"):
                started = True
                continue
            parts = line.split()
            if started and len(parts) >= 2 and parts[0].startswith("A"):
                names.add(parts[1])
        return frozenset(names)

    @cached_property
    def has_soxr(self) -> bool:
        """Whether the high-quality SoX resampler is available."""
        result = run_capture([self.ffmpeg, "-hide_banner", "-buildconf"])
        return "--enable-libsoxr" in result.stdout


# ─── Platform helpers ───


def _platform_key() -> tuple[str, str]:
    os_name = {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)
    arch = _ARCH_ALIASES.get(platform.machine().lower(), platform.machine().lower())
    return os_name, arch


def managed_build() -> ManagedBuild | None:
    """The managed build for this platform, or ``None`` if there is none (e.g. macOS)."""
    target = _BTBN_TARGETS.get(_platform_key())
    if target is None:
        return None
    name, ext, sha256 = target
    root = f"ffmpeg-{_BTBN_VERSION}-{name}-lgpl-{_BTBN_BRANCH}"
    return ManagedBuild(
        build_id=MANAGED_BUILD_ID,
        url=f"https://github.com/BtbN/FFmpeg-Builds/releases/download/{_BTBN_TAG}/{root}.{ext}",
        sha256=sha256,
        archive_format="zip" if ext == "zip" else "tar.xz",
        archive_root=root,
    )


def data_home() -> Path:
    """Where OmniAudio keeps downloaded tools (override with ``OMNIAUDIO_HOME``)."""
    override = os.environ.get(ENV_HOME)
    if override:
        return Path(override).expanduser()
    return Path(platformdirs.user_data_dir("omniaudio", appauthor=False))


def managed_dir() -> Path:
    return data_home() / "ffmpeg" / MANAGED_BUILD_ID


def _pair_in(directory: Path, source: ToolSource) -> FFmpegTools | None:
    ffmpeg = directory / f"ffmpeg{_EXE}"
    ffprobe = directory / f"ffprobe{_EXE}"
    if ffmpeg.is_file() and ffprobe.is_file():
        return FFmpegTools(ffmpeg=ffmpeg, ffprobe=ffprobe, source=source)
    return None


# ─── Finders ───


def _from_env() -> FFmpegTools | None:
    ffmpeg_env = os.environ.get(ENV_FFMPEG)
    if not ffmpeg_env:
        return None
    ffmpeg = Path(ffmpeg_env).expanduser()
    ffprobe_env = os.environ.get(ENV_FFPROBE)
    ffprobe = Path(ffprobe_env).expanduser() if ffprobe_env else ffmpeg.with_name(f"ffprobe{_EXE}")
    missing = [str(p) for p in (ffmpeg, ffprobe) if not p.is_file()]
    if missing:
        # An explicit setting that doesn't work is an error, not something to skip silently.
        raise FFmpegNotFoundError(
            f"{ENV_FFMPEG}/{ENV_FFPROBE} point to missing files: {', '.join(missing)}. "
            f"Set {ENV_FFPROBE} too if ffprobe is not next to ffmpeg."
        )
    return FFmpegTools(ffmpeg=ffmpeg, ffprobe=ffprobe, source="env")


def _bundled() -> FFmpegTools | None:
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)  # set inside PyInstaller executables
    if meipass:
        candidates.append(Path(meipass) / "ffmpeg")
    candidates.append(Path(__file__).resolve().parent.parent / "_vendor" / "ffmpeg")
    for directory in candidates:
        tools = _pair_in(directory, "bundled")
        if tools:
            return tools
    return None


def _managed() -> FFmpegTools | None:
    return _pair_in(managed_dir(), "managed")


# Homebrew's plain `ffmpeg` formula lacks Vorbis and SoX; `ffmpeg-full` has them but is
# keg-only (not linked into PATH), so look for it explicitly.
HOMEBREW_FULL_DIRS = (
    Path("/opt/homebrew/opt/ffmpeg-full/bin"),  # Apple Silicon
    Path("/usr/local/opt/ffmpeg-full/bin"),  # Intel
)


def install_hint() -> str:
    """How to get a complete FFmpeg on this platform."""
    if sys.platform == "darwin":
        return "Install a complete FFmpeg with Homebrew: `brew install ffmpeg-full`."
    return "Run `omniaudio ffmpeg install` to get a complete FFmpeg build."


def _system() -> FFmpegTools | None:
    if sys.platform == "darwin":
        for directory in HOMEBREW_FULL_DIRS:
            tools = _pair_in(directory, "system")
            if tools:
                return tools
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return FFmpegTools(ffmpeg=Path(ffmpeg), ffprobe=Path(ffprobe), source="system")
    return None


def locate(*, install: bool = True, on_event: EventCallback = ignore_events) -> FFmpegTools:
    """Return a usable ffmpeg/ffprobe pair, installing the managed build if allowed."""
    for finder in (_from_env, _bundled, _managed):
        tools = finder()
        if tools:
            return tools

    install_error: FFmpegInstallError | None = None
    if install and managed_build() is not None:
        try:
            return install_managed(on_event=on_event)
        except FFmpegInstallError as exc:
            install_error = exc

    tools = _system()
    if tools:
        return tools

    detail = f" Automatic install failed: {install_error}." if install_error else ""
    raise FFmpegNotFoundError(
        f"FFmpeg was not found.{detail} {install_hint()} "
        f"You can also point {ENV_FFMPEG} to an existing ffmpeg binary."
    )


# ─── Managed install ───

Fetcher = Callable[[str], tuple[IO[bytes], int | None]]
_CHUNK = 1024 * 1024


def _https_fetch(url: str) -> tuple[IO[bytes], int | None]:
    if not url.startswith("https://"):
        raise FFmpegInstallError(f"Refusing to download from a non-HTTPS URL: {url}")
    request = urllib.request.Request(  # noqa: S310 - scheme checked above
        url, headers={"User-Agent": "omniaudio-converter"}
    )
    response = urllib.request.urlopen(request, timeout=60)  # noqa: S310 - scheme checked above
    length = response.headers.get("Content-Length")
    return response, int(length) if length else None


def install_managed(
    *,
    force: bool = False,
    on_event: EventCallback = ignore_events,
    fetch: Fetcher = _https_fetch,
) -> FFmpegTools:
    """Download, verify and install the managed FFmpeg build for this platform."""
    build = managed_build()
    if build is None:
        raise FFmpegInstallError(
            "There is no managed FFmpeg build for this platform "
            f"({'/'.join(_platform_key())}). Install FFmpeg yourself "
            f"or set {ENV_FFMPEG}."
        )
    destination = managed_dir()
    if not force:
        existing = _pair_in(destination, "managed")
        if existing:
            return existing

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".install-") as tmp:
        staging = Path(tmp)
        archive = staging / f"archive.{build.archive_format}"
        _download(build, archive, on_event=on_event, fetch=fetch)
        unpacked = staging / build.build_id
        _extract(build, archive, unpacked)
        if destination.exists():
            shutil.rmtree(destination)
        unpacked.replace(destination)

    tools = _pair_in(destination, "managed")
    if tools is None:  # pragma: no cover - _extract guarantees both files
        raise FFmpegInstallError("The managed FFmpeg install is incomplete.")
    on_event(ProgressEvent(Stage.INSTALLING_FFMPEG, 1, 1, message="FFmpeg installed"))
    return tools


def _download(
    build: ManagedBuild, target: Path, *, on_event: EventCallback, fetch: Fetcher
) -> None:
    digest = hashlib.sha256()
    received = 0
    try:
        stream, total = fetch(build.url)
        with stream, target.open("wb") as out:
            while chunk := stream.read(_CHUNK):
                out.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                on_event(
                    ProgressEvent(
                        Stage.INSTALLING_FFMPEG,
                        completed=received,
                        total=total,
                        message="Downloading FFmpeg",
                    )
                )
    except OSError as exc:
        raise FFmpegInstallError(f"Could not download FFmpeg from {build.url}: {exc}") from exc
    if digest.hexdigest() != build.sha256:
        raise FFmpegInstallError(
            "The downloaded FFmpeg archive does not match its expected SHA-256 checksum; "
            "it was discarded."
        )


def _extract(build: ManagedBuild, archive: Path, target: Path) -> None:
    """Copy only the files we need out of the archive (never extract blindly)."""
    wanted = {
        f"{build.archive_root}/bin/ffmpeg{_EXE}": f"ffmpeg{_EXE}",
        f"{build.archive_root}/bin/ffprobe{_EXE}": f"ffprobe{_EXE}",
        f"{build.archive_root}/LICENSE.txt": "LICENSE.txt",
    }
    target.mkdir(parents=True)
    try:
        if build.archive_format == "zip":
            with zipfile.ZipFile(archive) as zf:
                for member, name in wanted.items():
                    with zf.open(member) as src, (target / name).open("wb") as dst:
                        shutil.copyfileobj(src, dst, _CHUNK)
        else:
            # Stream mode: a single sequential pass over the xz data.
            found: set[str] = set()
            with tarfile.open(archive, "r|xz") as tf:
                for info in tf:
                    out_name = wanted.get(info.name)
                    if out_name is None or not info.isfile():
                        continue
                    src_file = tf.extractfile(info)
                    if src_file is None:  # pragma: no cover - isfile() checked above
                        continue
                    with src_file, (target / out_name).open("wb") as dst:
                        shutil.copyfileobj(src_file, dst, _CHUNK)
                    found.add(info.name)
            missing = set(wanted) - found
            if missing:
                raise KeyError(", ".join(sorted(missing)))
    except (KeyError, OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        raise FFmpegInstallError(f"The FFmpeg archive has an unexpected layout: {exc}") from exc

    for name in (f"ffmpeg{_EXE}", f"ffprobe{_EXE}"):
        path = target / name
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
