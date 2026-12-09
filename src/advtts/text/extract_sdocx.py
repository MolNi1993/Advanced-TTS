"""Samsung-Notes-Import (.sdocx).

Eine .sdocx ist ein ZIP-Container (note.note, pageIdInfo.dat, <UUID>.page,
media/…, end_tag.bin). Getippter Text steht als „text-common“-Datensatz
(UTF-16LE) im Titel- und Textkörperobjekt von note.note, Textfelder auf den
Seiten in den .page-Dateien. Eingebettete Objekte (Tabellen, Codeblöcke)
stehen als Objekt-Spans an der Position eines U+FFFC-Platzhalters.

Strukturbeschreibung nach dem Reverse-Engineering-Projekt
https://github.com/twangodev/sdocx (GPL-3.0); diese Python-Implementierung
liest nur Text und ist eigenständig geschrieben.

Notizen ohne getippten Text (nur Handschrift/Bilder) werden – sofern das
Hilfsprogramm sdocx-cli verfügbar ist – lokal zu PNG gerendert und per OCR
gelesen. Gesperrte (verschlüsselte) Notizen werden erkannt und abgelehnt.
"""
from __future__ import annotations

import logging
import math
import re
import shutil
import struct
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .. import paths
from ..proc import run_hidden
from ..i18n import tr
from .model import ExtractedDocument, ExtractionError

log = logging.getLogger(__name__)

PROTECTED_MARKER = b"Document for S-Pen SDK"
OBJ_REPLACEMENT = "￼"
TYPE_TABLE = 22
TYPE_CODEBLOCK = 23
MAX_TEXT_UNITS = 5_000_000


class _Short(Exception):
    pass


class _Reader:
    __slots__ = ("b", "p", "end")

    def __init__(self, b: bytes, start: int = 0, end: int | None = None):
        self.b = b
        self.p = start
        self.end = len(b) if end is None else end

    def need(self, n: int) -> None:
        if n < 0 or self.p + n > self.end:
            raise _Short()

    def u8(self) -> int:
        self.need(1)
        v = self.b[self.p]
        self.p += 1
        return v

    def u16(self) -> int:
        self.need(2)
        v = struct.unpack_from("<H", self.b, self.p)[0]
        self.p += 2
        return v

    def u32(self) -> int:
        self.need(4)
        v = struct.unpack_from("<I", self.b, self.p)[0]
        self.p += 4
        return v

    def f32(self) -> float:
        self.need(4)
        v = struct.unpack_from("<f", self.b, self.p)[0]
        self.p += 4
        return v

    def take(self, n: int) -> bytes:
        self.need(n)
        v = self.b[self.p : self.p + n]
        self.p += n
        return v

    def remaining(self) -> int:
        return self.end - self.p


@dataclass
class TextCommon:
    text: str
    start: int
    end: int
    objects: list[tuple[int, int, bytes]] = field(default_factory=list)  # (type, text_index, data)


def _parse_text_common(b: bytes, pos: int) -> TextCommon:
    """Strikter Parser eines text-common-Datensatzes an Position pos."""
    r = _Reader(b, pos)
    size = r.u32()
    r.need(size)
    c = _Reader(b, r.p, r.p + size)
    n_units = c.u32()
    if n_units > MAX_TEXT_UNITS:
        raise _Short()
    raw = c.take(2 * n_units)
    text = raw.decode("utf-16-le", errors="strict")
    n_spans = c.u32()
    if n_spans > 200_000:
        raise _Short()
    for _ in range(n_spans):
        rs = c.u16()
        if rs < 16:
            raise _Short()
        c.take(rs)
    n_par = c.u32()
    if n_par > 200_000:
        raise _Short()
    for _ in range(n_par):
        rs = c.u16()
        if rs < 12:
            raise _Short()
        c.take(rs)
    margins = [c.f32() for _ in range(4)]
    if not all(math.isfinite(m) and abs(m) < 1e6 for m in margins):
        raise _Short()
    c.u8()  # gravity
    objects: list[tuple[int, int, bytes]] = []
    if c.remaining() >= 2:
        n_sec = c.u16()
        c.take(8 * n_sec)
    if c.remaining() >= 8:
        flags = c.u32()
        c.u32()
        if flags & 1:
            n_obj = c.u32()
            if n_obj > 100_000:
                raise _Short()
            for _ in range(n_obj):
                span_size = c.u32()
                if span_size < 20:
                    raise _Short()
                span = _Reader(b, c.p, c.p + span_size)
                c.take(span_size)
                obj_size = span.u32()
                if obj_size > span_size - 20:
                    raise _Short()
                obj_type = span.u32()
                data = span.take(obj_size)
                idx = struct.unpack("<i", span.take(4))[0]
                objects.append((obj_type, idx, data))
    return TextCommon(text, pos, r.p + size, objects)


