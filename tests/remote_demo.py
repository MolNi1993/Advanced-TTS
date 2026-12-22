"""Startet das echte Hauptfenster mit Sprach-Attrappe und Fernzugriff auf 127.0.0.1 – Gegenstelle für Tests der Android-App.

Aufruf: python tests/remote_demo.py <ordner> [verzögerung je Abschnitt in s] [port]
Befehle über die Standardeingabe: pair (gibt den Inhalt eines neuen QR-Codes aus), stop / start (Server aus/ein), quit
"""
import os
import socket
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_tts  # noqa: E402

base = Path(sys.argv[1])
fake_tts.env(base / "home")
from advtts.remote import netinfo  # noqa: E402

netinfo.host_name = lambda: "Demo-PC"
if os.environ.get("ADVTTS_DEMO_LAN"):  # für Bildschirmfotos: Verbindung wie im WLAN anzeigen
    netinfo.classify = lambda address: "lan"
port = int(sys.argv[3]) if len(sys.argv) > 3 else 0
if not port:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
app, w = fake_tts.make_window(base / "mp3", delay=float(sys.argv[2]) if len(sys.argv) > 2 else 0.05, port=port,
                            **({"ui_language": os.environ["ADVTTS_DEMO_LANG"]} if os.environ.get("ADVTTS_DEMO_LANG") else {}))


def enable(on):
    w.s.remote_enabled = on
    w.remote.apply_settings()
    return "ok"


COMMANDS = {"pair": lambda: w.remote.pairing_link(), "stop": lambda: enable(False), "start": lambda: enable(True)}


def commands():
    print("READY", flush=True)
    for line in sys.stdin:
        fn = COMMANDS.get(line.strip())
        if fn is None:
            break
        w.remote._do_test = lambda fn=fn: {"r": fn()}
        print(w.remote._command("test", {})["r"], flush=True)
    app.quit()


threading.Thread(target=commands, daemon=True).start()
app.exec()
w.remote.stop()
