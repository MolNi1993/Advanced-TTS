"""PDF-Import mit PyMuPDF, Lesereihenfolge-Rekonstruktion und OCR-Fallback."""
from __future__ import annotations

import logging
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Callable

from ..i18n import tr
from .model import ExtractedDocument, ExtractionError

log = logging.getLogger(__name__)

ProgressCb = Callable[[int, int, str], None]
CancelCb = Callable[[], bool]

MIN_TEXT_CHARS = 25  # weniger Zeichen => Seite gilt als „ohne Text“
_DIGITS = re.compile(r"\d+")
_PAGE_NUM = re.compile(r"^\s*(seite|page|s\.)?\s*\d+\s*((/|von|of)\s*\d+)?\s*$", re.I)


def _block_text(block: dict) -> tuple[str, float, int, bool]:
    """(Text, mittlere Schriftgröße, Zeichen, fett) eines Textblocks."""
    lines_out = []
    sizes: list[tuple[float, int]] = []
    bold_chars = 0
    total = 0
    for line in block.get("lines", []):
        spans = line.get("spans", [])
        t = "".join(s.get("text", "") for s in spans)
        if t.strip():
            lines_out.append(t.rstrip())
        for s in spans:
            n = len(s.get("text", "").strip())
            if n:
                sizes.append((float(s.get("size", 0)), n))
                total += n
                if int(s.get("flags", 0)) & 16:
                    bold_chars += n
    if not sizes:
        return "", 0.0, 0, False
    avg = sum(sz * n for sz, n in sizes) / max(1, sum(n for _, n in sizes))
    return "\n".join(lines_out), avg, total, bold_chars >= 0.8 * total


def _order_blocks(blocks: list[dict], width: float) -> list[dict]:
    """Sortiert Textblöcke; erkennt zweispaltige Layouts."""
    if not blocks:
        return blocks
    mid = width / 2
    tol = width * 0.04
    left, right, full = [], [], []
    for b in blocks:
        x0, y0, x1, y1 = b["bbox"]
        if x1 <= mid + tol:
            left.append(b)
        elif x0 >= mid - tol:
            right.append(b)
        else:
            full.append(b)
    left_chars = sum(b["_chars"] for b in left)
    right_chars = sum(b["_chars"] for b in right)
    two_col = len(left) >= 2 and len(right) >= 2 and min(left_chars, right_chars) > 0.15 * (left_chars + right_chars)
    if not two_col:
        # zeilenweise: y mit Toleranz, dann x
        return sorted(blocks, key=lambda b: (round(b["bbox"][1] / 4), b["bbox"][0]))
    # Bänder zwischen vollbreiten Blöcken
    full_sorted = sorted(full, key=lambda b: b["bbox"][1])
    out: list[dict] = []
    boundaries = [b["bbox"][1] for b in full_sorted] + [float("inf")]
    prev = float("-inf")
    used = set()
    for i, bound in enumerate(boundaries):
        seg_l = [b for b in left if prev <= b["bbox"][1] < bound]
        seg_r = [b for b in right if prev <= b["bbox"][1] < bound]
        out += sorted(seg_l, key=lambda b: b["bbox"][1])
        out += sorted(seg_r, key=lambda b: b["bbox"][1])
        used.update(id(b) for b in seg_l + seg_r)
        if i < len(full_sorted):
            out.append(full_sorted[i])
            used.add(id(full_sorted[i]))
        prev = bound
    # Sicherheitsnetz: nichts verlieren
    out += [b for b in blocks if id(b) not in used]
    return out