def _plausible(text: str) -> bool:
    if not text.strip(OBJ_REPLACEMENT + " \n\t\r"):
        return False
    bad = 0
    for ch in text:
        o = ord(ch)
        if ch in "\n\t\r" or ch == OBJ_REPLACEMENT:
            continue
        if o < 32 or 0xE000 <= o <= 0xF8FF or o == 0xFFFD or 0xD800 <= o <= 0xDFFF:
            bad += 1
    return bad <= len(text) * 0.02


def find_text_commons(b: bytes, start: int = 0, end: int | None = None) -> list[TextCommon]:
    """Sucht alle gültigen text-common-Datensätze (nicht verschachtelt) im Bereich."""
    end = len(b) if end is None else end
    out: list[TextCommon] = []
    i = start
    while i + 8 <= end:
        size = struct.unpack_from("<I", b, i)[0]
        if 12 <= size <= end - i - 4:
            n = struct.unpack_from("<I", b, i + 4)[0]
            if 1 <= n and 4 + 2 * n <= size:
                try:
                    tc = _parse_text_common(b, i)
                except (_Short, UnicodeDecodeError, struct.error):
                    tc = None
                if tc is not None and tc.end <= end and _plausible(tc.text):
                    out.append(tc)
                    i = tc.end
                    continue
        i += 1
    return out


def _object_texts(obj_type: int, data: bytes, depth: int = 0) -> list[str]:
    if depth > 6:
        return []
    texts = []
    for tc in find_text_commons(data):
        texts.append(_render_common(tc, depth + 1))
    return [t for t in texts if t.strip()]


def _render_common(tc: TextCommon, depth: int = 0) -> str:
    """Text mit eingesetzten Tabellen-/Codeblock-Inhalten an den Platzhaltern."""
    by_index: dict[int, list[str]] = {}
    for obj_type, idx, data in tc.objects:
        if True:  # Bilder liefern keinen Text, Tabellen/Codeblöcke schon
            parts = _object_texts(obj_type, data, depth)
            if parts:
                if obj_type == TYPE_TABLE:
                    block = "\n".join(p.strip() for p in parts)
                else:
                    block = "\n".join(parts)
                by_index.setdefault(idx, []).append(block)
    if not by_index:
        return tc.text.replace(OBJ_REPLACEMENT, "")
    out = []
    for i, ch in enumerate(tc.text):
        if ch == OBJ_REPLACEMENT:
            if i in by_index:
                out.append("\n\n" + "\n\n".join(by_index.pop(i)) + "\n\n")
        else:
            out.append(ch)
    # Objekte mit unbekannter Position anhängen
    for rest in by_index.values():
        out.append("\n\n" + "\n\n".join(rest))
    return "".join(out)


def _page_order(zf: zipfile.ZipFile) -> list[str]:
    names = set(zf.namelist())
    order: list[str] = []
    try:
        b = zf.read("pageIdInfo.dat")
        r = _Reader(b, 32)
        count = r.u16()
        for _ in range(count):
            n = r.u16()
            uuid = r.take(2 * n).decode("utf-16-le", "replace")
            r.take(32)
            nm = f"{uuid}.page"
            if nm in names:
                order.append(nm)
    except Exception:
        log.debug("pageIdInfo.dat nicht lesbar", exc_info=True)
    for nm in sorted(names):
        if nm.endswith(".page") and nm not in order:
            order.append(nm)
    return order


