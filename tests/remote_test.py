"""Prüft den Fernzugriff von außen: echtes Hauptfenster (offscreen), Sprach-Attrappe, HTTPS-Client.

Aufruf: python tests/remote_test.py
"""
import base64
import hashlib
import http.client
import json
import socket
import ssl
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_tts  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="advtts-remote-"))
fake_tts.env(TMP / "home")
OUT = TMP / "mp3"
PORT = 47999
app, w = fake_tts.make_window(OUT, delay=0.08, port=PORT)

from advtts.jobs import model as M  # noqa: E402
from advtts.remote import inbox, netinfo, server as srv  # noqa: E402

ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
checks = []


def ok(name, cond, info=""):
    checks.append((name, bool(cond)))
    print(("ok   " if cond else "FEHLER ") + name, info if not cond else "", flush=True)


class Client:
    def __init__(self, token=None):
        self.token = token
        self.c = None

    def req(self, method, path, body=None, headers=None, raw=False):
        h = dict(headers or {})
        if self.token:
            h["Authorization"] = "Bearer " + self.token
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        for attempt in (0, 1):
            if self.c is None:
                self.c = http.client.HTTPSConnection("127.0.0.1", PORT, context=ctx, timeout=40)
            try:
                self.c.request(method, "/api/v1" + path, body=body, headers=h)
                r = self.c.getresponse()
                data = r.read()
                break
            except (http.client.HTTPException, OSError):
                self.c.close()
                self.c = None
                if attempt:
                    raise
        if r.getheader("Connection") == "close":
            self.c.close()
            self.c = None
        return (r, data) if raw else (r.status, json.loads(data or b"{}"))


def gui(fn):
    """Funktion im GUI-Thread ausführen."""
    ev, box = threading.Event(), []

    def run():
        try:
            box.append(fn())
        finally:
            ev.set()

    w.remote._do_test = lambda **_: run() or {}
    w.remote._command("test", {})
    return box[0] if box else None


def wait(c, pred, timeout=60):
    rev, end = 0, time.monotonic() + timeout
    while time.monotonic() < end:
        st, s = c.req("GET", f"/state?since={rev}&wait=3")
        rev = s["rev"]
        if pred(s):
            return s
    raise AssertionError("Zeitüberschreitung: " + json.dumps({k: s[k] for k in ("running", "paused")}) + str([(i["name"], i["status"]) for i in s["items"]]))


TEXT = "Das ist ein kurzer Satz für den Test. " * 60


