"""Prüft das gebaute Programm samt echter Sprachausgabe über den Fernzugriff (nur auf dem eigenen Rechner erreichbar).

Aufruf: python tests/remote_exe_test.py <Advanced-TTS.exe bzw. AppImage> <Datenordner mit models und runtime> <Arbeitsordner> [Ordner mit Libra-TTS]
Mit Libra-TTS wird zusätzlich in jeder der elf Sprachen ein Text vorgelesen. Umgebungsvariablen: ADVTTS_TEST_ENGINE (qwen3, libra, piper),
ADVTTS_TEST_TIMEOUT (Sekunden je Schritt, für Rechner ohne GPU höher setzen).
"""
import hashlib
import http.client
import json
import os
import secrets
import shutil
import ssl
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

exe, data, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
PORT = 48790
LIMIT = float(os.environ.get("ADVTTS_TEST_TIMEOUT", 0))
home = work / "home"
libra = Path(sys.argv[4]) if len(sys.argv) > 4 else data / "models" / "libra-tts"
# Verknüpfungen auf Laufzeit und Modelle: beim Aufräumen immer nur die Verknüpfung entfernen, nie den Inhalt
LINKS = {home / "runtime": data / "runtime", **{home / "models" / d.name: d for d in (data / "models").iterdir() if d.is_dir() and d.name != "libra-tts"}}
if libra.is_dir():
    LINKS[home / "models" / "libra-tts"] = libra


def unlink():
    for link in LINKS:
        try:
            if link.is_symlink():
                link.unlink()
            elif link.exists():
                os.rmdir(link)
        except OSError as e:
            sys.exit(f"Verknüpfung bleibt: {e}")


unlink()
shutil.rmtree(work, ignore_errors=True)
(home / "remote").mkdir(parents=True)
(home / "models").mkdir()
for link, target in LINKS.items():
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        link.symlink_to(target.resolve(), target_is_directory=True)
token = secrets.token_urlsafe(32)
(home / "settings.json").write_text(json.dumps({"remote_enabled": True, "remote_port": PORT, "output_dir": str(work / "mp3"), "first_run_done": True,
                                                   "engine": os.environ.get("ADVTTS_TEST_ENGINE", "qwen3")}), encoding="utf-8")
(home / "remote/devices.json").write_text(json.dumps({"server_id": "exe-test", "devices": [
    {"id": "t", "name": "Test", "token_hash": hashlib.sha256(token.encode()).hexdigest(), "created": 1}]}), encoding="utf-8")
env = {**os.environ, "ADVTTS_HOME": str(home), "ADVTTS_REMOTE_LOCAL": "1"}
p = subprocess.Popen([str(exe), "--tray"], env=env)
ctx = ssl._create_unverified_context()


def req(method, path, body=None):
    c = http.client.HTTPSConnection("127.0.0.1", PORT, context=ctx, timeout=60)
    if isinstance(body, dict):
        body = json.dumps(body).encode()
    c.request(method, "/api/v1" + path, body, {"Authorization": "Bearer " + token})
    r = c.getresponse()
    return r.status, r.read()


rc = 1
try:
    t0 = time.time()
    while True:
        try:
            st, s = req("GET", "/state")
            break
        except OSError:
            if time.time() - t0 > 60 or p.poll() is not None:
                raise
            time.sleep(1)
    s = json.loads(s)
    print(f"Server bereit nach {time.time() - t0:.0f} s, {s['app']} {s['version']}, bereit={s['ready']}, Stimmen={[v['name'] for v in s['options']['voices_de']][:4]}", flush=True)
    text = "Dies ist ein Test des Fernzugriffs. Die Datei kam vom Handy, gesprochen wird sie auf dem PC. The last sentence is in English."
    st, d = req("POST", f"/upload?name={quote('Prüfung vom Handy.txt')}&start=1", text.encode())
    print("Upload", st, d.decode(), flush=True)
    seen = []
    t0 = time.time()
    while time.time() - t0 < (LIMIT or 300):
        s = json.loads(req("GET", "/state")[1])
        i = s["items"][0]
        if i["status"] not in seen:
            seen.append(i["status"])
        if not s["running"] and i["status"] in ("done", "error"):
            break
        time.sleep(0.5)
    print("Verlauf", seen, "Gerät", s["device"], s["gpu"], i["error"], f"{i['seconds']} s Audio", flush=True)
    st, mp3 = req("GET", "/files/" + i["outputs"][0]["key"])
    ok = i["status"] == "done" and st == 200 and mp3 == (work / "mp3" / i["outputs"][0]["name"]).read_bytes() and i["seconds"] >= 5
    print("MP3", i["outputs"][0]["name"], len(mp3), "OK" if ok else "FEHLER", flush=True)
    if libra.is_dir():
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        from advtts.langs import CODES, PREVIEW

        t0 = time.time()
        for lg in CODES:
            st, d = req("POST", "/text", json.dumps({"name": f"Sprache {lg}", "text": PREVIEW[lg], "start": True, "upload_id": f"lang-{lg}"}).encode())
            ok = ok and st == 200
        while time.time() - t0 < (LIMIT or 600):
            s = json.loads(req("GET", "/state")[1])
            if not s["running"] and all(i["status"] in ("done", "error") for i in s["items"]) and len(s["items"]) == 1 + len(CODES):
                break
            time.sleep(0.5)
        for lg, i in zip(CODES, s["items"][1:]):
            good = i["status"] == "done" and i["lang"] == lg and i["seconds"] >= 3
            ok = ok and good
            print(f"  {lg}: erkannt {i['lang']}, {i['seconds']} s Audio", "OK" if good else f"FEHLER {i['status']} {i['error']}", flush=True)
        print(f"Elf Sprachen in {time.time() - t0:.0f} s", flush=True)
    rc = 0 if ok else 1
finally:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    else:
        p.terminate()
    time.sleep(2)
    unlink()
sys.exit(rc)