def find_sdocx_cli() -> Path | None:
    import sys

    exe = "sdocx-cli.exe" if sys.platform == "win32" else "sdocx-cli"
    for c in (
        paths.bundled_tools_dir() / "sdocx" / exe,
        paths.install_dir() / "third_party_bin" / exe,
    ):
        if c.is_file():
            return c
    w = shutil.which("sdocx-cli")
    return Path(w) if w else None


def _render_and_ocr(path: Path, ocr, doc: ExtractedDocument, progress=None) -> tuple[str, int]:
    """Rendert alle Seiten als PNG (sdocx-cli) und führt OCR durch. Liefert (Text, Striche)."""
    cli = find_sdocx_cli()
    if cli is None:
        raise ExtractionError(tr("Zum Rendern handschriftlicher Samsung-Notizen fehlt das Hilfsprogramm sdocx-cli."))
    with tempfile.TemporaryDirectory(dir=paths.temp_root(), prefix="sdocx_") as td:
        src = Path(td) / "note.sdocx"
        shutil.copy2(path, src)
        out = Path(td) / "page.png"
        try:
            res = run_hidden([str(cli), str(src), "-o", str(out)], timeout=300)
        except OSError as e:
            raise ExtractionError(tr("Das Hilfsprogramm sdocx-cli konnte nicht gestartet werden."), repr(e)) from e
        log.debug("sdocx-cli Code %s: %s %s", res.returncode, res.stdout[-1500:], res.stderr[-1500:])
        strokes = sum(int(m) for m in re.findall(r"(\d+) strokes", res.stdout + res.stderr))
        if res.returncode != 0:
            msg = (res.stderr or res.stdout).strip().splitlines()[-1:] or [tr("unbekannter Fehler")]
            if "protect" in (res.stderr + res.stdout).lower():
                raise ExtractionError(_protected_msg(path), res.stderr)
            raise ExtractionError(
                tr("Die Seiten von „{name}“ konnten nicht gerendert werden: {error}", name=path.name, error=msg[0]), res.stderr
            )
        pngs = sorted(Path(td).glob("*.png"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)])
        texts = []
        for i, png in enumerate(pngs):
            if progress:
                progress(i + 1, len(pngs), "OCR")
            t = ocr.image_to_text(png.read_bytes())
            doc.ocr_pages += 1
            texts.append(t)
        return "\n\n".join(texts), strokes


def _stroke_count(path: Path) -> int:
    cli = find_sdocx_cli()
    if cli is None:
        return -1
    with tempfile.TemporaryDirectory(dir=paths.temp_root(), prefix="sdocx_") as td:
        src = Path(td) / "note.sdocx"
        shutil.copy2(path, src)
        res = run_hidden([str(cli), str(src), "-o", str(Path(td) / "p.svg")], timeout=300)
        return sum(int(m) for m in re.findall(r"(\d+) strokes", res.stdout + res.stderr))


def _protected_msg(path: Path) -> str:
    return tr(
        "„{name}“ ist eine gesperrte (geschützte) Samsung-Notiz und kann nicht gelesen werden. "
        "Bitte die Notiz in Samsung Notes entsperren oder als PDF exportieren.",
        name=path.name,
    )