def run():
    c = Client()
    st, d = c.req("GET", "/hello")
    ok("hello ohne Kopplung", st == 200 and d["app"] == "advtts")
    ok("Zustand ohne Schlüssel gesperrt", c.req("GET", "/state")[0] == 401)
    ok("falscher Schlüssel gesperrt", Client("falsch").req("GET", "/state")[0] == 401)
    ok("Koppeln ohne offenen Code", c.req("POST", "/pair", {"code": "", "device": "x"})[0] == 403)
    link = gui(lambda: w.remote.pairing_link())
    raw = link.split("d=")[1]
    qr = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    with socket.create_connection(("127.0.0.1", PORT)) as s0, ctx.wrap_socket(s0) as s1:
        der = s1.getpeercert(True)
        ok("TLS 1.3/1.2", s1.version() in ("TLSv1.3", "TLSv1.2"), s1.version())
    fp = base64.urlsafe_b64encode(hashlib.sha256(der).digest()).decode().rstrip("=")
    ok("Fingerabdruck im QR-Code stimmt", fp == qr["f"])
    ok("falscher Einmalcode", c.req("POST", "/pair", {"code": "nein", "device": "x"})[0] == 403)
    st, d = c.req("POST", "/pair", {"code": qr["c"], "device": "Testhandy"})
    ok("Kopplung", st == 200 and len(d["token"]) > 30)
    ok("Einmalcode nur einmal gültig", c.req("POST", "/pair", {"code": qr["c"], "device": "y"})[0] == 403)
    stored = (TMP / "home/remote/devices.json").read_text()
    ok("Schlüssel nicht im Klartext gespeichert", d["token"] not in stored and "Testhandy" in stored)
    c = Client(d["token"])
    st, s = c.req("GET", "/state")
    ok("Zustand", st == 200 and s["ready"] and s["items"] == [] and s["options"]["voices_de"])
    ok("Start bei leerer Liste", c.req("POST", "/action/start", {}) == (409, {"error": "empty"}))
    ok("Pause ohne Umwandlung", c.req("POST", "/action/pause", {}) == (409, {"error": "not_running"}))
    ok("unbekannte Pfade", c.req("GET", "/nix")[0] == 404 and c.req("POST", "/action/shutdown", {})[0] == 404
       and c.req("GET", "/state/1/2")[0] == 404 and c.req("GET", "/files/..%2f..%2fetc")[0] == 404)

    # Uploads
    up = lambda name, data, q="": c.req("POST", f"/upload?name={quote(name)}{q}", data)  # noqa: E731
    st, d = up("Kapitel 1 – Größe & Maß.txt", TEXT.encode(), "&id=u1")
    ok("Datei senden (nur einreihen)", st == 200 and d["start_error"] == "", str(d))
    st, d2 = up("Kapitel 1 – Größe & Maß.txt", TEXT.encode(), "&id=u1")
    ok("Wiederholung nicht doppelt", d2.get("duplicate") and d2["id"] == d["id"])
    ok("nicht unterstützter Typ", up("a.exe", b"MZ")[0] == 415)
    ok("leere Datei", up("a.txt", b"")[0] == 400)
    st, d3 = up("../../boese\\..\\x.txt", b"Hallo Welt.")
    src = gui(lambda: [str(i.source) for i in w.queue.items if i.id == d3["id"]][0])
    ok("Pfad im Dateinamen entschärft", Path(src).name == "x.txt" and Path(src).parent.parent == inbox.root(), src)
    ok("Eintrag entfernen löscht Datei", c.req("POST", f"/items/{d3['id']}/remove", {})[0] == 200 and not Path(src).exists())
    s = c.req("GET", "/state")[1]
    ok("Liste hat 1 Eintrag mit Originalname", [i["name"] for i in s["items"]] == ["Kapitel 1 – Größe & Maß.txt"], str(s["items"]))
    # abgebrochener Upload hinterlässt nichts
    n0 = len(list(inbox.root().iterdir()))
    with socket.create_connection(("127.0.0.1", PORT)) as s0:
        t = ctx.wrap_socket(s0)
        t.sendall(f"POST /api/v1/upload?name=z.txt HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {c.token}\r\nContent-Length: 5000\r\n\r\nabc".encode())
        time.sleep(0.3)
        t.close()
    time.sleep(0.6)
    ok("abgebrochener Upload aufgeräumt", len(list(inbox.root().iterdir())) == n0)

    # Einstellungen
    v = s["options"]["voices_de"][-1]["id"]
    st, _ = c.req("POST", "/settings", {"speed": 1.2, "voice_de": v, "bitrate": 128, "split_mode": "none"})
    s = wait(c, lambda s: s["settings"]["speed"] == 1.2)
    ok("Einstellungen übernommen", st == 200 and s["settings"]["voice_de"] == v and w.s.voices["de"] == v and w.s.bitrate_kbps == 128
       and gui(lambda: w.sld_speed.value()) == 120)
    st, _ = c.req("POST", "/settings", {"voices": {"hi": "libra/omar", "fr": "libra/sofia"}, "language": "hi"})
    s = wait(c, lambda s: s["settings"]["language"] == "hi")
    ok("Stimmen und Sprache für alle elf Sprachen", st == 200 and s["settings"]["voices"]["hi"] == "libra/omar" and w.s.voices["fr"] == "libra/sofia"
       and len(s["options"]["languages"]) == 11 and all(s["options"]["voices"][lg] for lg in s["options"]["languages"]), s["settings"])
    ok("falsche Stimme oder Sprache abgelehnt", c.req("POST", "/settings", {"voices": {"hi": "gibt-es-nicht"}})[0] == 400
       and c.req("POST", "/settings", {"voices": {"xx": "libra/omar"}})[0] == 400 and c.req("POST", "/settings", {"language": "xx"})[0] == 400)
    c.req("POST", "/settings", {"language": "auto"})
    s = wait(c, lambda s: s["settings"]["language"] == "auto")
    ok("ungültige Einstellungen abgelehnt", c.req("POST", "/settings", {"speed": 9})[0] == 400
       and c.req("POST", "/settings", {"output_dir": "C:/"})[0] == 400 and w.s.speed == 1.2 and w.s.output_dir == str(OUT))

    # Ablauf: Start, Nachreihen während der Umwandlung, Pause, fertig
    ok("Start", c.req("POST", "/action/start", {})[0] == 200)
    s = wait(c, lambda s: s["running"] and any(i["done"] > 1 for i in s["items"]))
    ok("Fortschritt sichtbar", 0 < s["progress"] < 1 and s["current"])
    st, d = up("Nachzügler.txt", b"Dieser Text kommt waehrend der Umwandlung dazu.", "&start=1")
    st2, d2 = c.req("POST", "/text", {"text": "Direkt eingegebener Text vom Handy.", "name": "Notiz: 1/2", "start": True})
    s = wait(c, lambda s: len(s["items"]) == 3)
    ok("während der Umwandlung eingereiht", st == st2 == 200 and sum(i["queued"] for i in s["items"]) == 2)
    ok("laufenden Eintrag nicht entfernbar", c.req("POST", f"/items/{s['current']}/remove", {}) == (409, {"error": "item_active"}))
    c.req("POST", "/action/pause", {})
    s = wait(c, lambda s: s["paused"] and s["items"][0]["status"] == "paused")
    n = s["items"][0]["done"]
    time.sleep(1)
    ok("Pause hält an", c.req("GET", "/state")[1]["items"][0]["done"] == n)
    c.req("POST", "/action/resume", {})
    s = wait(c, lambda s: all(i["status"] == "done" for i in s["items"]) and not s["running"], 90)
    ok("alles fertig, auch Nachgereihtes", True)
    ok("Startwunsch, wenn alles fertig ist", c.req("POST", "/action/start", {}) == (409, {"error": "all_done"}))
    names = sorted(o["name"] for i in s["items"] for o in i["outputs"])
    ok("MP3-Namen", names == ["Kapitel 1 – Größe & Maß.mp3", "Nachzügler.mp3", "Notiz_ 1_2.mp3"], str(names))

    # Herunterladen und Teilabruf
    key = s["items"][0]["outputs"][0]["key"]
    full = (OUT / "Kapitel 1 – Größe & Maß.mp3").read_bytes()
    r, data = c.req("GET", f"/files/{key}", raw=True)
    ok("MP3 vollständig", r.status == 200 and data == full and r.getheader("Content-Type") == "audio/mpeg")
    r, data = c.req("GET", f"/files/{key}", headers={"Range": "bytes=1000-1999"}, raw=True)
    ok("Teilabruf", r.status == 206 and data == full[1000:2000] and r.getheader("Content-Range") == f"bytes 1000-1999/{len(full)}")
    r, data = c.req("GET", f"/files/{key}", headers={"Range": "bytes=-100"}, raw=True)
    ok("Teilabruf vom Ende", data == full[-100:])
    ok("Teilabruf hinter dem Ende", c.req("GET", f"/files/{key}", headers={"Range": f"bytes={len(full)}-"}, raw=True)[0].status == 416)
    lib = c.req("GET", "/library")[1]["files"]
    ok("Bibliothek", {f["name"] for f in lib} == set(names))
    (OUT / "geheim.txt").write_text("x")
    from advtts.remote.bridge import file_key
    ok("nur MP3-Dateien abrufbar", c.req("GET", "/files/" + file_key(OUT / "geheim.txt"))[0] == 404)

    # Alles abbrechen verwirft auch Nachgereihtes
    c.req("POST", "/action/clear_finished", {})
    ok("Liste geleert", c.req("GET", "/state")[1]["items"] == [] and not list(inbox.root().iterdir()))
    up("Lang.txt", (TEXT * 3).encode(), "&start=1")
    wait(c, lambda s: s["running"] and s["items"][0]["done"] > 0)
    up("Danach.txt", b"Danach kommt noch etwas.", "&start=1")
    c.req("POST", "/action/cancel_all", {})
    s = wait(c, lambda s: not s["running"])
    time.sleep(1.2)
    s = c.req("GET", "/state")[1]
    ok("Alles abbrechen", [i["status"] for i in s["items"]] == ["cancelled", "waiting"] and not s["running"], str([i["status"] for i in s["items"]]))
    ok("Erneut versuchen", c.req("POST", f"/items/{s['items'][1]['id']}/remove", {})[0] == 200
       and c.req("POST", f"/items/{s['items'][0]['id']}/retry", {})[0] == 200)
    wait(c, lambda s: s["running"])
    c.req("POST", "/action/cancel_current", {})
    s = wait(c, lambda s: not s["running"])
    ok("Aktuelle Datei abbrechen", s["items"][0]["status"] == "cancelled")

    # Rückfragen: am PC darf kein Fenster aufgehen
    from advtts.tts import runtime
    old = runtime.status
    runtime.status = lambda: runtime.RuntimeStatus(False, None, None, {})
    ok("fehlende Laufzeit als Meldung statt Fenster", c.req("POST", "/action/start", {}) == (409, {"error": "not_ready"}))
    runtime.status = old

    # Long-Poll wartet und meldet Änderungen sofort
    rev = c.req("GET", "/state")[1]["rev"]
    t0 = time.monotonic()
    c.req("GET", f"/state?since={rev}&wait=2")
    ok("Warten ohne Änderung", 1.8 < time.monotonic() - t0 < 4)
    threading.Timer(0.5, lambda: Client(c.token).req("POST", "/text", {"text": "Neu", "name": "n"})).start()
    rev = c.req("GET", "/state")[1]["rev"]
    t0 = time.monotonic()
    c.req("GET", f"/state?since={rev}&wait=20")
    ok("Änderung wird sofort gemeldet", time.monotonic() - t0 < 3)

    # Zugriffswege
    ok("Einordnung der Adressen", [netinfo.classify(a) for a in ("192.168.1.5", "10.0.0.2", "172.20.1.1", "100.101.102.103", "8.8.8.8", "100.200.0.1", "127.0.0.1", "::1")]
       == ["lan", "lan", "lan", "tailscale", "other", "other", "local", "other"])
    allowed = w.remote._route_allowed
    ok("öffentliche Adressen gesperrt", not allowed("other") and allowed("lan") and allowed("tailscale"))
    w.s.remote_lan = False
    ok("Weg einzeln abschaltbar", not allowed("lan") and allowed("tailscale"))
    w.s.remote_lan = True
    w.remote.hub.route_allowed = lambda r: False
    try:
        Client(c.token).req("GET", "/state")
        ok("gesperrter Weg bekommt keine Verbindung", False)
    except OSError:
        ok("gesperrter Weg bekommt keine Verbindung", True)
    w.remote.hub.route_allowed = allowed

    # Entfernen wirkt sofort, auch auf eine wartende Anfrage
    res = []
    rev = c.req("GET", "/state")[1]["rev"]
    th = threading.Thread(target=lambda: res.append(Client(c.token).req("GET", f"/state?since={rev}&wait=3")[0]))
    th.start()
    time.sleep(0.3)
    w.remote.store.remove(w.remote.store.devices()[0].id)
    th.join()
    ok("entferntes Gerät gesperrt", res == [401] and c.req("GET", "/state")[0] == 401, str(res))
    bad = Client("x" * 43)
    codes = [bad.req("GET", "/state")[0] for _ in range(35)]
    ok("Bremse bei vielen falschen Schlüsseln", codes[-1] == 429 and codes[0] == 401)

    # Aus- und wieder einschalten: bestehende Verbindungen werden getrennt, danach geht es normal weiter
    raw = http.client.HTTPSConnection("127.0.0.1", PORT, context=ctx, timeout=10)
    raw.request("GET", "/api/v1/hello")
    raw.getresponse().read()

    def restart():
        w.s.remote_enabled = False
        w.remote.apply_settings()
        w.s.remote_enabled = True
        w.remote.apply_settings()
        return w.remote.runner.running
    ev0, box0 = threading.Event(), []
    QTimer.singleShot(0, w, lambda: (box0.append(restart()), ev0.set()))
    ev0.wait(10)
    try:
        raw.sock.settimeout(5)
        raw.request("GET", "/api/v1/hello")
        cut = raw.getresponse().status != 200
    except OSError:
        cut = True
    except http.client.HTTPException:
        cut = True
    ok("Ausschalten trennt offene Verbindungen", cut)
    ok("nach dem Einschalten wieder erreichbar", box0 == [True] and Client().req("GET", "/hello")[0] == 200)

    # Belegter Port
    def busy():
        blocker = socket.socket()
        blocker.bind(("127.0.0.1", PORT + 1))
        blocker.listen()
        w.s.remote_port = PORT + 1
        w.remote.apply_settings()
        e = w.remote.error
        blocker.close()
        return e
    ev, box = threading.Event(), []
    QTimer.singleShot(0, w, lambda: (box.append(busy()), ev.set()))
    ev.wait(10)
    ok("belegter Port wird gemeldet", box == ["port"] and not w.remote.runner.running)


from PySide6.QtCore import QTimer  # noqa: E402


def main():
    try:
        run()
    except Exception:
        traceback.print_exc()
        checks.append(("Ausnahme", False))
    finally:
        QTimer.singleShot(0, app, app.quit)


w.show()
threading.Thread(target=main, daemon=True).start()
app.exec()
w.remote.stop()
bad = [n for n, good in checks if not good]
print(f"{len(checks) - len(bad)}/{len(checks)} bestanden", *(["FEHLER:"] + bad if bad else []))
sys.exit(1 if bad else 0)
