"""Dateien, Ordner und Internetadressen im Standardprogramm des Systems öffnen."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from ..proc import clean_child_environment


def open_path(path: Path | str) -> bool:
    clean_child_environment()
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def open_url(url: str) -> bool:
    clean_child_environment()
    return QDesktopServices.openUrl(QUrl(url))
