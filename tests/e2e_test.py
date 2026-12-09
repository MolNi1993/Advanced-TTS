"""End-to-End-Test der Batch-Verarbeitung (ohne GUI, echte GPU-Synthese).

Aufruf (Build-Umgebung):  python tests/e2e_test.py <testdaten> <ausgabe> [engine]
Schreibt <ausgabe>/e2e_report.json mit Status, Dauer und erwartetem (normalisiertem) Text je Datei.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from advtts.logsetup import current_log_path, log_system_info, setup_logging  # noqa: E402

setup_logging()
log_system_info()
from advtts.jobs import model as M  # noqa: E402
from advtts.jobs.model import JobItem  # noqa: E402
from advtts.jobs.processor import BatchProcessor, Callbacks  # noqa: E402
from advtts.settings import Settings  # noqa: E402
from advtts.text.cleanup import CleanupOptions, clean_text  # noqa: E402
from advtts.text.extract import extract_document  # noqa: E402
from advtts.text.lexicon import Lexicon  # noqa: E402
from advtts.text.model import ExtractionError, parse_structured_text  # noqa: E402
from advtts.text.segment import build_chunks  # noqa: E402
from advtts.tts.client import WorkerClient  # noqa: E402

DATA = Path(sys.argv[1])
OUT = Path(sys.argv[2])
ENGINE = sys.argv[3] if len(sys.argv) > 3 else "qwen3"
OUT.mkdir(parents=True, exist_ok=True)

s = Settings()
s.engine = ENGINE
s.language = "auto"
s.output_dir = str(OUT)
s.on_existing = "overwrite"
s.bitrate_kbps = 192
import os  # noqa: E402
s.tesseract_path = os.environ.get("TESSERACT", "")
lex = Lexicon()

DIRECT = "Dies ist ein direkt eingegebener Text. Er wird ohne Datei umgewandelt und unter einem eigenen Namen gespeichert."

files = sorted(p for p in DATA.iterdir() if p.is_file() and not p.name.startswith("_"))
items = [JobItem(f, f.name, f.suffix.lstrip(".")) for f in files]
items.append(JobItem(None, "Direkteingabe", "text", text_override=DIRECT, output_name="Direkte Eingabe: Test?"))

events: list[str] = []
progress_log: list[tuple[float, int, int]] = []


def changed(it: JobItem):
    events.append(f"{time.strftime('%H:%M:%S')} {it.display_name}: {it.status} {it.chunks_done}/{it.chunks_total} {it.error}")
    progress_log.append((time.monotonic(), it.chunks_done, it.chunks_total))
    print(events[-1], flush=True)


client = WorkerClient()
info: dict = {}
bp = BatchProcessor(items, s, client, lex, Callbacks(item_changed=changed, engine_info=lambda i: info.update(i), status=lambda m: m and print("STATUS", m, flush=True)))

# Pause/Fortsetzen-Test: während der langen Datei kurz pausieren
pause_info = {}


def pauser():
    while True:
        cur = bp.current
        if cur is not None and cur.source is not None and cur.source.name.startswith("de_lang") and cur.chunks_done >= 5:
            done_before = cur.chunks_done
            bp.pause()
            t0 = time.monotonic()
            time.sleep(8)
            pause_info["chunks_at_pause"] = done_before
            pause_info["chunks_after_8s"] = cur.chunks_done
            bp.resume()
            pause_info["paused_seconds"] = round(time.monotonic() - t0, 1)
            return
        if not t.is_alive():
            return
        time.sleep(0.2)


t0 = time.monotonic()
t = threading.Thread(target=bp.run)
t.start()
threading.Thread(target=pauser, daemon=True).start()
t.join()
elapsed = time.monotonic() - t0
client.stop()

report = {"elapsed_s": round(elapsed, 1), "engine_info": info, "pause_test": pause_info, "log": str(current_log_path()), "items": []}
for it in items:
    expected = None
    if it.status == M.DONE:
        try:
            if it.text_override is not None:
                text = it.text_override
            else:
                doc = extract_document(it.source, s)
                text = clean_text(doc.to_text(), CleanupOptions.from_settings(s))
            plan = build_chunks(parse_structured_text(text), s.language, s.max_chunk_chars, lexicon=lex)
            expected = [{"lang": c.lang, "text": c.text} for c in plan.chunks]
        except ExtractionError:
            pass
    report["items"].append(
        {
            "name": it.display_name,
            "status": it.status,
            "error": it.error,
            "warnings": it.warnings,
            "lang": it.lang,
            "chunks": it.chunks_total,
            "audio_s": round(it.audio_seconds, 1),
            "est_audio_s": round(it.est_audio_seconds, 1),
            "synth_s": round(it.finished - it.started, 1),
            "outputs": [str(p) for p in it.outputs],
            "expected": expected,
        }
    )
(OUT / "e2e_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("== Zusammenfassung")
for r in report["items"]:
    print(f"{r['status']:12s} {r['name']:36s} {r['chunks']:4d} Chunks  Audio {r['audio_s']:7.1f}s  Zeit {r['synth_s']:6.1f}s  {r['error']}")
print("Pause-Test:", pause_info)
print("Gesamt:", round(elapsed, 1), "s")
