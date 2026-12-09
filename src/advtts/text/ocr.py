"""Offline-OCR über Tesseract (Deutsch + Englisch). Kein Cloud-Dienst."""
from __future__ import annotations

import logging
import os
import shutil
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from .. import paths
from ..proc import run_hidden
from ..i18n import tr
from .model import ExtractionError

log = logging.getLogger(__name__)


def find_tesseract(configured: str = "") -> Path | None:
    cands: list[Path] = []
    if configured:
        p = Path(configured)
        cands += [p, p / "tesseract.exe"]
    cands.append(paths.bundled_tools_dir() / "tesseract" / "tesseract.exe")
    if sys.platform == "win32":
        for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                cands.append(Path(base) / "Tesseract-OCR" / "tesseract.exe")
                cands.append(Path(base) / "Programs" / "Tesseract-OCR" / "tesseract.exe")
    w = shutil.which("tesseract")
    if w:
        cands.append(Path(w))
    for c in cands:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return None


def _tessdata_dir(exe: Path) -> Path | None:
    for cand in (exe.parent / "tessdata", paths.bundled_tools_dir() / "tessdata"):
        if cand.is_dir() and any(cand.glob("*.traineddata")):
            return cand
    return None


@lru_cache(maxsize=4)
def available_languages(exe_str: str) -> tuple[str, ...]:
    exe = Path(exe_str)
    cmd = [str(exe), "--list-langs"]
    td = _tessdata_dir(exe)
    if td:
        cmd[1:1] = ["--tessdata-dir", str(td)]
    try:
        res = run_hidden(cmd, timeout=30)
        langs = [ln.strip() for ln in (res.stdout + "\n" + res.stderr).splitlines() if ln.strip() and " " not in ln.strip() and not ln.startswith("List")]
        return tuple(sorted(set(langs)))
    except Exception:
        log.exception("Tesseract-Sprachen konnten nicht ermittelt werden")
        return tuple()


class TesseractOCR:
    def __init__(self, configured_path: str = "", languages: str = "deu+eng"):
        exe = find_tesseract(configured_path)
        if exe is None:
            raise ExtractionError(
                tr(
                    "Für die Texterkennung (OCR) wird Tesseract benötigt, wurde aber nicht gefunden. "
                    "Bitte Tesseract-OCR installieren oder OCR in den Einstellungen deaktivieren."
                )
            )
        self.exe = exe
        self.tessdata = _tessdata_dir(exe)
        have = set(available_languages(str(exe)))
        wanted = [l for l in languages.split("+") if l]
        usable = [l for l in wanted if not have or l in have]
        missing = [l for l in wanted if have and l not in have]
        if not usable:
            raise ExtractionError(
                tr("Tesseract ist installiert, aber die OCR-Sprachen {langs} fehlen.", langs=", ".join(wanted)),
                f"verfügbar: {sorted(have)}",
            )
        self.languages = "+".join(usable)
        self.missing = missing
        log.info("Tesseract: %s, Sprachen %s (fehlend: %s)", exe, self.languages, missing or "-")

    def image_to_text(self, png_bytes: bytes, psm: int = 3) -> str:
        with tempfile.TemporaryDirectory(dir=paths.temp_root(), prefix="ocr_") as td:
            img = Path(td) / "page.png"
            img.write_bytes(png_bytes)
            cmd = [str(self.exe), str(img), "stdout", "-l", self.languages, "--psm", str(psm)]
            if self.tessdata:
                cmd[1:1] = ["--tessdata-dir", str(self.tessdata)]
            res = run_hidden(cmd, timeout=300)
            if res.returncode != 0:
                raise ExtractionError(tr("Die Texterkennung (OCR) ist fehlgeschlagen."), res.stderr[-2000:])
            return res.stdout


class RapidOCREngine:
    """RapidOCR (PP-OCR über onnxruntime) – deutlich besser für Handschrift als Tesseract.

    Wird für handschriftliche Samsung-Notizen verwendet; läuft lokal auf der CPU.
    """

    _engine = None

    def __init__(self):
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore
        except Exception as e:  # pragma: no cover - abhängig von Installation
            raise ExtractionError(tr("RapidOCR ist nicht verfügbar."), repr(e)) from e
        if RapidOCREngine._engine is None:
            RapidOCREngine._engine = RapidOCR()
        self.engine = RapidOCREngine._engine

    def image_to_text(self, png_bytes: bytes, psm: int = 3) -> str:
        import numpy as np

        try:
            import cv2  # type: ignore

            img = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
        except Exception as e:
            raise ExtractionError(tr("Bild konnte für OCR nicht dekodiert werden."), repr(e)) from e
        result, _ = self.engine(img)
        if not result:
            return ""
        items = []
        for box, text, score in result:
            ys = [p[1] for p in box]
            xs = [p[0] for p in box]
            items.append((min(ys), max(ys), min(xs), text.strip(), float(score)))
        items = [it for it in items if it[3] and it[4] >= 0.5]
        items.sort(key=lambda t: (t[0], t[2]))
        # Zeilen anhand vertikaler Überlappung bilden
        lines: list[list[tuple]] = []
        for it in items:
            if lines:
                last = lines[-1]
                top = min(x[0] for x in last)
                bottom = max(x[1] for x in last)
                h = max(1.0, bottom - top)
                overlap = min(bottom, it[1]) - max(top, it[0])
                if overlap > 0.4 * min(h, it[1] - it[0]):
                    last.append(it)
                    continue
            lines.append([it])
        out_lines = []
        prev_bottom = None
        for ln in lines:
            ln.sort(key=lambda t: t[2])
            top = min(x[0] for x in ln)
            bottom = max(x[1] for x in ln)
            if prev_bottom is not None and top - prev_bottom > 1.5 * (bottom - top):
                out_lines.append("")  # großer Abstand => neuer Absatz
            out_lines.append(" ".join(x[3] for x in ln))
            prev_bottom = bottom
        return "\n".join(out_lines)


def make_handwriting_ocr(tesseract_path: str = "", languages: str = "deu+eng"):
    try:
        return RapidOCREngine()
    except ExtractionError:
        log.info("RapidOCR nicht verfügbar – Tesseract wird für Handschrift verwendet")
        return TesseractOCR(tesseract_path, languages)
