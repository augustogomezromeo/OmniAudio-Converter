# OmniAudio-Converter

**English** · [Español](README.es.md)

Open-source tool to convert YouTube links or local media files into custom audio formats (MP3, M4A, M4B, etc.) with full bitrate (kbps) and sample rate (Hz) control.

[![CI](https://github.com/augustogomezromeo/OmniAudio-Converter/actions/workflows/ci.yml/badge.svg)](https://github.com/augustogomezromeo/OmniAudio-Converter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Status: in development](https://img.shields.io/badge/status-in%20development-orange)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey)

> [!WARNING]
> **Work in progress.** Converting **local files** works today (install from source, see below). YouTube links, chapters, trimming, normalization and the desktop app are still in development. Options marked *planned* may change. See the [roadmap](docs/ROADMAP.md).

---

## Features

- **Two input types:** a YouTube link of any length (tested target: videos of 15+ hours), or any local audio/video file that FFmpeg can read.
- **Your choice of output:** format, bitrate (kbps) and sample rate (Hz).
- **Fast by design:** downloads only the audio stream, skips re-encoding when it isn't needed, and resumes interrupted downloads (see [Performance](#performance)).
- **Metadata and cover art:** title, artist/channel, date and the video thumbnail are embedded as tags and cover image.
- **Chapters:** YouTube chapters (or chapters in a local file) are embedded as M4B/M4A chapter markers, or the output is split into one file per chapter.
- **Trimming:** convert only a time range (`--start` / `--end`). For YouTube, only that range is downloaded.
- **Loudness normalization:** optional EBU R128 normalization with FFmpeg `loudnorm`.
- **FFmpeg included:** downloaded automatically the first time (see [FFmpeg](#ffmpeg)). A system FFmpeg can still be used.
- **CLI first, desktop GUI next:** a command-line tool now, and a native desktop app (Qt) built on the same core later.
- **Runs locally:** your files never leave your computer. There is no server.

## Supported formats

| Format | Codec | Bitrate | Sample rates | Notes |
|---|---|---|---|---|
| `mp3` | MP3 (LAME) | 32–320 kbps in fixed steps (8–160 below 32 kHz) | 8 000–48 000 Hz | Most compatible. Constant bitrate |
| `m4a` | AAC-LC | 16–512 kbps | 8 000–96 000 Hz | Copied without re-encoding when the source is already AAC |
| `m4b` | AAC-LC | 16–512 kbps | 8 000–96 000 Hz | Audiobook container. Copied without re-encoding when the source is already AAC |
| `aac` | AAC-LC (ADTS) | 16–512 kbps | 8 000–96 000 Hz | Raw AAC stream |
| `opus` | Opus | 6–510 kbps (VBR target) | 8 000–48 000 Hz | Best quality per kbps. Opus works at 48 kHz internally |
| `ogg` | Vorbis | 32–500 kbps (VBR target) | 8 000–192 000 Hz | |
| `flac` | FLAC | Lossless | 8 000–192 000 Hz | 16 or 24-bit |
| `wav` | PCM | Lossless (uncompressed) | 8 000–192 000 Hz | 16 or 24-bit |

The tool checks your bitrate, sample rate and bit depth against what the codec supports and, when a value is not valid, suggests the closest one. `omniaudio formats` prints this table.

**Defaults:** without `-b`/`-r`, OmniAudio keeps the source sample rate when the format allows it (otherwise it picks the closest valid one) and uses a sensible default bitrate. When the source codec already matches the target and nothing changes, the audio is **copied without re-encoding**: no quality loss, and it takes seconds even for very long files. Use `--no-copy` to always re-encode.

## Installation

Not on PyPI yet. Until the first release you can install the current version from GitHub (needs Python 3.11+ and [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/)):

```bash
uv tool install git+https://github.com/augustogomezromeo/OmniAudio-Converter
# or
pipx install git+https://github.com/augustogomezromeo/OmniAudio-Converter
```

Planned: `pipx install omniaudio-converter` from PyPI, and standalone executables for **Linux, Windows and macOS** (FFmpeg bundled, no Python needed) on the [Releases](https://github.com/augustogomezromeo/OmniAudio-Converter/releases) page.

## Usage

```bash
# Local file → MP3, 192 kbps, 44.1 kHz
omniaudio convert ./lecture.mkv -f mp3 -b 192k -r 44100

# AAC file → M4B audiobook (copied without re-encoding: takes seconds)
omniaudio convert ./talk.m4a -f m4b

# FLAC → Opus 96 kbps (Opus always uses 48 kHz)
omniaudio convert ./album-track.flac -f opus -b 96k

# 24-bit WAV, into another folder and with a custom name
omniaudio convert ./input.flac -f wav --bit-depth 24 -o ./music/ --name "My Track"

# List formats and their valid ranges
omniaudio formats
```

Planned for the next phases:

```bash
# YouTube → MP3
omniaudio convert "https://www.youtube.com/watch?v=VIDEO_ID" -f mp3 -b 192k

# 15-hour video → M4B audiobook with chapters
omniaudio convert "https://youtu.be/VIDEO_ID" -f m4b --chapters embed

# One file per chapter, only from 00:10:00 to 01:00:00, normalized
omniaudio convert "https://youtu.be/VIDEO_ID" -f mp3 --chapters split --start 00:10:00 --end 01:00:00 --normalize
```

| Option | Description |
|---|---|
| `-f, --format` | Output format: `mp3`, `m4a`, `m4b`, `aac`, `opus`, `ogg`, `flac`, `wav` (default `mp3`) |
| `-b, --bitrate` | Bitrate for lossy formats, for example `128k` or `320k` |
| `-r, --sample-rate` | Sample rate, for example `44100`, `48000` or `44.1k` |
| `--bit-depth` | Bit depth for `flac`/`wav`: `16` or `24` |
| `-o, --output` | Output folder (default: next to the input) |
| `--name` | Output file name (default: the input's name) |
| `--no-copy` | Always re-encode, even when copying would be possible |
| `-y, --overwrite` | Replace the output file if it exists |
| `-q, --quiet` | Hide the progress bar |
| `--chapters` *(planned)* | `embed`, `split` or `none` |
| `--start`, `--end` *(planned)* | Trim range (`HH:MM:SS` or seconds) |
| `--normalize` *(planned)* | Loudness normalization (EBU R128) |
| `--no-metadata`, `--no-cover` *(planned)* | Turn off tag or cover embedding |

The output file only appears once it is complete: if a conversion fails or you press Ctrl+C, no half-written file is left behind. Tags (title, artist…) from the source are kept.

## FFmpeg

OmniAudio needs FFmpeg and finds it in this order:

1. The `OMNIAUDIO_FFMPEG` environment variable (path to an `ffmpeg` binary; `ffprobe` is expected next to it, or set `OMNIAUDIO_FFPROBE`).
2. The copy bundled in the standalone executables (planned).
3. The **managed build** OmniAudio downloads to your user data folder. On **Linux and Windows** it is downloaded automatically the first time you convert something (about 60 MB on Linux, 180 MB on Windows), or on demand with `omniaudio ffmpeg install`. It is a pinned [BtbN](https://github.com/BtbN/FFmpeg-Builds) LGPL build, checked against its SHA-256 checksum.
4. `ffmpeg` on your `PATH`. On **macOS** this is the option for now: run `brew install ffmpeg-full` (OmniAudio finds it automatically). Homebrew's plain `ffmpeg` formula works too, but it has no Vorbis encoder, so `ogg` output won't be available.

`omniaudio ffmpeg info` shows which FFmpeg is used and whether it has every encoder needed.

## Performance

Almost all the time goes to two things: downloading the audio and encoding it with FFmpeg (written in C). OmniAudio speeds up both:

1. **Audio only.** It downloads only YouTube's audio stream (`bestaudio`), never the video.
2. **Parallel and resumable downloads.** It downloads several fragments at once and retries automatically. An interrupted download of a 15-hour video picks up where it stopped.
3. **Downloads only what you trim.** With `--start` / `--end`, it fetches only that range.
4. **No re-encoding when it isn't needed.** If the source codec already matches the target (for example YouTube AAC → `.m4a`/`.m4b`) and you don't change the bitrate or sample rate, the audio is copied into the new file without re-encoding. That takes seconds, even for very long files.
5. **Parallel encoding of long files** (planned). It splits long inputs into segments, encodes them on all CPU cores and joins the results.

## Architecture

```
src/omniaudio/
├── core/      # UI-agnostic engine: formats, FFmpeg/yt-dlp wrappers, pipeline, progress events
├── cli/       # Command-line interface (Typer + Rich)
└── gui/       # Desktop app (PySide6 / Qt) — planned
```

The `core` package knows nothing about the interface. The CLI and the GUI both call the same pipeline and listen to the same progress events.

**Built with:** [Python](https://www.python.org/) · [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Typer](https://typer.tiangolo.com/) · [Rich](https://github.com/Textualize/rich) · [Mutagen](https://github.com/quodlibet/mutagen) · [PySide6](https://doc.qt.io/qtforpython-6/)

## Development

Requirements: [uv](https://docs.astral.sh/uv/) and Git. uv installs the right Python version for you (3.11 or newer).

```bash
git clone https://github.com/augustogomezromeo/OmniAudio-Converter.git
cd OmniAudio-Converter
uv sync                         # create .venv and install the project + dev tools
uv run pre-commit install       # run lint/format/type checks on every commit
uv run omniaudio --help         # run the CLI from source
```

| Task | Command |
|---|---|
| Tests | `uv run pytest` |
| Tests with coverage | `uv run pytest --cov` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| Type-check (strict) | `uv run mypy` |
| All pre-commit hooks | `uv run pre-commit run --all-files` |
| Build wheel + sdist | `uv build` |

CI runs lint, type-check and tests on Linux, Windows and macOS for every pull request. `omniaudio.core` must never import from the CLI or the GUI, and a test enforces this.

## Contributing

The project uses **GitHub Flow**:

- `main` always works. Nobody commits to it directly.
- Each change is made on a short-lived branch from `main`, named by type:
  `feat/…` (new feature) · `fix/…` (bug fix) · `perf/…` (performance) · `docs/…` (documentation) · `chore/…` (tooling, CI, dependencies) · `refactor/…` · `test/…`
- Changes reach `main` through a **pull request**, which is squash-merged once CI passes.
- Commit messages and PR titles follow [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(cli): add --chapters split`.
- Releases are git tags that follow [Semantic Versioning](https://semver.org/) (`v0.1.0`, `v1.0.0`…).

Issues and pull requests are welcome. Please write them in English.

## Roadmap

| Phase | Goal |
|---|---|
| 0 | Repository setup: docs, license, roadmap |
| 1 | Project scaffold: packaging, lint, tests, CI on Linux/Windows/macOS |
| 2 | Local file conversion: formats, bundled FFmpeg, progress, copying without re-encoding |
| 3 | YouTube input: audio-only, resumable, very long videos |
| 4 | Metadata, cover art, chapters, trimming, normalization |
| 5 | Performance: parallel segmented encoding and benchmarks |
| 6 | Desktop GUI (PySide6) |
| 7 | Standalone executables, PyPI release, `v1.0.0` |

See [docs/ROADMAP.md](docs/ROADMAP.md) for the full checklist.

## Legal

Use this tool only for content you own or have permission to download, and follow [YouTube's Terms of Service](https://www.youtube.com/t/terms) and the copyright laws of your country. The authors are not responsible for misuse.

## License

[MIT](LICENSE) © 2026 Augusto Gomez Romeo.

Bundled third-party software keeps its own license:
- **FFmpeg** is used as a separate program, never linked into OmniAudio. The managed build is an **LGPL v3** build by [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds); its license file is installed next to it. FFmpeg's source code is available at [ffmpeg.org](https://ffmpeg.org/legal.html).
- **yt-dlp** is released under the [Unlicense](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE).
