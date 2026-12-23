"""Verbindet den Server mit der Oberfläche.

Alle Zugriffe auf Fenster, Warteschlange und Einstellungen laufen im GUI-Thread: Der Zustand wird dort
regelmäßig abgebildet (``Hub.publish``), Befehle der Server-Threads werden per Signal dorthin übergeben.
"""
from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from .. import APP_NAME, APP_VERSION, langs, paths
from ..jobs import model as M
from ..jobs.model import JobItem
from ..jobs.processor import default_output_dir
from ..text.extract import SUPPORTED_EXTENSIONS
from ..tts import catalog, runtime
from . import netinfo, winconf
from .server import CommandError, Hub, ServerRunner
from .store import DeviceStore

log = logging.getLogger(__name__)

STATUS_CODES = {
    M.WAITING: "waiting", M.EXTRACTING: "extracting", M.OCR: "ocr", M.PREPARING: "preparing", M.LOADING: "loading",
    M.SYNTH: "synth", M.ENCODING: "encoding", M.DONE: "done", M.ERROR: "error", M.CANCELLED: "cancelled",
    M.SKIPPED: "skipped", M.PAUSED: "paused",
}
LIBRARY_MAX = 300
COMMAND_TIMEOUT = 20


def _local_only() -> bool:
    return os.environ.get("ADVTTS_REMOTE_LOCAL") == "1"


def file_key(p: Path) -> str:
    return hashlib.sha256(str(p).encode("utf-8", "surrogatepass")).hexdigest()[:32]


