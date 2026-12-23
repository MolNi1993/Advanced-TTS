"""Offline-OCR über Tesseract für alle elf Vorlesesprachen. Kein Cloud-Dienst."""
from __future__ import annotations

import logging
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .. import paths
from ..proc import run_hidden
from ..i18n import tr
from .model import ExtractionError

log = logging.getLogger(__name__)


def find_tesseract(configured: str = "") -> Path | None:
    cands: list[Path] = []
    exe = "tesseract.exe" if sys.platform == "win32" else "tesseract"
    if configured:
        p = Path(configured)
        cands += [p, p / exe]
    cands.append(paths.bundled_tools_dir() / "tesseract" / exe)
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


# Schrift (Ergebnis der Schrifterkennung von Tesseract) → Sprachdaten für den ersten Durchgang
_SCRIPT_LANGS = {"Latin": "deu+eng", "Fraktur": "deu+eng", "Cyrillic": "rus+eng", "Han": "chi_sim", "HanS": "chi_sim", "HanT": "chi_sim",
                 # Koreanisch und Japanisch liest die App nicht vor; Tesseract hält Chinesisch gelegentlich dafür
                 "Japanese": "chi_sim", "Hiragana": "chi_sim", "Katakana": "chi_sim", "Korean": "chi_sim", "Hangul": "chi_sim",
                 "Devanagari": "hin+eng", "Bengali": "ben+eng", "Arabic": "ara+urd"}


# Durchgänge für diese Schriften: Verkleinerung und Seitenanalyse (0 = wie verlangt, 11 = verstreuter Text; dabei
# geht keine Zeile verloren, aber die Reihenfolge ist unsicher). Der erste gibt die Reihenfolge vor. Arabisch und Urdu
# werden ohne „eng“ genauer gelesen; ein eigener Durchgang mit „eng“ (True) erfasst lateinische Wörter.
_PASSES = {
    "chi_sim": ((0.5, 0), (0.4, 0), (0.5, 11)),
    "ben": ((0.5, 0), (0.4, 11), (0.667, 11)),
    "hin": ((0.8, 0), (0.667, 11)),
    "ara": ((0.5, 0), (0.4, 0, True), (0.667, 11)),
    "urd": ((0.667, 0), (0.4, 0, True), (0.8, 11)),
}


def _scaled(img: Path, scale: float) -> Path:
    if scale == 1.0:
        return img
    import pymupdf

    pix = pymupdf.Pixmap(str(img))
    if pix.alpha:
        pix = pymupdf.Pixmap(pix, 0)
    out = img.with_name(f"page_{round(scale * 1000)}.png")
    pymupdf.Pixmap(pix, max(1, round(pix.width * scale)), max(1, round(pix.height * scale)), None).save(out)
    return out


@dataclass
class _Line:
    par: tuple  # Block und Absatz
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    conf: float  # mittlere Sicherheit der Wörter (0–100), nach Länge gewichtet

    def rows(self, o: "_Line") -> float:
        """Anteil der niedrigeren Zeile, den beide in der Höhe gemeinsam haben."""
        return (min(self.y1, o.y1) - max(self.y0, o.y0)) / max(1.0, min(self.y1 - self.y0, o.y1 - o.y0))

    def cols(self, o: "_Line") -> float:
        """Anteil der schmaleren Zeile, den beide in der Breite gemeinsam haben."""
        return (min(self.x1, o.x1) - max(self.x0, o.x0)) / max(1.0, min(self.x1 - self.x0, o.x1 - o.x0))


def _parse_tsv(tsv: str, scale: float) -> list[_Line]:
    words: dict[tuple, list] = {}
    for row in tsv.splitlines():
        c = row.split("\t")
        if len(c) == 12 and c[0] == "5" and c[11].strip():
            words.setdefault((int(c[2]), int(c[3]), int(c[4])), []).append((*(int(v) / scale for v in c[6:10]), float(c[10]), c[11].strip()))
    lines = []
    for (block, par, _), ws in words.items():
        n = sum(len(w[5]) for w in ws)
        lines.append(_Line((block, par), min(w[0] for w in ws), min(w[1] for w in ws), max(w[0] + w[2] for w in ws), max(w[1] + w[3] for w in ws),
                           " ".join(w[5] for w in ws), sum(w[4] * len(w[5]) for w in ws) / n))
    return lines


