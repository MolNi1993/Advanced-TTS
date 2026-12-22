"""Eingangsordner für Dateien, die ein gekoppeltes Gerät sendet.

Jede Datei bekommt einen eigenen Unterordner, damit ihr Name (und damit der Name der MP3) erhalten bleibt.
"""
from __future__ import annotations

import logging
import secrets
import shutil
from pathlib import Path

from .. import paths
from ..jobs.output import sanitize_filename

log = logging.getLogger(__name__)


def root() -> Path:
    p = paths.data_dir() / "remote" / "inbox"
    p.mkdir(parents=True, exist_ok=True)
    return p


def new_target(name: str) -> Path:
    """Freier Zielpfad für einen (nicht vertrauenswürdigen) Dateinamen."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    ext = Path(base).suffix.lower()
    stem = sanitize_filename(base[: len(base) - len(ext)] if ext else base, "Dokument")
    d = root() / secrets.token_hex(6)
    d.mkdir()
    return d / f"{stem}{ext}"


def discard(path: Path | None) -> None:
    """Löscht eine gesendete Datei samt Unterordner. Andere Pfade bleiben unberührt."""
    if path is None:
        return
    try:
        folder = path.resolve().parent
        if folder.parent == root().resolve():
            shutil.rmtree(folder, ignore_errors=True)
    except OSError:
        pass


def clear() -> None:
    """Reste früherer Sitzungen entfernen (die Warteschlange beginnt bei jedem Start leer)."""
    n = 0
    for d in root().iterdir():
        shutil.rmtree(d, ignore_errors=True)
        n += 1
    if n:
        log.info("Eingangsordner des Fernzugriffs geleert (%d Einträge)", n)
