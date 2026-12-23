"""Ausgabe-Dateinamen: Bereinigung, Kollisionsbehandlung."""
from __future__ import annotations

import re
import sys
from pathlib import Path

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def shorten(name: str, max_bytes: int) -> str:
    """Linux begrenzt Dateinamen auf 255 Byte, nicht Zeichen (Kyrillisch 2, Chinesisch und Hindi 3 Byte je Zeichen)."""
    if sys.platform == "win32":
        return name
    return name.encode("utf-8", "ignore")[:max_bytes].decode("utf-8", "ignore").rstrip(". ")


def sanitize_filename(name: str, fallback: str = "Ausgabe") -> str:
    name = _INVALID.sub("_", name).strip().rstrip(". ")
    name = re.sub(r"\s+", " ", name)
    if not name:
        name = fallback
    if name.upper().split(".")[0] in _RESERVED:
        name = "_" + name
    return shorten(name[:150], 230)  # der Rest bleibt für „ (12).part.mp3“


def resolve_output(path: Path, policy: str) -> Path | None:
    """policy: overwrite | number | skip. Liefert None, wenn übersprungen werden soll."""
    if not path.exists():
        return path
    if policy == "overwrite":
        return path
    if policy == "skip":
        return None
    n = 2
    while True:
        cand = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not cand.exists():
            return cand
        n += 1
