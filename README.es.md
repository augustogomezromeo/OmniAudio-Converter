# OmniAudio-Converter

[English](README.md) · **Español**

Herramienta open-source para convertir links de YouTube o archivos multimedia locales a formatos de audio a medida (MP3, M4A, M4B, etc.), con control total del bitrate (kbps) y del sample rate (Hz).

[![CI](https://github.com/augustogomezromeo/OmniAudio-Converter/actions/workflows/ci.yml/badge.svg)](https://github.com/augustogomezromeo/OmniAudio-Converter/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Estado: en desarrollo](https://img.shields.io/badge/status-in%20development-orange)
![Plataformas](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey)

> [!WARNING]
> **En desarrollo.** Todavía no hay ninguna versión publicada. Los comandos y opciones de abajo muestran la interfaz planificada y pueden cambiar. Mirá el [roadmap](docs/ROADMAP.md).

---

## Funcionalidades

- **Dos tipos de entrada:** un link de YouTube de cualquier duración (el objetivo es soportar videos de más de 15 horas) o cualquier archivo local de audio o video que FFmpeg pueda leer.
- **Salida a elección:** formato, bitrate (kbps) y sample rate (Hz).
- **Rápida por diseño:** descarga solo el stream de audio, no recodifica si no hace falta y retoma las descargas cortadas (ver [Rendimiento](#rendimiento)).
- **Metadata y portada:** título, artista/canal, fecha y el thumbnail del video quedan embebidos como tags y como imagen de portada.
- **Capítulos:** los capítulos de YouTube (o los de un archivo local) se embeben como marcadores en M4B/M4A, o la salida se divide en un archivo por capítulo.
- **Recorte:** convierte solo un rango de tiempo (`--start` / `--end`). En YouTube descarga solo ese tramo.
- **Normalización de volumen:** opcional, según EBU R128, con el filtro `loudnorm` de FFmpeg.
- **FFmpeg incluido:** no hace falta instalarlo a mano. Igual se puede usar el FFmpeg del sistema.
- **Primero CLI, después GUI de escritorio:** ahora una herramienta de terminal, y más adelante una app de escritorio nativa (Qt) sobre el mismo núcleo.
- **Funciona en tu máquina:** tus archivos nunca salen de tu computadora. No hay servidor.

## Formatos soportados

| Formato | Códec | Bitrate | Sample rates | Notas |
|---|---|---|---|---|
| `mp3` | MP3 (LAME) | 32–320 kbps (CBR) o VBR | 8 000–48 000 Hz | El más compatible |
| `m4a` | AAC-LC | 32–512 kbps | 8 000–96 000 Hz | Se remuxea sin recodificar cuando el origen ya es AAC |
| `m4b` | AAC-LC | 32–512 kbps | 8 000–96 000 Hz | Contenedor de audiolibro con marcadores de capítulo |
| `aac` | AAC-LC (ADTS) | 32–512 kbps | 8 000–96 000 Hz | Stream AAC crudo |
| `opus` | Opus | 6–510 kbps | 48 000 Hz (Opus siempre trabaja a 48 kHz por dentro) | La mejor calidad por kbps |
| `ogg` | Vorbis | ~45–500 kbps (según calidad) | 8 000–192 000 Hz | |
| `flac` | FLAC | Sin pérdida | 8 000–192 000 Hz | 16/24 bits |
| `wav` | PCM | Sin pérdida (sin comprimir) | 8 000–192 000 Hz | 16/24/32 bits |

La herramienta controla que el bitrate y el sample rate que elijas sean válidos para el códec y, si no lo son, sugiere el valor válido más cercano.

## Instalación

> Todavía no está disponible. Estas son las formas de instalación planificadas.

```bash
# Como herramienta de terminal aislada (Python 3.11+)
pipx install omniaudio-converter
# o
uv tool install omniaudio-converter
```

Se van a publicar ejecutables independientes para **Linux, Windows y macOS** (con FFmpeg incluido y sin necesidad de Python) en la página de [Releases](https://github.com/augustogomezromeo/OmniAudio-Converter/releases).

## Uso

> Interfaz planificada, puede cambiar.

```bash
# YouTube → MP3, 192 kbps, 44,1 kHz
omniaudio convert "https://www.youtube.com/watch?v=VIDEO_ID" -f mp3 -b 192k -r 44100

# Video de 15 horas → audiolibro M4B con capítulos (sin recodificar si el origen ya es AAC)
omniaudio convert "https://youtu.be/VIDEO_ID" -f m4b --chapters embed

# Un archivo por capítulo
omniaudio convert "https://youtu.be/VIDEO_ID" -f mp3 -b 128k --chapters split

# Archivo local → Opus 96 kbps, solo de 00:10:00 a 01:00:00, normalizado
omniaudio convert ./clase.mkv -f opus -b 96k --start 00:10:00 --end 01:00:00 --normalize

# Elegir carpeta y nombre del archivo de salida
omniaudio convert ./entrada.wav -f flac -o ./musica/ --name "Mi Tema"

# Listar formatos y sus rangos válidos
omniaudio formats
```

| Opción | Descripción |
|---|---|
| `-f, --format` | Formato de salida (`mp3`, `m4a`, `m4b`, `aac`, `opus`, `ogg`, `flac`, `wav`) |
| `-b, --bitrate` | Bitrate de destino, por ejemplo `128k` o `320k` (solo formatos con pérdida) |
| `-r, --sample-rate` | Sample rate de salida en Hz, por ejemplo `44100` o `48000` |
| `--chapters` | `embed`, `split` o `none` |
| `--start`, `--end` | Rango de recorte (`HH:MM:SS` o segundos) |
| `--normalize` | Normalización de volumen (EBU R128) |
| `--no-metadata`, `--no-cover` | Desactivan los tags o la portada |
| `-o, --output` | Carpeta de salida |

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
- **FFmpeg** se incluye como build **LGPL**. Su código fuente y su licencia están en [ffmpeg.org](https://ffmpeg.org/legal.html).
- **yt-dlp** se publica bajo la [Unlicense](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE).
