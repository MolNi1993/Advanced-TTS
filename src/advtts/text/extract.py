"""Auswahl des passenden Importers anhand der Dateiendung."""
from __future__ import annotations

import logging
import time
import traceback
from pathlib import Path
from typing import Callable

from ..i18n import tr
from .model import ExtractedDocument, ExtractionError

log = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = (".txt", ".pdf", ".doc", ".docx", ".sdocx")


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def extract_document(
    path: Path,
    settings,
    progress: Callable[[int, int, str], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> ExtractedDocument:
    """Extrahiert Text aus einer Datei. Wirft ExtractionError mit verständlicher Meldung."""
    path = Path(path)
    ext = path.suffix.lower()
    t0 = time.monotonic()
    log.info("Textextraktion startet: Datei=%s, Format=%s", path, ext)
    if not path.exists():
        raise ExtractionError(tr("„{name}“ wurde nicht gefunden.", name=path.name))
    try:
        if path.stat().st_size == 0:
            raise ExtractionError(tr("„{name}“ ist leer.", name=path.name))
    except OSError as e:
        raise ExtractionError(tr("Auf „{name}“ kann nicht zugegriffen werden.", name=path.name), repr(e)) from e

    def ocr_languages() -> str:
        from .ocr import languages_for

        return languages_for(settings.language) if settings.ocr_languages == "auto" else settings.ocr_languages

    def tess():
        from .ocr import TesseractOCR

        return TesseractOCR(settings.tesseract_path, ocr_languages())

    def handwriting():
        from .ocr import make_handwriting_ocr

        return make_handwriting_ocr(settings.tesseract_path, ocr_languages())

    try:
        if ext == ".txt":
            from .extract_txt import extract_txt

            doc = extract_txt(path)
        elif ext == ".docx":
            from .extract_docx import extract_docx

            doc = extract_docx(path)
        elif ext == ".doc":
            from .extract_doc import extract_doc

            doc = extract_doc(path, settings.libreoffice_path)
        elif ext == ".pdf":
            from .extract_pdf import extract_pdf

            doc = extract_pdf(
                path,
                ocr_enabled=settings.ocr_enabled,
                ocr_factory=tess,
                read_headers_footers=settings.read_headers_footers,
                progress=progress,
                cancelled=cancelled,
            )
        elif ext == ".sdocx":
            from .extract_sdocx import extract_sdocx

            doc = extract_sdocx(path, ocr_enabled=settings.ocr_enabled, ocr_factory=handwriting, progress=progress)
        else:
            raise ExtractionError(tr("Das Format „{ext}“ wird nicht unterstützt.", ext=ext))
    except ExtractionError as e:
        log.warning("Extraktion fehlgeschlagen (%s): %s | Details: %s", path.name, e.user_message, e.detail)
        raise
    except MemoryError as e:
        log.error("Speicher erschöpft bei %s", path, exc_info=True)
        raise ExtractionError(tr("„{name}“ ist zu groß für den verfügbaren Arbeitsspeicher.", name=path.name), repr(e)) from e
    except Exception as e:
        log.error("Unerwarteter Fehler bei der Extraktion von %s:\n%s", path, traceback.format_exc())
        raise ExtractionError(
            tr("„{name}“ konnte nicht gelesen werden (Datei beschädigt oder nicht unterstützt).", name=path.name),
            traceback.format_exc(),
        ) from e

    for step in doc.steps:
        log.info("  Schritt: %s", step)
    for w in doc.warnings:
        log.warning("  Warnung: %s", w)
    n_chars = sum(len(b.text) for b in doc.blocks)
    log.info(
        "Textextraktion fertig: %d Blöcke, %d Zeichen, %d OCR-Seiten, %.2fs",
        len(doc.blocks),
        n_chars,
        doc.ocr_pages,
        time.monotonic() - t0,
    )
    if n_chars == 0:
        raise ExtractionError(tr("In „{name}“ wurde kein Text gefunden.", name=path.name))
    return doc
