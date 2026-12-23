"""DOC-Import (altes binäres Word-Format) über LibreOffice im Headless-Modus.

Microsoft Word wird nicht benötigt. LibreOffice wird gesucht in:
1. Einstellung „libreoffice_path“,
2. mitgeliefertem bzw. von der App bereitgestelltem Ordner tools\\libreoffice,
3. üblichen Installationspfaden und PATH (Linux auch Flatpak).
Die .doc wird in ein temporäres Verzeichnis nach .docx konvertiert und dann
mit dem DOCX-Importer gelesen. Die Originaldatei wird nie verändert.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .. import paths
from ..proc import hidden_popen_kwargs, kill_tree
from ..i18n import tr
from .model import ExtractedDocument, ExtractionError

log = logging.getLogger(__name__)

_CONVERT_TIMEOUT = 180


def find_soffice(configured: str = "") -> Path | None:
    cands: list[Path] = []
    exe = "soffice.exe" if sys.platform == "win32" else "soffice"
    if configured:
        p = Path(configured)
        cands += [p, p / exe, p / "program" / exe]
    bt = paths.bundled_tools_dir()
    cands += [bt / "libreoffice" / "program" / exe, bt / "LibreOfficePortable" / "App" / "libreoffice" / "program" / exe]
    try:
        from ..tools_manager import find_managed_soffice

        managed = find_managed_soffice()
        if managed:
            cands.append(managed)
    except Exception:
        pass
    if sys.platform == "win32":
        for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
            base = os.environ.get(env)
            if base:
                cands.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
        try:
            import winreg  # type: ignore

            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\soffice.exe") as k:
                        cands.append(Path(winreg.QueryValueEx(k, "")[0]))
                except OSError:
                    pass
        except ImportError:
            pass
    for name in ("soffice", "soffice.exe", "libreoffice"):
        w = shutil.which(name)
        # LibreOffice aus dem Snap-Store darf versteckte Ordner im Benutzerordner nicht lesen, auch nicht den Datenordner
        if w and not w.startswith("/snap/"):
            cands.append(Path(w))
    if sys.platform == "linux":
        cands += sorted(Path("/opt").glob("libreoffice*/program/soffice"), reverse=True)  # Pakete von libreoffice.org
        flatpaks = "flatpak/exports/bin/org.libreoffice.LibreOffice"
        cands += [Path("/var/lib") / flatpaks, Path.home() / ".local" / "share" / flatpaks]
    for c in cands:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return None


def convert_with_libreoffice(src: Path, target_ext: str, soffice: Path, workdir: Path) -> Path:
    """Konvertiert src nach workdir/<stem>.<target_ext>. Liefert den Pfad."""
    profile = paths.data_dir() / "lo_profile"
    profile.mkdir(parents=True, exist_ok=True)
    # Kopie mit einfachem ASCII-Namen: vermeidet Probleme mit Sonderzeichen und schützt das Original
    work_src = workdir / f"input{src.suffix.lower()}"
    shutil.copy2(src, work_src)
    cmd = [
        str(soffice),
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--norestore",
        "--nologo",
        "--nodefault",
        "--nolockcheck",
        "--convert-to",
        target_ext,
        "--outdir",
        str(workdir),
        str(work_src),
    ]
    log.info("LibreOffice-Konvertierung: %s -> %s", src.suffix, target_ext)
    start = time.monotonic()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, **hidden_popen_kwargs())
    try:
        out, err = proc.communicate(timeout=_CONVERT_TIMEOUT)
    except subprocess.TimeoutExpired:
        kill_tree(proc.pid)
        raise ExtractionError(
            tr(
                "Die Konvertierung von „{name}“ mit LibreOffice hat zu lange gedauert (Zeitlimit {seconds} s). "
                "Möglicherweise ist die Datei kennwortgeschützt oder beschädigt.",
                name=src.name,
                seconds=_CONVERT_TIMEOUT,
            )
        )
    log.debug(
        "LibreOffice beendet nach %.1fs, Code %s, stdout=%r, stderr=%r",
        time.monotonic() - start,
        proc.returncode,
        out.decode("utf-8", "replace")[-500:],
        err.decode("utf-8", "replace")[-500:],
    )
    result = workdir / f"input.{target_ext.split(':')[0]}"
    if not result.exists() or result.stat().st_size == 0:
        raise ExtractionError(
            tr(
                "„{name}“ konnte nicht konvertiert werden. Die Datei ist möglicherweise beschädigt oder kennwortgeschützt.",
                name=src.name,
            ),
            f"LibreOffice Code {proc.returncode}; stderr: {err.decode('utf-8', 'replace')[-2000:]}",
        )
    return result


def _looks_like_doc(path: Path) -> str:
    with open(path, "rb") as f:
        head = f.read(8)
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "ole"
    if head.startswith(b"PK"):
        return "zip"
    if head.startswith(b"{\\rtf"):
        return "rtf"
    return "unknown"


def extract_doc(path: Path, soffice_hint: str = "") -> ExtractedDocument:
    from .extract_docx import extract_docx

    try:
        kind = _looks_like_doc(path)
    except OSError as e:
        raise ExtractionError(tr("„{name}“ konnte nicht gelesen werden.", name=path.name), repr(e)) from e
    if kind == "zip":
        # falsch benannte .docx
        doc = extract_docx(path)
        doc.fmt = "doc"
        doc.warnings.append(tr("Die .doc-Datei ist eigentlich im DOCX-Format und wurde direkt gelesen."))
        return doc
    if kind == "unknown":
        with open(path, "rb") as f:
            if not f.read(1):
                raise ExtractionError(tr("„{name}“ ist leer.", name=path.name))

    soffice = find_soffice(soffice_hint)
    if soffice is None:
        raise ExtractionError(
            tr(
                "Für .doc-Dateien wird LibreOffice benötigt, wurde aber nicht gefunden. "
                "Unter „Extras → Modellverwaltung → Zusatzkomponenten“ kann LibreOffice automatisch (ohne Administratorrechte) "
                "bereitgestellt werden, alternativ den Pfad in den Einstellungen angeben."
            )
        )
    with tempfile.TemporaryDirectory(dir=paths.temp_root(), prefix="doc_") as td:
        out = convert_with_libreoffice(path, "docx", soffice, Path(td))
        doc = extract_docx(out)
    doc.source = path
    doc.fmt = "doc"
    doc.steps.insert(0, f"DOC per LibreOffice ({soffice}) nach DOCX konvertiert")
    return doc
