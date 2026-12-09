"""Extraktions- und Chunking-Test aller Testdokumente (ohne TTS)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from advtts.settings import Settings  # noqa: E402
from advtts.text.cleanup import CleanupOptions, clean_text  # noqa: E402
from advtts.text.extract import extract_document  # noqa: E402
from advtts.text.model import ExtractionError, parse_structured_text  # noqa: E402
from advtts.text.segment import build_chunks  # noqa: E402

data = Path(sys.argv[1])
s = Settings()
ok = True
for f in sorted(data.iterdir()):
    if f.name.startswith("_"):
        continue
    try:
        doc = extract_document(f, s)
        text = clean_text(doc.to_text(), CleanupOptions.from_settings(s))
        plan = build_chunks(parse_structured_text(text), "auto", s.max_chunk_chars)
        # Kein Textverlust: alle Wörter des Quelltextes müssen in den Chunks (Quelltext) vorkommen
        import re
        src_words = [w for w in " ".join(b.text for b in parse_structured_text(text)).split() if re.search(r"\w", w)]
        chunk_words = [w for w in " ".join(c.source_text for c in plan.chunks).split() if re.search(r"\w", w)]
        lost = len(src_words) - len(chunk_words)
        print(f"OK   {f.name:36s} {len(text):6d} Zeichen, {len(plan.chunks):3d} Chunks, Sprache {sorted(plan.languages())}, OCR {doc.ocr_pages}, Wortdiff {lost}, Warn {doc.warnings[:1]}")
        print("     ", text[:160].replace("\n", " | "))
        if lost != 0:
            ok = False
            print("     !!! Wortverlust")
    except ExtractionError as e:
        print(f"ERR  {f.name:36s} {e.user_message}")
print("ALLES OK" if ok else "FEHLER")
