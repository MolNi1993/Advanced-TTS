"""Verwaltung externer Hilfsprogramme als lokale Abhängigkeiten.

LibreOffice (für alte .doc-Dateien) wird – falls nicht bereits installiert –
ohne Systeminstallation und ohne Administratorrechte bereitgestellt:
Das offizielle MSI-Paket wird heruntergeladen und per „administrativer
Installation“ (msiexec /a) nur entpackt, in den Werkzeugordner im Datenverzeichnis (tools\\libreoffice).
Unter Linux wird das offizielle Archiv mit den .deb-Paketen geladen und deren Inhalt entpackt – das geht auf
jeder Distribution und braucht weder dpkg noch Administratorrechte.
"""
from __future__ import annotations

import io
import logging
import platform
import re
import shutil
import subprocess
import sys
import tarfile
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
    for p in base.rglob("soffice.exe" if sys.platform == "win32" else "soffice"):
        if p.parent.name.lower() == "program" and p.is_file():
            return p
    return None


def latest_libreoffice_version() -> str:
    with urllib.request.urlopen(urllib.request.Request(LO_BASE, headers=UA), timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    versions = sorted({v for v in re.findall(r'href="(\d+\.\d+\.\d+)/"', html)}, key=lambda v: tuple(int(x) for x in v.split(".")))
    if not versions:
        raise RuntimeError(tr("Keine LibreOffice-Version auf dem Downloadserver gefunden."))
    return versions[-1]


def _download_url(ver: str) -> str:
    if sys.platform == "win32":
        return f"{LO_BASE}{ver}/win/x86_64/LibreOffice_{ver}_Win_x86-64.msi"
    folder, name = {"x86_64": ("x86_64", "x86-64"), "aarch64": ("aarch64", "aarch64")}.get(platform.machine(), ("", ""))
    if sys.platform != "linux" or not folder:
        raise RuntimeError(tr("Die automatische LibreOffice-Bereitstellung ist auf diesem System nicht verfügbar."))
    return f"{LO_BASE}{ver}/deb/{folder}/LibreOffice_{ver}_Linux_{name}_deb.tar.gz"


def _deb_payload(deb: bytes) -> tarfile.TarFile:
    """Öffnet das Dateiarchiv (data.tar.*) eines .deb-Pakets. Ein .deb ist ein „ar“-Archiv mit 60 Byte langen Kopfzeilen."""
    pos = 8
    if deb[:8] != b"!<arch>\n":
        raise ValueError("kein .deb-Paket")
    while pos + 60 <= len(deb):
        name = deb[pos:pos + 16].decode("ascii", "replace").strip().rstrip("/")
        size = int(deb[pos + 48:pos + 58])
        pos += 60
        if name.startswith("data.tar"):
            return tarfile.open(fileobj=io.BytesIO(deb[pos:pos + size]), mode="r:*")
        pos += size + size % 2
    raise ValueError("data.tar fehlt im .deb-Paket")


def _only_opt(member: tarfile.TarInfo, dest: str) -> tarfile.TarInfo | None:
    """Nur das Programm selbst (/opt/libreoffice…) entpacken, ohne „/opt“; Menüeinträge und Verweise ins System entfallen."""
    name = member.name.removeprefix("./").lstrip("/")
    if not name.startswith("opt/"):
        return None
    return tarfile.data_filter(member.replace(name=name.removeprefix("opt/"), deep=False), dest)


def _unpack_debs(archive: Path, target: Path, cancelled: Callable[[], bool] | None) -> None:
    with tarfile.open(archive, "r:gz") as outer:
        for m in outer:
            if not m.isfile() or not m.name.endswith(".deb"):
                continue
            if cancelled and cancelled():
                raise RuntimeError(tr("Abgebrochen"))
            f = outer.extractfile(m)
            assert f is not None
            with _deb_payload(f.read()) as inner:
                inner.extractall(target, filter=_only_opt)


def _unpack_msi(msi: Path, target: Path, msi_log: Path) -> None:
    # Als fertige Kommandozeile übergeben: msiexec erwartet PROPERTY="Wert mit Leerzeichen"
    cmd = f'msiexec /a "{msi}" /qn TARGETDIR="{target}" /L*v "{msi_log}"'
    log.info("Entpacke: %s", cmd)
    res = subprocess.run(cmd, capture_output=True, timeout=1800, **hidden_popen_kwargs())
    if res.returncode not in (0, 3010):
        tail = ""
        try:
            tail = msi_log.read_text(encoding="utf-16", errors="replace")[-3000:]
        except Exception:
            pass
        raise RuntimeError(tr("Entpacken von LibreOffice fehlgeschlagen (Code {code}). {tail}", code=res.returncode, tail=tail))


def install_libreoffice(progress: Callable[[int, int, str], None] | None = None, cancelled: Callable[[], bool] | None = None) -> Path:
    ver = latest_libreoffice_version()
    url = _download_url(ver)
    log.info("LibreOffice %s wird heruntergeladen: %s", ver, url)
    tmpd = Path(tempfile.mkdtemp(prefix="lo_", dir=paths.temp_root()))
    package = tmpd / ("lo.msi" if sys.platform == "win32" else "lo.tar.gz")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(package, "wb") as f:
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
        if sys.platform == "win32":
            _unpack_msi(package, target, tmpd / "msi.log")
        else:
            try:
                _unpack_debs(package, target, cancelled)
            except (OSError, ValueError, tarfile.TarError) as e:
                log.exception("LibreOffice konnte nicht entpackt werden")
                raise RuntimeError(tr("Entpacken von LibreOffice fehlgeschlagen (Code {code}). {tail}", code=type(e).__name__, tail=e)) from e
        soffice = find_managed_soffice()
        if soffice is None:
            raise RuntimeError(tr("LibreOffice wurde entpackt, aber das Programm „soffice“ wurde nicht gefunden."))
        # Kopie des MSI im Zielordner ist unnötig
        for f in target.glob("*.msi"):
            f.unlink(missing_ok=True)
        log.info("LibreOffice bereit: %s", soffice)
        return soffice
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
