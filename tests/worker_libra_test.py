"""Startet den echten TTS-Worker mit Libra-TTS und spricht in jeder Sprache einen Satz (GPU oder CPU).

Aufruf: python tests/worker_libra_test.py <Modellordner> <Ausgabeordner> [Sprachen …]
Die Python der TTS-Laufzeit steht in der Umgebungsvariablen ADVTTS_TEST_PYTHON (sonst dieselbe).
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from advtts.langs import CODES, PREVIEW  # noqa: E402
from advtts.text.normalize import normalize  # noqa: E402

model, out = Path(sys.argv[1]), Path(sys.argv[2])
langs = sys.argv[3:] or list(CODES)
out.mkdir(parents=True, exist_ok=True)
p = subprocess.Popen([os.environ.get("ADVTTS_TEST_PYTHON", sys.executable), "-u", "-X", "utf8", "-m", "ttsworker"], cwd=ROOT / "worker", stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
json.loads(p.stdout.readline())


def call(cmd, **args):
    p.stdin.write(json.dumps({"id": 1, "cmd": cmd, "args": args}) + "\n")
    p.stdin.flush()
    events = []
    while True:
        m = json.loads(p.stdout.readline())
        if m["type"] == "response":
            assert m["ok"], m
            return m["result"], events
        events.append(m)


info, _ = call("load", engine="libra", model=str(model))
print("geladen:", info)
call("prepare_voice", engine="libra", voice={"type": "libra", "voice": "nina"})
items = [{"id": i, "lang": lg, "text": normalize(PREVIEW[lg], lg), "voice": {"type": "libra", "voice": "nina" if i % 2 == 0 else "jon"},
          "out": str(out / f"{lg}.wav")} for i, lg in enumerate(langs)]
t = time.time()
res, ev = call("synth", engine="libra", items=items, options={"batch_size": 8})
dur = sum(e["duration"] for e in ev if e["event"] == "item_done")
print(f"{res['done']} von {len(items)} Sätzen, {dur:.1f} s Audio in {time.time() - t:.1f} s, Warnungen: {[e['item_id'] for e in ev if e.get('warning')]}")
call("shutdown")
assert res["done"] == len(items) and all((out / f"{lg}.wav").stat().st_size > 40000 for lg in langs)
print("OK")