class RemoteBridge(QObject):
    changed = Signal()  # Server gestartet/beendet, Gerät gekoppelt …
    paired = Signal(str)
    _invoke = Signal(object)

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.s = win.s
        folder = paths.data_dir() / "remote"
        self.store = DeviceStore(folder / "devices.json")
        self.hub = Hub()
        self.runner = ServerRunner(folder, self.hub, self.store)
        self.error = ""  # Grund, falls der Start fehlschlug
        self._files: dict[str, Path] = {}
        self._lib: dict[str, Path] = {}
        self._out_dir = Path()
        self._slow: dict = {}
        self._slow_at = 0.0
        self._addr: dict[str, list[str]] = {"lan": [], "tailscale": []}

        self.hub.command = self._command
        self.hub.find_file = self._find_file
        self.hub.library = self._library
        self.hub.accepts = lambda ext: ext in SUPPORTED_EXTENSIONS
        self.hub.route_allowed = self._route_allowed
        self.hub.on_paired = self.paired.emit
        self._invoke.connect(self._run_invoked, Qt.QueuedConnection)
        self.paired.connect(lambda *_: self.changed.emit())

        self.timer = QTimer(self)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self.publish)

    # ------------------------------------------------------------ Ein/Aus
    def apply_settings(self) -> None:
        """Server passend zu den Einstellungen starten, neu starten oder beenden."""
        s = self.s
        want = s.remote_enabled and (s.remote_lan or s.remote_tailscale)
        self.error = ""
        if want and (not self.runner.running or self.runner.port != s.remote_port):
            try:
                # Tests: nur auf dem eigenen Rechner erreichbar (keine Firewall-Rückfrage)
                self.runner.start(s.remote_port, "127.0.0.1" if _local_only() else "0.0.0.0")
            except OSError as e:
                self.error = "port"
                log.error("Fernzugriff: Port %s nicht verfügbar (%s)", s.remote_port, e.strerror or e)
            except Exception:  # noqa: BLE001
                self.error = "start"
                log.exception("Fernzugriff konnte nicht gestartet werden")
        elif not want and self.runner.running:
            self.runner.stop()
        if self.runner.running:
            self._slow_at = 0.0
            self.publish()
            self.timer.start()
        else:
            self.timer.stop()
        winconf.keep_awake(self.runner.running and s.remote_keep_awake)
        self.changed.emit()

    def stop(self) -> None:
        self.timer.stop()
        self.runner.stop()
        winconf.keep_awake(False)

    def _route_allowed(self, route: str) -> bool:
        if route == "lan":
            return self.s.remote_lan
        if route == "tailscale":
            return self.s.remote_tailscale
        return route == "local" and _local_only()

    def active_addresses(self) -> dict[str, list[str]]:
        if _local_only():
            return {"lan": ["127.0.0.1"], "tailscale": []}
        a = netinfo.addresses()
        return {"lan": a["lan"] if self.s.remote_lan else [], "tailscale": a["tailscale"] if self.s.remote_tailscale else []}

    def pairing_link(self) -> str:
        """Öffnet eine Kopplung und liefert den Inhalt des QR-Codes."""
        import base64
        import json

        a = self.active_addresses()
        data = {
            "v": 1, "n": netinfo.host_name(), "i": self.store.server_id, "p": self.runner.port,
            "l": a["lan"], "t": a["tailscale"], "f": self.runner.fingerprint, "c": self.store.open_pairing(),
        }
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return "advtts://pair?d=" + base64.urlsafe_b64encode(raw).decode().rstrip("=")

    # ------------------------------------------------------------ Zustand (GUI-Thread)
    def _slow_state(self) -> dict:
        """Angaben, für die Dateien gelesen werden – höchstens alle 10 s neu ermitteln."""
        now = time.monotonic()
        if self._slow and now - self._slow_at < 10:
            return self._slow
        self._slow_at = now
        engines = [e for e in catalog.ENGINES.values() if any(catalog.is_installed(m) for m in catalog.models_for_engine(e.id))]
        eng = self.s.engine
        self._addr = self.active_addresses()
        self._slow = {
            "ready": runtime.status().installed and catalog.engine_ready(eng, self.s.language),
            "engines": [{"id": e.id, "name": e.name} for e in engines],
            # leere Liste: für diese Sprache fehlt am PC das Modell
            "voices": {lg: [{"id": v.id, "name": v.name, "native": v.native(lg)} for v in catalog.voices_for(eng, lg)] for lg in langs.CODES},
            "default": {lg: v.id if (v := catalog.default_voice(eng, lg)) else "" for lg in langs.CODES},
        }
        return self._slow

    def publish(self) -> None:
        try:
            self.hub.publish(self._snapshot())
        except Exception:  # noqa: BLE001
            log.exception("Fernzugriff: Zustand konnte nicht ermittelt werden")

    def _snapshot(self) -> dict:
        w, s = self.win, self.s
        slow = self._slow_state()
        running = w.ctrl.running
        p = w.ctrl.processor if running else None
        cur = p.current if p else None
        files: dict[str, Path] = {}
        items = []
        for it in w.queue.items:
            outs = []
            for o in it.outputs:
                k = file_key(o)
                files[k] = o
                outs.append({"key": k, "name": o.name})
            items.append({
                "id": it.id, "name": it.display_name, "format": it.fmt, "status": STATUS_CODES.get(it.status, "waiting"),
                "lang": it.lang, "done": it.chunks_done, "total": it.chunks_total, "fraction": round(it.fraction, 3),
                "seconds": round(it.audio_seconds or it.est_audio_seconds), "seconds_exact": bool(it.audio_seconds),
                "error": it.error, "warnings": list(it.warnings), "outputs": outs, "remote": it.remote,
                "queued": it in w._auto_items,
            })
        self._files = files
        self._out_dir = Path(s.output_dir) if s.output_dir else default_output_dir()
        batch = w._batch_items if running else []
        eta = p.eta_seconds() if p and cur is not None and cur.chunks_done >= 3 else None
        ei = w._engine_info
        voices = {}
        for lg in langs.CODES:
            ids = [v["id"] for v in slow["voices"][lg]]
            want = s.voices.get(lg, "")
            voices[lg] = want if want in ids else slow["default"][lg]
        return {
            "app": APP_NAME, "version": APP_VERSION, "server": netinfo.host_name(), "server_id": self.store.server_id,
            "port": self.runner.port, "lan": self._addr["lan"], "tailscale": self._addr["tailscale"],
            "running": running, "paused": bool(p and p.paused), "ready": slow["ready"],
            "current": cur.id if cur is not None else None,
            "progress": round(sum(i.fraction for i in batch) / len(batch), 3) if batch else 0,
            "batch_done": sum(1 for i in batch if i.status in M.FINAL_STATES), "batch_total": len(batch),
            "elapsed": int(time.monotonic() - w.ctrl.started_at) if running else 0,
            "eta": int(eta) if eta is not None else None,
            "device": "gpu" if str(ei.get("device", "")).startswith("cuda") else "cpu" if ei.get("device") else "",
            "gpu": ei.get("gpu_name") or "",
            "items": items,
            "settings": {
                "language": s.language, "engine": s.engine, "voices": voices,
                "voice_de": voices["de"], "voice_en": voices["en"],  # für die Android-App bis Version 1
                "speed": s.speed, "bitrate": s.bitrate_kbps,
                "split_mode": s.split_mode, "split_minutes": s.split_minutes, "on_existing": s.on_existing,
            },
            "options": {"engines": slow["engines"], "languages": list(langs.CODES), "voices": slow["voices"],
                        "voices_de": slow["voices"]["de"], "voices_en": slow["voices"]["en"],
                        "bitrates": [w.cmb_bitrate.itemData(i) for i in range(w.cmb_bitrate.count())]},
            "formats": sorted(e.lstrip(".") for e in SUPPORTED_EXTENSIONS),
        }

    # ------------------------------------------------------------ Dateien (Server-Threads)
    def _library(self) -> list[dict]:
        found = []
        try:
            with os.scandir(self._out_dir) as entries:
                for e in entries:
                    if e.name.lower().endswith(".mp3") and e.is_file():
                        st = e.stat()
                        found.append((st.st_mtime, st.st_size, Path(e.path)))
        except OSError:
            pass
        found.sort(key=lambda x: x[0], reverse=True)
        found = found[:LIBRARY_MAX]
        self._lib = {file_key(p): p for _, _, p in found}
        return [{"key": file_key(p), "name": p.name, "size": size, "modified": int(mt)} for mt, size, p in found]

    def _find_file(self, key: str) -> Path | None:
        p = self._files.get(key) or self._lib.get(key)
        if p is None:
            self._library()
            p = self._lib.get(key)
        return p

    # ------------------------------------------------------------ Befehle
    def _command(self, name: str, args: dict) -> dict:
        """Aus einem Server-Thread: Befehl im GUI-Thread ausführen und auf das Ergebnis warten."""
        box = {"name": name, "args": args, "event": threading.Event(), "result": None, "error": None, "dropped": False,
               "lock": threading.Lock()}
        self._invoke.emit(box)
        if not box["event"].wait(COMMAND_TIMEOUT):
            with box["lock"]:
                if not box["event"].is_set():
                    box["dropped"] = True  # später nicht mehr ausführen, die App hat bereits „nicht möglich“ gemeldet
                    raise CommandError("app_busy", 503)
        if box["error"] is not None:
            raise box["error"]
        return box["result"] or {}

    def _run_invoked(self, box: dict) -> None:
        with box["lock"]:
            if box["dropped"]:
                return
            try:
                box["result"] = getattr(self, f"_do_{box['name']}")(**box["args"])
            except CommandError as e:
                box["error"] = e
            except Exception as e:  # noqa: BLE001
                log.exception("Fernzugriff: Befehl %s fehlgeschlagen", box["name"])
                box["error"] = CommandError("internal", 500)
                box["error"].__cause__ = e
            self.publish()
            box["event"].set()

    @staticmethod
    def _check(code: str) -> dict:
        if code:
            raise CommandError(code)
        return {}

    def _item(self, item_id: int) -> JobItem:
        for it in self.win.queue.items:
            if it.id == item_id:
                return it
        raise CommandError("item_missing", 404)

    def _do_start(self) -> dict:
        w = self.win
        if w.ctrl.running:
            waiting = [i for i in w.queue.items if i.status == M.WAITING and i not in w._batch_items]
            if not waiting:
                raise CommandError("busy")
            return self._check(w.start_or_enqueue(waiting))
        return self._check(w.start_processing(interactive=False))

    def _do_restart_all(self) -> dict:
        if self.win.ctrl.running:
            raise CommandError("busy")
        return self._check(self.win.start_processing(only=list(self.win.queue.items), interactive=False))

    def _do_pause(self) -> dict:
        if not self.win.ctrl.running:
            raise CommandError("not_running")
        if not self.win.ctrl.processor.paused:
            self.win.toggle_pause()
        return {}

    def _do_resume(self) -> dict:
        if not self.win.ctrl.running:
            raise CommandError("not_running")
        if self.win.ctrl.processor.paused:
            self.win.toggle_pause()
        return {}

    def _do_cancel_current(self) -> dict:
        if not self.win.ctrl.running:
            raise CommandError("not_running")
        self.win.cancel_current()
        return {}

    def _do_cancel_all(self) -> dict:
        if not self.win.ctrl.running:
            raise CommandError("not_running")
        self.win.cancel_all()
        return {}

    def _do_clear_finished(self) -> dict:
        self.win.remove_items([i for i in self.win.queue.items if i.status in M.FINAL_STATES])
        return {}

    def _do_item_remove(self, id: int) -> dict:  # noqa: A002
        it = self._item(id)
        if self.win.ctrl.running and it in self.win._batch_items and it.status not in M.FINAL_STATES:
            raise CommandError("item_active")
        self.win.remove_items([it])
        return {}

    def _do_item_retry(self, id: int) -> dict:  # noqa: A002
        it = self._item(id)
        if it.status not in M.FINAL_STATES:
            raise CommandError("item_active")
        it.reset()
        self.win.queue.refresh(it)
        return self._check(self.win.start_or_enqueue([it]))

    def _added(self, it: JobItem, start: bool) -> dict:
        """Neuer Eintrag ist in der Liste; ein nicht möglicher Start ist kein Fehler der Übertragung."""
        note = self.win.start_or_enqueue([it]) if start else ""
        return {"id": it.id, "start_error": note}

    def _do_add_file(self, path: Path, name: str, start: bool) -> dict:
        it = JobItem(path, name, path.suffix.lower().lstrip("."), remote=True)
        self.win.queue.add([it])
        self.win._update_controls()
        log.info("Fernzugriff: Datei empfangen (%s, %.1f MB)", it.fmt, path.stat().st_size / 2**20)
        return self._added(it, start)

    def _do_add_text(self, text: str, name: str, start: bool) -> dict:
        it = self.win.add_text_item(name or " ".join(text.split()[:6])[:60], text)
        it.remote = True
        self.win._update_controls()
        return self._added(it, start)

    def _do_settings(self, **new) -> dict:
        w, s = self.win, self.s
        engines = {e["id"] for e in self._slow_state()["engines"]}

        def voice_ok(lang: str, vid) -> bool:
            return any(v.id == vid for v in catalog.voices_for(new.get("engine", s.engine), lang))

        rules = {
            "language": lambda v: v in ("auto", *langs.CODES),
            "engine": lambda v: v in engines and not w.ctrl.running,
            "voices": lambda v: isinstance(v, dict) and all(lg in langs.CODES and voice_ok(lg, x) for lg, x in v.items()),
            "voice_de": lambda v: voice_ok("de", v),
            "voice_en": lambda v: voice_ok("en", v),
            "speed": lambda v: isinstance(v, (int, float)) and 0.7 <= v <= 1.5,
            "bitrate": lambda v: w.cmb_bitrate.findData(v) >= 0,
            "split_mode": lambda v: w.cmb_split.findData(v) >= 0,
            "split_minutes": lambda v: isinstance(v, int) and 1 <= v <= 600,
            "on_existing": lambda v: w.cmb_existing.findData(v) >= 0,
        }
        for k, v in new.items():
            if k not in rules:
                raise CommandError("bad_setting", 400)
            if not rules[k](v):
                raise CommandError("bad_setting", 400)
        # über die Bedienelemente setzen, damit Fenster und Einstellungen übereinstimmen
        if "engine" in new:
            w._set_combo(w.cmb_engine, new["engine"])
        for lang, vid in {**{lg: new[f"voice_{lg}"] for lg in ("de", "en") if f"voice_{lg}" in new}, **new.get("voices", {})}.items():
            w.set_voice(lang, vid)
        for key, cmb in (("language", w.cmb_lang), ("bitrate", w.cmb_bitrate), ("on_existing", w.cmb_existing)):
            if key in new:
                w._set_combo(cmb, new[key])
        if "speed" in new:
            w.sld_speed.setValue(int(round(new["speed"] * 100)))
        if "split_minutes" in new:
            s.split_minutes = new["split_minutes"]
        if "split_mode" in new:
            w._set_combo(w.cmb_split, new["split_mode"])
        if "split_minutes" in new and w.cmb_split.currentData() == "minutes":
            w.spn_split.setValue(new["split_minutes"])
        s.save()
        self._slow_at = 0.0
        return {}