def _merge_lines(base: list[_Line], other: list[_Line], rtl: bool) -> list[_Line]:
    """Zeilenweise das sicherere Ergebnis zweier Durchgänge; Zeilen, die im ersten fehlen, kommen dazu."""
    if not base:
        return other
    out = list(base)
    match: dict[int, list[_Line]] = {}
    missing: list[_Line] = []
    for o in other:
        best = max((b for b in base if b.cols(o) > 0.5), key=lambda b: min(b.y1, o.y1) - max(b.y0, o.y0) - abs(b.y0 + b.y1 - o.y0 - o.y1) / 2, default=None)
        if best is not None and best.rows(o) > 0.5:
            match.setdefault(id(best), []).append(o)
        elif o.conf >= 60 and sum(c.isalnum() for c in o.text) >= 2 and not any(b.rows(o) > 0.3 and b.cols(o) > 0.05 for b in base):
            missing.append(o)
    for b in base:
        same = sorted(match.get(id(b), []), key=lambda o: o.x0, reverse=rtl)
        if not same:
            continue
        n = sum(len(o.text) for o in same)
        conf = sum(o.conf * len(o.text) for o in same) / n
        width = sum(o.x1 - o.x0 for o in same) / max(1.0, b.x1 - b.x0)
        if conf > b.conf + 2 and 0.85 < width < 1.2:
            b.text, b.conf = " ".join(o.text for o in same), conf
            b.y0, b.y1 = min(o.y0 for o in same), max(o.y1 for o in same)
    missing.sort(key=lambda o: o.x0, reverse=rtl)
    joined: list[_Line] = []
    for o in missing:  # Bruchstücke derselben Zeile verbinden
        part = next((j for j in joined if j.rows(o) > 0.5 and max(o.x0 - j.x1, j.x0 - o.x1) < 3 * (j.y1 - j.y0)), None)
        if part is None:
            joined.append(o)
        else:
            part.text += " " + o.text
            part.x0, part.y0, part.x1, part.y1 = min(part.x0, o.x0), min(part.y0, o.y0), max(part.x1, o.x1), max(part.y1, o.y1)
    for o in sorted(joined, key=lambda o: o.y0):
        if sum(c.isalnum() for c in o.text) < 3:
            continue
        above = [i for i, b in enumerate(out) if b.y1 <= (o.y0 + o.y1) / 2 and b.cols(o) > 0.2]
        below = [i for i, b in enumerate(out) if b.y0 >= (o.y0 + o.y1) / 2 and b.cols(o) > 0.2]
        up = max(above, key=lambda i: out[i].y1, default=None)
        down = min(below, key=lambda i: out[i].y0, default=None)
        gap_up = o.y0 - out[up].y1 if up is not None else 1e9
        gap_down = out[down].y0 - o.y1 if down is not None else 1e9
        height = o.y1 - o.y0
        if min(gap_up, gap_down) < height:  # gehört zum näheren Absatz
            o.par = out[up].par if gap_up <= gap_down else out[down].par
        else:
            o.par = (-1, id(o))
        out.insert(up + 1 if up is not None else down if down is not None else len(out), o)
    return out


def languages_for(language: str) -> str:
    """Tesseract-Sprachen für eine fest eingestellte Vorlesesprache, sonst „auto“."""
    from ..langs import TESSERACT

    code = TESSERACT.get(language)
    if not code:
        return "auto"
    return code if code in ("eng", "chi_sim") else f"{code}+eng"  # Chinesisch enthält lateinische Buchstaben, „eng“ stört dort


