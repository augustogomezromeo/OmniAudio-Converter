import hashlib
import io
import os
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import IO

import pytest

from omniaudio.core import ffmpeg_locator as loc
from omniaudio.core.errors import FFmpegInstallError, FFmpegNotFoundError
from omniaudio.core.events import ProgressEvent

EXE = ".exe" if os.name == "nt" else ""


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Never touch the real user data dir, env or PATH."""
    monkeypatch.setenv(loc.ENV_HOME, str(tmp_path / "home"))
    monkeypatch.delenv(loc.ENV_FFMPEG, raising=False)
    monkeypatch.delenv(loc.ENV_FFPROBE, raising=False)
    monkeypatch.setattr(shutil, "which", lambda _name: None)


def _touch_pair(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg", "ffprobe"):
        (directory / f"{name}{EXE}").write_bytes(b"#!fake")


def test_env_variable_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _touch_pair(tmp_path / "custom")
    _touch_pair(loc.managed_dir())
    monkeypatch.setenv(loc.ENV_FFMPEG, str(tmp_path / "custom" / f"ffmpeg{EXE}"))
    tools = loc.locate(install=False)
    assert tools.source == "env"
    assert tools.ffprobe == tmp_path / "custom" / f"ffprobe{EXE}"


def test_broken_env_variable_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(loc.ENV_FFMPEG, str(tmp_path / "missing" / "ffmpeg"))
    with pytest.raises(FFmpegNotFoundError, match="missing files"):
        loc.locate(install=False)


def test_managed_before_system(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _touch_pair(loc.managed_dir())
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    assert loc.locate(install=False).source == "managed"


def test_system_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    tools = loc.locate(install=False)
    assert tools.source == "system"
    assert tools.ffmpeg == Path("/usr/bin/ffmpeg")


def test_macos_prefers_homebrew_ffmpeg_full(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    keg = tmp_path / "opt" / "ffmpeg-full" / "bin"
    _touch_pair(keg)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(loc, "HOMEBREW_FULL_DIRS", (tmp_path / "missing", keg))
    monkeypatch.setattr(shutil, "which", lambda name: f"/opt/homebrew/bin/{name}")
    tools = loc.locate(install=False)
    assert tools.source == "system"
    assert tools.ffmpeg.parent == keg
    assert "ffmpeg-full" in loc.install_hint()


def test_nothing_found(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(FFmpegNotFoundError, match="FFmpeg was not found"):
        loc.locate(install=False)


def test_bundled_pyinstaller_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _touch_pair(tmp_path / "meipass" / "ffmpeg")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "meipass"), raising=False)
    assert loc.locate(install=False).source == "bundled"


@pytest.mark.parametrize(
    ("os_arch", "target"),
    [
        (("linux", "x64"), "linux64"),
        (("linux", "arm64"), "linuxarm64"),
        (("windows", "x64"), "win64"),
        (("windows", "arm64"), "winarm64"),
    ],
)
def test_managed_build_urls(
    monkeypatch: pytest.MonkeyPatch, os_arch: tuple[str, str], target: str
) -> None:
    monkeypatch.setattr(loc, "_platform_key", lambda: os_arch)
    build = loc.managed_build()
    assert build is not None
    assert build.url.startswith("https://github.com/BtbN/FFmpeg-Builds/releases/download/")
    assert f"-{target}-lgpl-" in build.url
    assert len(build.sha256) == 64


def test_no_managed_build_on_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loc, "_platform_key", lambda: ("macos", "arm64"))
    assert loc.managed_build() is None
    with pytest.raises(FFmpegInstallError, match="no managed FFmpeg build"):
        loc.install_managed()


# ─── install_managed with a fake archive ───


def _fake_archive(fmt: str, root: str, exe: str, *, complete: bool = True) -> bytes:
    files = {
        f"{root}/bin/ffmpeg{exe}": b"ffmpeg-binary",
        f"{root}/bin/ffplay{exe}": b"ffplay-binary",
        f"{root}/LICENSE.txt": b"LGPL",
    }
    if complete:
        files[f"{root}/bin/ffprobe{exe}"] = b"ffprobe-binary"
    buffer = io.BytesIO()
    if fmt == "zip":
        with zipfile.ZipFile(buffer, "w") as zf:
            for name, data in files.items():
                zf.writestr(name, data)
    else:
        with tarfile.open(fileobj=buffer, mode="w:xz") as tf:
            for name, data in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


@pytest.fixture(params=["tar.xz", "zip"])
def fake_build(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> tuple[bytes, str]:
    fmt: str = request.param
    root = "ffmpeg-fake-root"
    payload = _fake_archive(fmt, root, EXE)
    build = loc.ManagedBuild(
        build_id=loc.MANAGED_BUILD_ID,
        url="https://example.invalid/ffmpeg",
        sha256=hashlib.sha256(payload).hexdigest(),
        archive_format="zip" if fmt == "zip" else "tar.xz",
        archive_root=root,
    )
    monkeypatch.setattr(loc, "managed_build", lambda: build)
    return payload, root


def _fetcher(payload: bytes) -> loc.Fetcher:
    def fetch(_url: str) -> tuple[IO[bytes], int | None]:
        return io.BytesIO(payload), len(payload)

    return fetch


def test_install_managed_extracts_only_needed_files(fake_build: tuple[bytes, str]) -> None:
    payload, _root = fake_build
    events: list[ProgressEvent] = []
    tools = loc.install_managed(fetch=_fetcher(payload), on_event=events.append)
    assert tools.source == "managed"
    assert tools.ffmpeg.read_bytes() == b"ffmpeg-binary"
    assert tools.ffprobe.read_bytes() == b"ffprobe-binary"
    assert sorted(p.name for p in loc.managed_dir().iterdir()) == sorted(
        [f"ffmpeg{EXE}", f"ffprobe{EXE}", "LICENSE.txt"]
    )
    if os.name != "nt":
        assert os.access(tools.ffmpeg, os.X_OK)
    assert events[-1].message == "FFmpeg installed"
    assert any(e.total == len(payload) for e in events)
    # Second call is a no-op: no download.
    assert loc.install_managed(fetch=_fetcher(b"")).ffmpeg == tools.ffmpeg
    assert loc.locate(install=False).source == "managed"


def test_install_rejects_bad_checksum(fake_build: tuple[bytes, str]) -> None:
    payload, _ = fake_build
    with pytest.raises(FFmpegInstallError, match="checksum"):
        loc.install_managed(fetch=_fetcher(payload + b"tampered"))
    assert not loc.managed_dir().exists()


def test_install_rejects_unexpected_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = _fake_archive("tar.xz", "root", EXE, complete=False)
    build = loc.ManagedBuild(
        build_id=loc.MANAGED_BUILD_ID,
        url="https://example.invalid/ffmpeg",
        sha256=hashlib.sha256(payload).hexdigest(),
        archive_format="tar.xz",
        archive_root="root",
    )
    monkeypatch.setattr(loc, "managed_build", lambda: build)
    with pytest.raises(FFmpegInstallError, match="unexpected layout"):
        loc.install_managed(fetch=_fetcher(payload))
    assert not loc.managed_dir().exists()


def test_https_only() -> None:
    with pytest.raises(FFmpegInstallError, match="non-HTTPS"):
        loc._https_fetch("http://example.com/ffmpeg.zip")


def test_download_errors_are_wrapped(fake_build: tuple[bytes, str]) -> None:
    def failing(_url: str) -> tuple[IO[bytes], int | None]:
        raise OSError("network down")

    with pytest.raises(FFmpegInstallError, match="network down"):
        loc.install_managed(fetch=failing)


def test_locate_falls_back_to_system_when_install_fails(
    fake_build: tuple[bytes, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(_url: str) -> tuple[IO[bytes], int | None]:
        raise OSError("offline")

    monkeypatch.setattr(loc, "_https_fetch", failing)
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    assert loc.locate(install=True).source == "system"
