"""File-name helpers that behave the same on Linux, Windows and macOS."""

import re

_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
MAX_NAME_LENGTH = 200


def sanitize_filename(name: str, *, fallback: str = "audio") -> str:
    """Make ``name`` safe to use as a file name (without extension) on every OS."""
    cleaned = _INVALID_CHARS.sub("_", name)
    cleaned = " ".join(cleaned.split())  # collapse whitespace
    cleaned = cleaned.strip(" .")  # Windows drops trailing dots/spaces
    cleaned = cleaned[:MAX_NAME_LENGTH].rstrip(" .")
    if not cleaned:
        return fallback
    if cleaned.split(".")[0].upper() in _WINDOWS_RESERVED:
        cleaned = f"_{cleaned}"
    return cleaned
