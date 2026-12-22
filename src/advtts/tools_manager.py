"""Verwaltung externer Hilfsprogramme als lokale Abhängigkeiten.

LibreOffice (für alte .doc-Dateien) wird – falls nicht bereits installiert –
ohne Systeminstallation und ohne Administratorrechte bereitgestellt:
Das offizielle MSI-Paket wird heruntergeladen und per „administrativer
Installation“ (msiexec /a) nur entpackt, in den Werkzeugordner im Datenverzeichnis (tools\\libreoffice).
"""
from __future__ import annotations

import logging
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Callable

from . import APP_SLUG, APP_VERSION, paths
from .i18n import tr
from .proc import hidden_popen_kwargs

log = logging.getLogger(__name__)

LO_BASE = "https://download.documentfoundation.org/libreoffice/stable/"
UA = {"User-Agent": f"{APP_SLUG}/{APP_VERSION}"}


def libreoffice_dir() -> Path:
    return paths.tools_dir() / "libreoffice"


def find_managed_soffice() -> Path | None:
    base = libreoffice_dir()
    if not base.exists():
        return None
    for p in base.rglob("soffice.exe"):
        if p.parent.name.lower() == "program":
            return p
    return None


def latest_libreoffice_version() -> str:
    with urllib.request.urlopen(urllib.request.Request(LO_BASE, headers=UA), timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    versions = sorted({v for v in re.findall(r'href="(\d+\.\d+\.\d+)/"', html)}, key=lambda v: tuple(int(x) for x in v.split(".")))
    if not versions:
        raise RuntimeError(tr("Keine LibreOffice-Version auf dem Downloadserver gefunden."))
    return versions[-1]


def install_libreoffice(progress: Callable[[int, int, str], None] | None = None, cancelled: Callable[[], bool] | None = None) -> Path:
    if sys.platform != "win32":
        raise RuntimeError(tr("Die automatische LibreOffice-Bereitstellung ist nur unter Windows verfügbar."))
    ver = latest_libreoffice_version()
    url = f"{LO_BASE}{ver}/win/x86_64/LibreOffice_{ver}_Win_x86-64.msi"
    log.info("LibreOffice %s wird heruntergeladen: %s", ver, url)
    tmpd = Path(tempfile.mkdtemp(prefix="lo_", dir=paths.temp_root()))
    msi = tmpd / "lo.msi"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(msi, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            last = 0.0
            while True:
                if cancelled and cancelled():
                    raise RuntimeError(tr("Abgebrochen"))
                buf = r.read(1024 * 1024)
                if not buf:
                    break
                f.write(buf)
                done += len(buf)
                if progress and time.monotonic() - last > 0.3:
                    progress(done, total, f"LibreOffice {ver}")
                    last = time.monotonic()
        target = libreoffice_dir()
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True, exist_ok=True)
        if progress:
            progress(0, 0, tr("LibreOffice wird entpackt …"))
        # Als fertige Kommandozeile übergeben: msiexec erwartet PROPERTY="Wert mit Leerzeichen"
        cmd = f'msiexec /a "{msi}" /qn TARGETDIR="{target}" /L*v "{tmpd / "msi.log"}"'
        log.info("Entpacke: %s", cmd)
        res = subprocess.run(cmd, capture_output=True, timeout=1800, **hidden_popen_kwargs())
        if res.returncode not in (0, 3010):
            tail = ""
            try:
                tail = (tmpd / "msi.log").read_text(encoding="utf-16", errors="replace")[-3000:]
            except Exception:
                pass
            raise RuntimeError(tr("Entpacken von LibreOffice fehlgeschlagen (Code {code}). {tail}", code=res.returncode, tail=tail))
        soffice = find_managed_soffice()
        if soffice is None:
            raise RuntimeError(tr("LibreOffice wurde entpackt, aber soffice.exe wurde nicht gefunden."))
        # Kopie des MSI im Zielordner ist unnötig
        for f in target.glob("*.msi"):
            f.unlink(missing_ok=True)
        log.info("LibreOffice bereit: %s", soffice)
        return soffice
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