def extract_pdf(
    path: Path,
    ocr_enabled: bool = True,
    ocr_factory: Callable[[], object] | None = None,
    read_headers_footers: bool = False,
    progress: ProgressCb | None = None,
    cancelled: CancelCb | None = None,
) -> ExtractedDocument:
    import pymupdf

    try:
        pdf = pymupdf.open(path)
    except Exception as e:
        raise ExtractionError(tr("„{name}“ ist keine lesbare PDF-Datei (beschädigt?).", name=path.name), repr(e)) from e

    doc = ExtractedDocument(path, "pdf")
    with pdf:
        if pdf.needs_pass:
            if not pdf.authenticate(""):
                raise ExtractionError(
                    tr("„{name}“ ist kennwortgeschützt (verschlüsselt) und kann nicht gelesen werden.", name=path.name)
                )
            doc.warnings.append(tr("PDF ist verschlüsselt, ließ sich aber ohne Kennwort öffnen."))
        n_pages = pdf.page_count
        if n_pages == 0:
            raise ExtractionError(tr("„{name}“ enthält keine Seiten.", name=path.name))
        doc.steps.append(f"PDF geöffnet: {n_pages} Seiten")

        # Durchgang 1: Blöcke sammeln
        pages: list[dict] = []
        size_counter: Counter = Counter()
        for pno in range(n_pages):
            if cancelled and cancelled():
                raise ExtractionError(tr("Abgebrochen."))
            page = pdf[pno]
            try:
                d = page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE | pymupdf.TEXT_MEDIABOX_CLIP)
            except Exception:
                log.exception("Textextraktion Seite %d fehlgeschlagen", pno + 1)
                d = {"blocks": []}
            blocks = []
            chars = 0
            for b in d.get("blocks", []):
                if b.get("type", 0) != 0:
                    continue
                text, size, nch, bold = _block_text(b)
                if not text.strip():
                    continue
                b2 = {"bbox": b["bbox"], "text": text, "size": size, "_chars": nch, "bold": bold}
                blocks.append(b2)
                chars += nch
                size_counter[round(size, 1)] += nch
            has_images = bool(page.get_images(full=False))
            pages.append({"blocks": blocks, "chars": chars, "w": page.rect.width, "h": page.rect.height, "images": has_images})
            if progress:
                progress(pno + 1, n_pages, "Text wird extrahiert")

        body_size = size_counter.most_common(1)[0][0] if size_counter else 11.0

        # Kopf-/Fußzeilen ermitteln (wiederkehrende Zeilen im oberen/unteren Rand)
        repeated: set[str] = set()
        if not read_headers_footers and n_pages >= 3:
            cnt: Counter = Counter()
            for p in pages:
                seen = set()
                for b in p["blocks"]:
                    y0, y1 = b["bbox"][1], b["bbox"][3]
                    if y1 < p["h"] * 0.08 or y0 > p["h"] * 0.92:
                        key = _DIGITS.sub("#", " ".join(b["text"].split()).lower())
                        seen.add(key)
                cnt.update(seen)
            repeated = {k for k, v in cnt.items() if v >= max(3, int(0.5 * n_pages))}

        ocr = None
        ocr_failed_msg = None
        for pno, p in enumerate(pages):
            if cancelled and cancelled():
                raise ExtractionError(tr("Abgebrochen."))
            if p["chars"] < MIN_TEXT_CHARS:
                if ocr_enabled:
                    if ocr is None and ocr_failed_msg is None:
                        try:
                            ocr = ocr_factory() if ocr_factory else None
                        except ExtractionError as e:
                            ocr_failed_msg = e.user_message
                            log.warning("OCR nicht verfügbar: %s", e.detail)
                    if ocr is not None:
                        if progress:
                            progress(pno + 1, n_pages, "OCR")
                        try:
                            pix = pdf[pno].get_pixmap(dpi=300, colorspace=pymupdf.csGRAY)
                            text = ocr.image_to_text(pix.tobytes("png"))
                            doc.ocr_pages += 1
                            doc.steps.append(f"Seite {pno + 1}: OCR ({len(text.strip())} Zeichen)")
                            for para in re.split(r"\n\s*\n", text):
                                doc.add_paragraph(para)
                            continue
                        except ExtractionError as e:
                            doc.warnings.append(tr("Seite {page}: OCR fehlgeschlagen – {error}", page=pno + 1, error=e.user_message))
                            log.warning("OCR Seite %d: %s", pno + 1, e.detail)
                    elif ocr_failed_msg and p["chars"] == 0:
                        doc.warnings.append(
                            tr("Seite {page} enthält keinen Text; OCR nicht möglich: {error}", page=pno + 1, error=ocr_failed_msg)
                        )
                elif p["chars"] == 0:
                    doc.warnings.append(
                        tr("Seite {page} enthält keinen extrahierbaren Text (gescannt?). OCR ist deaktiviert.", page=pno + 1)
                    )
            ordered = _order_blocks(p["blocks"], p["w"])
            for b in ordered:
                flat = " ".join(b["text"].split())
                y0, y1 = b["bbox"][1], b["bbox"][3]
                in_margin = y1 < p["h"] * 0.08 or y0 > p["h"] * 0.92
                if not read_headers_footers and in_margin:
                    if _DIGITS.sub("#", flat.lower()) in repeated or _PAGE_NUM.match(flat):
                        continue
                n_lines = b["text"].count("\n") + 1
                ratio = b["size"] / body_size if body_size else 1.0
                if ratio >= 1.18 and len(flat) <= 160 and n_lines <= 3 and not flat.endswith((",", ";")):
                    level = 1 if ratio >= 1.6 else (2 if ratio >= 1.35 else 3)
                    doc.add_heading(flat, level)
                else:
                    doc.add_paragraph(b["text"])
    if not doc.blocks:
        if doc.warnings:
            raise ExtractionError(tr("„{name}“ enthält keinen lesbaren Text.", name=path.name) + " " + doc.warnings[0])
        raise ExtractionError(tr("„{name}“ enthält keinen lesbaren Text.", name=path.name))
    return doc