def extract_sdocx(
    path: Path,
    ocr_enabled: bool = True,
    ocr_factory: Callable[[], object] | None = None,
    progress=None,
) -> ExtractedDocument:
    try:
        with open(path, "rb") as f:
            head = f.read(4)
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 4096))
            tail = f.read()
    except OSError as e:
        raise ExtractionError(tr("„{name}“ konnte nicht gelesen werden.", name=path.name), repr(e)) from e
    if size == 0:
        raise ExtractionError(tr("„{name}“ ist leer.", name=path.name))
    if not head.startswith(b"PK"):
        if PROTECTED_MARKER in tail:
            raise ExtractionError(_protected_msg(path), "Marker 'Document for S-Pen SDK' am Dateiende")
        raise ExtractionError(
            tr(
                "„{name}“ ist keine gültige Samsung-Notes-Datei (kein ZIP-Container; beschädigt oder altes .sdoc-Format).",
                name=path.name,
            )
        )
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise ExtractionError(tr("„{name}“ ist beschädigt (ZIP-Struktur ungültig).", name=path.name), repr(e)) from e

    doc = ExtractedDocument(path, "sdocx")
    with zf:
        names = zf.namelist()
        doc.steps.append(f"SDOCX-Container: {len(names)} Einträge")
        if any(n.lower().startswith("encrypt") for n in names):
            raise ExtractionError(_protected_msg(path), f"Einträge: {names[:20]}")
        if "note.note" not in names:
            raise ExtractionError(
                tr(
                    "„{name}“ enthält keine Notizdaten (note.note fehlt). Die Datei ist beschädigt, gesperrt oder in einem nicht unterstützten Format.",
                    name=path.name,
                ),
                f"Einträge: {names[:50]}",
            )
        try:
            note = zf.read("note.note")
        except Exception as e:  # z. B. CRC-Fehler, nicht unterstützte Kompression
            raise ExtractionError(tr("„{name}“ ist beschädigt (note.note nicht lesbar).", name=path.name), repr(e)) from e

        commons = find_text_commons(note)
        doc.steps.append(f"note.note: {len(note)} Bytes, {len(commons)} Textobjekte")
        typed_parts: list[str] = []
        title = ""
        if len(commons) >= 2:
            title = commons[0].text.strip()
            body_commons = commons[1:]
        else:
            body_commons = commons
        if title and title.replace(OBJ_REPLACEMENT, "").strip():
            doc.add_heading(title.replace(OBJ_REPLACEMENT, " "), 1)
        for tc in body_commons:
            t = _render_common(tc)
            if t.strip():
                typed_parts.append(t)
        # Textfelder auf den Seiten
        page_texts = 0
        for nm in _page_order(zf):
            try:
                pb = zf.read(nm)
            except Exception:
                log.warning("Seite %s nicht lesbar", nm, exc_info=True)
                doc.warnings.append(tr("Eine Seite der Notiz war beschädigt und wurde ausgelassen."))
                continue
            for tc in find_text_commons(pb):
                t = _render_common(tc)
                if t.strip():
                    typed_parts.append(t)
                    page_texts += 1
        if page_texts:
            doc.steps.append(f"{page_texts} Textfelder auf Seiten")

    typed = "\n\n".join(typed_parts)
    typed_chars = len(re.sub(r"\s", "", typed)) + len(title)
    for para in re.split(r"\n\s*\n", typed):
        doc.add_paragraph(para.strip("\n"))
    doc.steps.append(f"Getippter Text: {typed_chars} Zeichen")

    if typed_chars < 40:
        # Vermutlich überwiegend Handschrift/Bilder -> rendern + OCR
        if ocr_enabled:
            try:
                ocr = ocr_factory() if ocr_factory else None
                if ocr is None:
                    raise ExtractionError(tr("OCR ist nicht verfügbar."))
                text, strokes = _render_and_ocr(path, ocr, doc, progress)
                doc.steps.append(f"OCR-Engine: {type(ocr).__name__}")
                doc.steps.append(f"Handschrift/Bilder gerendert ({strokes} Striche) und per OCR gelesen")
                # Ohne Handschrift-Striche den getippten Text behalten (OCR wäre nur eine schlechtere Kopie)
                if len(re.sub(r"\W", "", text)) >= 3 and (strokes > 0 or typed_chars == 0):
                    doc.blocks = [b for b in doc.blocks if b.kind == "heading"]
                    for para in re.split(r"\n\s*\n", text):
                        doc.add_paragraph(para)
                    doc.warnings.append(tr("Handschrift wurde per OCR erkannt – bitte den Text in der Vorschau prüfen."))
            except ExtractionError as e:
                if not doc.blocks:
                    raise
                doc.warnings.append(tr("Handschrift konnte nicht gelesen werden: {error}", error=e.user_message))
        elif not doc.blocks:
            raise ExtractionError(
                tr(
                    "„{name}“ enthält keinen getippten Text (vermutlich nur Handschrift oder Bilder). "
                    "Aktivieren Sie OCR, um Handschrift zu erkennen.",
                    name=path.name,
                )
            )
    if not doc.blocks:
        raise ExtractionError(tr("In „{name}“ wurde kein lesbarer Text gefunden.", name=path.name))
    return doc
