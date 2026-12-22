"""Startet den TTS-Worker direkt und protokolliert jede Zeile mit Zeitstempel (Fehlersuche)."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
env = dict(os.environ)
env.update({"PYTHONPATH": str(ROOT / "worker"), "HF_HUB_OFFLINE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
t0 = time.time()
p = subprocess.Popen([sys.executable, "-u", "-X", "utf8", "-m", "ttsworker"], cwd=str(ROOT / "worker"), stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)


def rd(stream, tag):
    for line in stream:
        print(f"{time.time() - t0:7.2f} {tag}: {line.decode('utf-8', 'replace').rstrip()[:400]}", flush=True)


threading.Thread(target=rd, args=(p.stdout, "OUT"), daemon=True).start()
threading.Thread(target=rd, args=(p.stderr, "ERR"), daemon=True).start()
time.sleep(3)
for i, cmd in enumerate(["ping", "hello", "ping"]):
    print(f"{time.time() - t0:7.2f} SEND {cmd}", flush=True)
    p.stdin.write((json.dumps({"id": i + 1, "cmd": cmd, "args": {}}) + "\n").encode())
    p.stdin.flush()
    time.sleep(40 if cmd == "hello" else 3)
p.stdin.write((json.dumps({"id": 9, "cmd": "shutdown", "args": {}}) + "\n").encode())
p.stdin.flush()
time.sleep(5)
print("exit", p.poll(), flush=True)
p.kill()