class TesseractOCR:
    """languages: Tesseract-Kürzel („deu+eng“) oder „auto“ (Schrift und Sprache je Seite erkennen)."""

    def __init__(self, configured_path: str = "", languages: str = "auto"):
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
        self.have = have
        self.auto = languages == "auto"
        self._last = ""  # Sprachen der vorherigen Seite, falls die Schrift einer Seite nicht erkennbar ist
        wanted = [l for l in ("deu+eng" if self.auto else languages).split("+") if l]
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

    def _run(self, img: Path, langs: str, psm: int, *options: str):
        if psm == 3 and langs.startswith("chi_sim"):
            psm = 4  # breite chinesische Satzzeichen hielte die freie Seitenanalyse für Spaltenlücken
        cmd = [str(self.exe), str(img), "stdout", "-l", langs, "--psm", str(psm), *options]
        if self.tessdata:
            cmd[1:1] = ["--tessdata-dir", str(self.tessdata)]
        return run_hidden(cmd, timeout=300)

    def _read(self, img: Path, langs: str, psm: int):
        """Liest eine Seite. Chinesische, indische und arabische Zeilen überspringt oder verdreht Tesseract je nach
        Schriftgröße; Seiten in diesen Schriften werden mehrmals gelesen und zeilenweise zusammengeführt."""
        code = langs.split("+")[0]
        if code not in _PASSES or "+" in langs and langs != f"{code}+eng":
            return self._run(img, langs, psm)
        lines: list[_Line] = []
        for scale, mode, *latin in _PASSES[code]:
            if code in ("ara", "urd"):
                langs = f"{code}+eng" if latin else code
            res = self._run(_scaled(img, scale), langs, mode or psm, "-c", "tessedit_create_tsv=1")
            if res.returncode != 0:
                return res
            lines = _merge_lines(lines, _parse_tsv(res.stdout, scale), code in ("ara", "urd"))
        text, last = "", None
        for ln in lines:
            text += ("" if last is None else "\n" if ln.par == last else "\n\n") + ln.text
            last = ln.par
        res.stdout = text + "\n"
        return res

    def _installed(self, langs: str) -> str:
        return "+".join(l for l in langs.split("+") if l in self.have)

    def _detect(self, img: Path) -> str:
        """Sprachdaten passend zur Schrift der Seite; ohne sicheres Ergebnis entscheidet eine Leseprobe."""
        script, conf = "", 0.0
        if "osd" in self.have:
            m = re.search(r"Script: (\w+)\s+Script confidence: ([\d.]+)", self._run(img, "osd", 0).stdout or "")
            if m:
                script, conf = m.group(1), float(m.group(2))
        langs = self._installed(_SCRIPT_LANGS.get(script, ""))
        if langs and (conf >= 5 or langs == self._last):
            return langs
        first = langs or self._last or self.languages
        best, score = first, self._probe(img, first)
        if score < 75:
            for other in dict.fromkeys((self._last, *_SCRIPT_LANGS.values())):
                other = self._installed(other)
                if other and other != first and (n := self._probe(img, other)) > score + 5:
                    best, score = other, n
        return best

    def _probe(self, img: Path, langs: str) -> float:
        """Mittlere Sicherheit (0–100), mit der sich die Seite in diesen Sprachen lesen lässt."""
        scale = 0.5
        lines = _parse_tsv(self._run(_scaled(img, scale), langs, 3, "-c", "tessedit_create_tsv=1").stdout or "", scale)
        n = sum(len(ln.text) for ln in lines)
        return sum(ln.conf * len(ln.text) for ln in lines) / n if n else 0.0

    def image_to_text(self, png_bytes: bytes, psm: int = 3) -> str:
        with tempfile.TemporaryDirectory(dir=paths.temp_root(), prefix="ocr_") as td:
            img = Path(td) / "page.png"
            img.write_bytes(png_bytes)
            langs = self._detect(img) if self.auto else self.languages
            res = self._read(img, langs, psm)
            if res.returncode != 0:
                raise ExtractionError(tr("Die Texterkennung (OCR) ist fehlgeschlagen."), res.stderr[-2000:])
            if self.auto:
                better = self._second_pass(res.stdout, langs)
                if better != langs:
                    log.info("OCR: %s statt %s", better, langs)
                    res2 = self._read(img, better, psm)
                    if res2.returncode == 0 and res2.stdout.strip():
                        res, langs = res2, better
                if len(res.stdout.strip()) > 40:
                    self._last = langs
            if langs.startswith("chi_sim"):  # Leerzeichen, die Tesseract zwischen die Zeichen setzt
                return re.sub(r"(?<=[\u3000-\u9fff\uff00-\uffef]) +(?=[\u3000-\u9fff\uff00-\uffef])", "", res.stdout)
            if langs.startswith(("hin", "ben")):  # senkrechter Strich statt des Satzzeichens Danda
                return re.sub(r"(?<=[\u0900-\u09ff])[ \t]*\|(?=\s|$)", "।", res.stdout)
            return res.stdout

    def _second_pass(self, text: str, langs: str) -> str:
        """Erkannter Text auf Französisch, Spanisch, Portugiesisch, Arabisch oder Urdu: mit den eigenen Sprachdaten wiederholen."""
        from ..langs import TESSERACT
        from .langdetect import detect_with_confidence

        if len(text.strip()) < 40:
            return langs
        lang, conf = detect_with_confidence(text[:4000])
        code = TESSERACT.get(lang, "")
        if conf < 0.6 or code not in self.have or (code in langs.split("+") and lang not in ("ar", "ur")):
            return langs
        return code if lang in ("ar", "ur", "zh") else self._installed(f"{code}+eng")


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


def make_handwriting_ocr(tesseract_path: str = "", languages: str = "auto"):
    try:
        return RapidOCREngine()
    except ExtractionError:
        log.info("RapidOCR nicht verfügbar – Tesseract wird für Handschrift verwendet")
        return TesseractOCR(tesseract_path, languages)
