"""Status der externen Hilfsprogramme (für Einstellungen und Debug-Protokoll)."""
from __future__ import annotations

from ..i18n import tr


def tool_status(settings) -> list[str]:
    from ..audio.encode import find_ffmpeg
    from .extract_doc import find_soffice
    from .extract_sdocx import find_sdocx_cli
    from ..langs import TESSERACT
    from .ocr import available_languages, find_tesseract

    out = []
    so = find_soffice(settings.libreoffice_path)
    # Zeile beginnt in jeder Sprache mit „LibreOffice“ (models.py filtert danach)
    out.append("LibreOffice: " + (str(so) if so else tr("nicht gefunden (.doc nicht möglich)")))
    te = find_tesseract(settings.tesseract_path)
    if te:
        langs = available_languages(str(te))
        out.append(
            tr(
                "Tesseract: {path} (Sprachen: {langs})",
                path=te,
                langs=", ".join(l for l in langs if l in TESSERACT.values()) or "?",
            )
        )
    else:
        out.append(tr("Tesseract: nicht gefunden (OCR für gescannte PDFs nicht möglich)"))
    try:
        import rapidocr_onnxruntime  # noqa: F401

        out.append(tr("RapidOCR (Handschrift): verfügbar"))
    except Exception:
        out.append(tr("RapidOCR (Handschrift): nicht verfügbar"))
    sd = find_sdocx_cli()
    out.append(
        tr("sdocx-cli (Samsung-Notes-Rendering): {path}", path=sd)
        if sd
        else tr("sdocx-cli (Samsung-Notes-Rendering): nicht gefunden")
    )
    ff = find_ffmpeg()
    out.append(tr("FFmpeg (MP3): {path}", path=ff) if ff else tr("FFmpeg (MP3): nicht gefunden"))
    return out
