# Roadmap

Each phase is delivered through one or more short-lived branches, merged into `main` by pull request (GitHub Flow). Check items off as they land on `main`.

## Phase 0 — Repository setup · `chore/project-setup`
- [x] README (English) + README.es.md (Spanish)
- [x] `.gitignore`
- [x] MIT `LICENSE`
- [x] This roadmap

## Phase 1 — Project scaffold · `chore/scaffold`
- [x] `pyproject.toml` managed with **uv** (Python ≥ 3.11), `src/` layout, `omniaudio` console entry point, `uv.lock` committed
- [x] Tooling: **ruff** (lint + format), **mypy** (strict), **pytest** (+ coverage)
- [x] `pre-commit` hooks
- [x] GitHub Actions CI: lint + type-check on Linux; tests on `ubuntu`, `windows`, `macos` with Python 3.11 and 3.15, plus 3.12–3.14 on Linux; one aggregate `CI OK` check
- [x] `omniaudio --version` / `--help` working (also `python -m omniaudio`)
- [x] Architecture test: `omniaudio.core` never imports CLI/GUI code
- [x] Branch protection on `main` (require PR + green `CI OK`, squash merges only)

## Phase 2 — Local file conversion · `feat/local-conversion`
- [x] `core/formats.py`: registry of formats → codec, encoder, muxer, valid bitrate / sample-rate / bit-depth values (MP3 bitrates depend on the sample rate)
- [x] `core/ffmpeg_locator.py`: resolution order `OMNIAUDIO_FFMPEG` env → bundled binary → managed build in the user data dir → automatic download → system `PATH`
- [x] Managed **LGPL** build (BtbN, pinned month-end autobuild, SHA-256 verified, only `ffmpeg`/`ffprobe`/license extracted) for Linux and Windows (x64, arm64)
- [x] `core/probe.py`: ffprobe wrapper (codec, duration, sample rate, bit depth, chapters, tags, cover vs real video)
- [x] `core/planner.py`: validation with suggestions, defaults, copy-or-encode decision (pure, unit-tested)
- [x] `core/transcode.py`: FFmpeg command builder, progress via `-progress pipe:1`, cancellation, SoX resampler when available
- [x] Copy without re-encoding (`-c:a copy`) when the source codec matches the target and nothing changes
- [x] Atomic output: written to `*.part` and renamed when complete, removed on failure/cancel
- [x] `core/events.py`: progress events + `CancelToken`, shared by CLI and GUI
- [x] CLI: `omniaudio convert <file>`, `omniaudio formats`, `omniaudio ffmpeg info|install`, Rich progress bars, Ctrl+C → exit 130
- [x] Tests: unit tests + integration tests with generated audio (FFmpeg `sine`/`lavfi`), required in CI on all OSes

## Phase 3 — YouTube input · `feat/youtube-source`
- [ ] `core/youtube.py`: yt-dlp used as a library, `bestaudio` only
- [ ] Resume (`continuedl`), retries, concurrent fragment downloads
- [ ] Info dict → title, uploader, date, thumbnail, chapters (for phase 4)
- [ ] Verify the current yt-dlp requirements for YouTube (e.g. an external JS runtime) and bundle/locate it like FFmpeg
- [ ] Manual test with a very long video (10–15 h): time, memory, resume after interruption
- [ ] Clear error messages (private/age-restricted/unavailable videos, network errors)

## Phase 4 — Metadata, chapters, trim, normalize · `feat/metadata-chapters`, `feat/trim-normalize`
- [ ] Tags + cover art for every format (Mutagen; ID3 for MP3, MP4 atoms for M4A/M4B, Vorbis comments for Opus/Ogg/FLAC)
- [ ] `--chapters embed`: chapter markers in M4B/M4A (FFmetadata), ID3 CHAP for MP3
- [ ] `--chapters split`: one file per chapter, numbered and tagged
- [ ] `--start` / `--end`: trim locally, and download only that range for YouTube (`download_ranges`)
- [ ] `--normalize`: single-pass `loudnorm` by default, `--normalize=two-pass` option
- [ ] Bitrate modes: MP3 VBR (`-q:a`), constant bitrate for Opus/Vorbis

## Phase 5 — Performance · `perf/parallel-encode`
- [ ] Benchmark suite (short, 1 h, 15 h inputs; per format)
- [ ] Segmented parallel encoding for long inputs (split → encode on N cores → concat)
- [ ] Verify no audible gaps at segment boundaries (especially MP3), make it opt-in or automatic depending on the results
- [ ] Overlap download and encoding where possible

## Phase 6 — Desktop GUI · `feat/gui`
- [ ] PySide6 main window: URL field + file picker + drag & drop
- [ ] Format / bitrate / sample-rate selectors driven by `core/formats.py` (only valid values shown)
- [ ] Chapters, trim and normalize options
- [ ] Progress bar, speed/ETA, cancel button; work runs in a `QThread`, never on the UI thread
- [ ] Remember last-used settings and output folder
- [ ] Entry point `omniaudio gui` (and its own executable in phase 7)

## Phase 7 — Packaging & release · `chore/release`
- [ ] macOS managed FFmpeg: build our own LGPL `ffmpeg`/`ffprobe` (arm64 + x64) in CI, since no trusted prebuilt LGPL macOS build exists
- [ ] Bump the pinned BtbN build (month-end builds are kept ~2 years upstream)
- [ ] PyInstaller builds for Linux, Windows, macOS in GitHub Actions, with FFmpeg (LGPL) bundled
- [ ] Third-party license notices included in the bundles
- [ ] Publish to PyPI (trusted publishing from GitHub Actions)
- [ ] GitHub Releases with changelog, tag `v1.0.0`

## Out of scope for v1 (ideas for later)
- Playlists / channels and batch conversion
- Additional sources supported by yt-dlp (SoundCloud, Vimeo…)
- Docker image for self-hosting
