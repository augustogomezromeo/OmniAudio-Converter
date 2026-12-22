# OmniAudio-Converter

[English](README.md) · **Español**

Herramienta open-source para convertir links de YouTube o archivos multimedia locales a formatos de audio a medida (MP3, M4A, M4B, etc.), con control total del bitrate (kbps) y del sample rate (Hz).

[![CI](https://github.com/augustogomezromeo/OmniAudio-Converter/actions/workflows/ci.yml/badge.svg)](https://github.com/augustogomezromeo/OmniAudio-Converter/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Estado: en desarrollo](https://img.shields.io/badge/status-in%20development-orange)
![Plataformas](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey)

> [!WARNING]
> **En desarrollo.** La conversión de **archivos locales** ya funciona (se instala desde el código fuente, ver abajo). Los links de YouTube, los capítulos, el recorte, la normalización y la app de escritorio todavía están en desarrollo. Las opciones marcadas como *planificada* pueden cambiar. Mirá el [roadmap](docs/ROADMAP.md).

---

## Funcionalidades

- **Dos tipos de entrada:** un link de YouTube de cualquier duración (el objetivo es soportar videos de más de 15 horas) o cualquier archivo local de audio o video que FFmpeg pueda leer.
- **Salida a elección:** formato, bitrate (kbps) y sample rate (Hz).
- **Rápida por diseño:** descarga solo el stream de audio, no recodifica si no hace falta y retoma las descargas cortadas (ver [Rendimiento](#rendimiento)).
- **Metadata y portada:** título, artista/canal, fecha y el thumbnail del video quedan embebidos como tags y como imagen de portada.
- **Capítulos:** los capítulos de YouTube (o los de un archivo local) se embeben como marcadores en M4B/M4A, o la salida se divide en un archivo por capítulo.
- **Recorte:** convierte solo un rango de tiempo (`--start` / `--end`). En YouTube descarga solo ese tramo.
- **Normalización de volumen:** opcional, según EBU R128, con el filtro `loudnorm` de FFmpeg.
- **FFmpeg incluido:** se descarga solo la primera vez (ver [FFmpeg](#ffmpeg)). Igual se puede usar el FFmpeg del sistema.
- **Primero CLI, después GUI de escritorio:** ahora una herramienta de terminal, y más adelante una app de escritorio nativa (Qt) sobre el mismo núcleo.
- **Funciona en tu máquina:** tus archivos nunca salen de tu computadora. No hay servidor.

## Formatos soportados

| Formato | Códec | Bitrate | Sample rates | Notas |
|---|---|---|---|---|
| `mp3` | MP3 (LAME) | 32–320 kbps en valores fijos (8–160 por debajo de 32 kHz) | 8 000–48 000 Hz | El más compatible. Bitrate constante |
| `m4a` | AAC-LC | 16–512 kbps | 8 000–96 000 Hz | Se copia sin recodificar cuando el origen ya es AAC |
| `m4b` | AAC-LC | 16–512 kbps | 8 000–96 000 Hz | Contenedor de audiolibro. Se copia sin recodificar cuando el origen ya es AAC |
| `aac` | AAC-LC (ADTS) | 16–512 kbps | 8 000–96 000 Hz | Stream AAC crudo |
| `opus` | Opus | 6–510 kbps (objetivo VBR) | 8 000–48 000 Hz | La mejor calidad por kbps. Opus trabaja a 48 kHz por dentro |
| `ogg` | Vorbis | 32–500 kbps (objetivo VBR) | 8 000–192 000 Hz | |
| `flac` | FLAC | Sin pérdida | 8 000–192 000 Hz | 16 o 24 bits |
| `wav` | PCM | Sin pérdida (sin comprimir) | 8 000–192 000 Hz | 16 o 24 bits |

La herramienta controla que el bitrate, el sample rate y la profundidad de bits sean válidos para el códec y, si un valor no lo es, sugiere el más cercano. `omniaudio formats` muestra esta tabla.

**Valores por defecto:** sin `-b`/`-r`, OmniAudio mantiene el sample rate del origen si el formato lo permite (si no, elige el válido más cercano) y usa un bitrate razonable. Cuando el códec de origen ya coincide con el pedido y no cambia nada, el audio se **copia sin recodificar**: no pierde calidad y tarda segundos, incluso con archivos muy largos. Con `--no-copy` siempre recodifica.

## Instalación

Todavía no está en PyPI. Hasta la primera versión podés instalar la versión actual desde GitHub (necesitás Python 3.11 o más nuevo y [uv](https://docs.astral.sh/uv/) o [pipx](https://pipx.pypa.io/)):

```bash
uv tool install git+https://github.com/augustogomezromeo/OmniAudio-Converter
# o
pipx install git+https://github.com/augustogomezromeo/OmniAudio-Converter
```

Planificado: `pipx install omniaudio-converter` desde PyPI, y ejecutables independientes para **Linux, Windows y macOS** (con FFmpeg incluido y sin necesidad de Python) en la página de [Releases](https://github.com/augustogomezromeo/OmniAudio-Converter/releases).

## Uso

```bash
# Archivo local → MP3, 192 kbps, 44,1 kHz
omniaudio convert ./clase.mkv -f mp3 -b 192k -r 44100

# Archivo AAC → audiolibro M4B (se copia sin recodificar: tarda segundos)
omniaudio convert ./charla.m4a -f m4b

# FLAC → Opus 96 kbps (Opus siempre usa 48 kHz)
omniaudio convert ./tema.flac -f opus -b 96k

# WAV de 24 bits, en otra carpeta y con otro nombre
omniaudio convert ./entrada.flac -f wav --bit-depth 24 -o ./musica/ --name "Mi Tema"

# Listar formatos y sus rangos válidos
omniaudio formats
```

Planificado para las próximas fases:

```bash
# YouTube → MP3
omniaudio convert "https://www.youtube.com/watch?v=VIDEO_ID" -f mp3 -b 192k

# Video de 15 horas → audiolibro M4B con capítulos
omniaudio convert "https://youtu.be/VIDEO_ID" -f m4b --chapters embed

# Un archivo por capítulo, solo de 00:10:00 a 01:00:00, normalizado
omniaudio convert "https://youtu.be/VIDEO_ID" -f mp3 --chapters split --start 00:10:00 --end 01:00:00 --normalize
```

| Opción | Descripción |
|---|---|
| `-f, --format` | Formato de salida: `mp3`, `m4a`, `m4b`, `aac`, `opus`, `ogg`, `flac`, `wav` (por defecto `mp3`) |
| `-b, --bitrate` | Bitrate para formatos con pérdida, por ejemplo `128k` o `320k` |
| `-r, --sample-rate` | Sample rate, por ejemplo `44100`, `48000` o `44.1k` |
| `--bit-depth` | Profundidad de bits para `flac`/`wav`: `16` o `24` |
| `-o, --output` | Carpeta de salida (por defecto, la del archivo de entrada) |
| `--name` | Nombre del archivo de salida (por defecto, el de la entrada) |
| `--no-copy` | Siempre recodifica, aunque se pueda copiar |
| `-y, --overwrite` | Reemplaza el archivo de salida si ya existe |
| `-q, --quiet` | Oculta la barra de progreso |
| `--chapters` *(planificada)* | `embed`, `split` o `none` |
| `--start`, `--end` *(planificada)* | Rango de recorte (`HH:MM:SS` o segundos) |
| `--normalize` *(planificada)* | Normalización de volumen (EBU R128) |
| `--no-metadata`, `--no-cover` *(planificada)* | Desactivan los tags o la portada |

El archivo de salida aparece recién cuando está completo: si una conversión falla o apretás Ctrl+C, no queda ningún archivo a medio escribir. Los tags del origen (título, artista…) se mantienen.

## FFmpeg

OmniAudio necesita FFmpeg y lo busca en este orden:

1. La variable de entorno `OMNIAUDIO_FFMPEG` (ruta a un binario `ffmpeg`; `ffprobe` tiene que estar al lado, o se indica con `OMNIAUDIO_FFPROBE`).
2. La copia incluida en los ejecutables independientes (planificado).
3. El **build administrado** que OmniAudio descarga en tu carpeta de datos de usuario. En **Linux y Windows** se descarga solo la primera vez que convertís algo (unos 60 MB en Linux y 180 MB en Windows), o cuando quieras con `omniaudio ffmpeg install`. Es un build LGPL de [BtbN](https://github.com/BtbN/FFmpeg-Builds) con versión fija, verificado con su checksum SHA-256.
4. `ffmpeg` en tu `PATH`. En **macOS**, por ahora, esta es la opción: corré `brew install ffmpeg-full` (OmniAudio lo encuentra solo). La fórmula `ffmpeg` común de Homebrew también sirve, pero no trae el encoder de Vorbis, así que no vas a poder generar `ogg`.

`omniaudio ffmpeg info` muestra qué FFmpeg se está usando y si tiene todos los encoders necesarios.

## Rendimiento

Casi todo el tiempo se va en dos cosas: descargar el audio y codificarlo con FFmpeg (escrito en C). OmniAudio acelera las dos:

1. **Solo audio.** Descarga únicamente el stream de audio de YouTube (`bestaudio`), nunca el video.
2. **Descargas en paralelo y reanudables.** Baja varios fragmentos a la vez y reintenta sola. Si se corta la descarga de un video de 15 horas, sigue desde donde quedó.
3. **Descarga solo lo que recortás.** Con `--start` / `--end`, baja solo ese tramo.
4. **No recodifica si no hace falta.** Si el códec de origen ya coincide con el pedido (por ejemplo AAC de YouTube → `.m4a`/`.m4b`) y no cambiás bitrate ni sample rate, el audio se copia al archivo nuevo sin recodificarlo. Tarda segundos, incluso con archivos muy largos.
5. **Codificación en paralelo de archivos largos** (planificado). Divide los archivos largos en segmentos, los codifica con todos los núcleos del CPU y después los une.

## Arquitectura

```
src/omniaudio/
├── core/      # Motor independiente de la interfaz: formatos, wrappers de FFmpeg/yt-dlp, pipeline, eventos de progreso
├── cli/       # Interfaz de línea de comandos (Typer + Rich)
└── gui/       # App de escritorio (PySide6 / Qt), planificada
```

El paquete `core` no sabe nada de la interfaz. La CLI y la GUI llaman al mismo pipeline y escuchan los mismos eventos de progreso.

**Hecho con:** [Python](https://www.python.org/) · [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Typer](https://typer.tiangolo.com/) · [Rich](https://github.com/Textualize/rich) · [Mutagen](https://github.com/quodlibet/mutagen) · [PySide6](https://doc.qt.io/qtforpython-6/)

## Desarrollo

Requisitos: [uv](https://docs.astral.sh/uv/) y Git. uv instala solo la versión de Python que hace falta (3.11 o más nueva).

```bash
git clone https://github.com/augustogomezromeo/OmniAudio-Converter.git
cd OmniAudio-Converter
uv sync                         # crea .venv e instala el proyecto y las herramientas de desarrollo
uv run pre-commit install       # corre lint, formato y chequeo de tipos en cada commit
uv run omniaudio --help         # corre la CLI desde el código fuente
```

| Tarea | Comando |
|---|---|
| Tests | `uv run pytest` |
| Tests con cobertura | `uv run pytest --cov` |
| Lint | `uv run ruff check .` |
| Formato | `uv run ruff format .` |
| Chequeo de tipos (estricto) | `uv run mypy` |
| Todos los hooks de pre-commit | `uv run pre-commit run --all-files` |
| Construir wheel y sdist | `uv build` |

El CI corre lint, chequeo de tipos y tests en Linux, Windows y macOS en cada pull request. `omniaudio.core` nunca puede importar nada de la CLI ni de la GUI, y hay un test que lo controla.

## Cómo contribuir

El proyecto usa **GitHub Flow**:

- `main` siempre funciona. Nadie commitea directo ahí.
- Cada cambio se hace en una rama corta que sale de `main` y se nombra según el tipo:
  `feat/…` (funcionalidad nueva) · `fix/…` (corrección) · `perf/…` (rendimiento) · `docs/…` (documentación) · `chore/…` (herramientas, CI, dependencias) · `refactor/…` · `test/…`
- Los cambios llegan a `main` por **pull request**, que se mergea con squash cuando pasa el CI.
- Los mensajes de commit y los títulos de PR siguen [Conventional Commits](https://www.conventionalcommits.org/), por ejemplo `feat(cli): add --chapters split`.
- Cada versión es un tag de git que sigue [Semantic Versioning](https://semver.org/) (`v0.1.0`, `v1.0.0`…).

Issues y pull requests son bienvenidos. Por favor, escribilos en inglés.

## Roadmap

| Fase | Objetivo |
|---|---|
| 0 | Setup del repositorio: documentación, licencia, roadmap |
| 1 | Estructura del proyecto: empaquetado, lint, tests, CI en Linux/Windows/macOS |
| 2 | Conversión de archivos locales: formatos, FFmpeg incluido, progreso, copia sin recodificar |
| 3 | Entrada desde YouTube: solo audio, reanudable, videos muy largos |
| 4 | Metadata, portada, capítulos, recorte, normalización |
| 5 | Rendimiento: codificación segmentada en paralelo y benchmarks |
| 6 | GUI de escritorio (PySide6) |
| 7 | Ejecutables independientes, publicación en PyPI, `v1.0.0` |

El checklist completo está en [docs/ROADMAP.md](docs/ROADMAP.md).

## Aviso legal

Usá esta herramienta solo con contenido que te pertenezca o que tengas permiso para descargar, y respetá los [Términos de Servicio de YouTube](https://www.youtube.com/t/terms) y las leyes de derechos de autor de tu país. Los autores no se hacen responsables por el mal uso.

## Licencia

[MIT](LICENSE) © 2026 Augusto Gomez Romeo.

El software de terceros que se incluye mantiene su propia licencia:
- **FFmpeg** se usa como un programa aparte y nunca se enlaza con OmniAudio. El build administrado es un build **LGPL v3** de [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds); su archivo de licencia se instala junto a él. El código fuente de FFmpeg está en [ffmpeg.org](https://ffmpeg.org/legal.html).
- **yt-dlp** se publica bajo la [Unlicense](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE).
