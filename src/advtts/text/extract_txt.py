"""TXT-Import mit automatischer Erkennung der Zeichencodierung."""
from __future__ import annotations

import codecs
import logging
from pathlib import Path

from ..i18n import tr
from .model import ExtractedDocument, ExtractionError, parse_structured_text

log = logging.getLogger(__name__)

_BOMS = [
    (codecs.BOM_UTF32_LE, "utf-32-le"),
    (codecs.BOM_UTF32_BE, "utf-32-be"),
    (codecs.BOM_UTF8, "utf-8"),
    (codecs.BOM_UTF16_LE, "utf-16-le"),
    (codecs.BOM_UTF16_BE, "utf-16-be"),
]

# typische Windows-/westeuropäische Codierungen, in sinnvoller Reihenfolge
_CANDIDATES = ["cp1252", "iso8859_15", "latin_1", "cp850", "cp437", "mac_roman", "cp1250"]


def decode_bytes(data: bytes) -> tuple[str, str]:
    """Liefert (Text, erkannte Codierung)."""
    for bom, enc in _BOMS:
        if data.startswith(bom):
            return data[len(bom):].decode(enc, errors="replace"), enc + " (BOM)"

    if not data:
        return "", "utf-8"

    # UTF-16 ohne BOM erkennen: viele Nullbytes an geraden bzw. ungeraden Positionen
    sample = data[:4096]
    if len(sample) >= 4:
        even_zero = sum(1 for b in sample[0::2] if b == 0) / max(1, len(sample[0::2]))
        odd_zero = sum(1 for b in sample[1::2] if b == 0) / max(1, len(sample[1::2]))
        if odd_zero > 0.3 and even_zero < 0.05:
            return data.decode("utf-16-le", errors="replace"), "utf-16-le (ohne BOM)"
        if even_zero > 0.3 and odd_zero < 0.05:
            return data.decode("utf-16-be", errors="replace"), "utf-16-be (ohne BOM)"

    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass

    try:
        from charset_normalizer import from_bytes

        best = from_bytes(data, cp_isolation=_CANDIDATES).best()
        if best is not None and best.encoding:
            return str(best), best.encoding
    except Exception:
        log.debug("charset_normalizer nicht verfügbar oder fehlgeschlagen", exc_info=True)

    return data.decode("cp1252", errors="replace"), "cp1252 (Fallback)"


def extract_txt(path: Path) -> ExtractedDocument:
    try:
        data = path.read_bytes()
    except PermissionError as e:
        raise ExtractionError(tr("Keine Leseberechtigung für „{name}“.", name=path.name), repr(e)) from e
    except OSError as e:
        raise ExtractionError(tr("Datei „{name}“ konnte nicht gelesen werden.", name=path.name), repr(e)) from e
    if b"\x00" in data[:1024] and not any(data.startswith(b) for b, _ in _BOMS):
        # Mögliche UTF-16-Datei ohne BOM wird in decode_bytes behandelt; echte Binärdateien abweisen
        zeros = data[:4096].count(b"\x00")
        if zeros > 0.6 * min(len(data), 4096):
            raise ExtractionError(tr("„{name}“ scheint keine Textdatei zu sein.", name=path.name))
    text, enc = decode_bytes(data)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    doc = ExtractedDocument(path, "txt")
    doc.steps.append(f"TXT gelesen: {len(data)} Bytes, Codierung {enc}")
    doc.blocks = parse_structured_text(text)
    return doc
