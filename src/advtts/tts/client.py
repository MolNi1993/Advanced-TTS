"""Prozess-Client für den TTS-Worker (JSON-Zeilen über stdin/stdout)."""
from __future__ import annotations

import collections
import itertools
import json
import logging
import queue
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .. import paths
from ..i18n import tr
from ..proc import hidden_popen_kwargs, kill_tree
from . import runtime

log = logging.getLogger(__name__)
wlog = logging.getLogger("worker")


class WorkerUnavailable(Exception):
    """Laufzeit fehlt oder Worker startet nicht."""


class WorkerCrashed(Exception):
    pass


class WorkerRequestError(Exception):
    def __init__(self, code: str, message: str, detail: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail


EventCb = Callable[[dict], None]


class WorkerClient:
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self._ids = itertools.count(1)
        self._pending: dict[int, "queue.Queue[dict]"] = {}
        self._handlers: dict[int, EventCb] = {}
        self._lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._ready = threading.Event()
        self.hello: dict = {}
        self.loaded: dict = {}
        self.engines: dict[str, dict] = {}  # geladene Engines mit ihren Angaben
        self._got_ready = False
        self._stderr_tail: "collections.deque[str]" = collections.deque(maxlen=40)
        self._use_direct = False

    # ------------------------------------------------------------ Lebenszyklus
    def is_alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self, timeout: float = 120) -> dict:
        if self.is_alive():
            return self.hello
        py = runtime.find_runtime_python()
        if py is None:
            raise WorkerUnavailable(tr("Die TTS-Laufzeit (Python + PyTorch) ist noch nicht installiert."))
        src = paths.worker_source_dir()
        if not (src / "ttsworker" / "__main__.py").exists():
            raise WorkerUnavailable(tr("Der Worker-Quellcode fehlt ({path}).", path=src))
        direct = runtime.direct_launch(py)
        attempts = [False, True] if direct else [False]
        # Merker aus früheren Starts: venv-Starter funktioniert hier nicht → gleich direkt starten
        flag = py.parent.parent.parent / "direct_launch.flag"
        if direct and (self._use_direct or flag.exists()):
            attempts = [True, False]
        for attempt_no, use_direct in enumerate(attempts):
            env = runtime.worker_env()
            if use_direct:
                exe, site_dir = direct
                cmd = [str(exe), "-u", "-X", "utf8", "-m", "ttsworker"]
                env["ADVTTS_VENV_SITE"] = str(site_dir)
            else:
                cmd = [str(py), "-u", "-X", "utf8", "-m", "ttsworker"]
            log.info("Starte TTS-Worker: %s (cwd=%s)", " ".join(cmd), src)
            self._ready.clear()
            self._got_ready = False
            self._stderr_tail.clear()
            self.proc = subprocess.Popen(
                cmd,
                cwd=str(src),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                **hidden_popen_kwargs(),
            )
            threading.Thread(target=self._read_stdout, name="worker-stdout", daemon=True).start()
            threading.Thread(target=self._read_stderr, name="worker-stderr", daemon=True).start()
            if not self._ready.wait(timeout):
                self.stop(force=True)
                raise WorkerUnavailable(tr("Der TTS-Worker hat nicht rechtzeitig geantwortet."))
            if self._got_ready:
                self._use_direct = use_direct
                try:
                    if use_direct:
                        flag.write_text("venv-Starter fehlgeschlagen, Basis-Interpreter wird direkt gestartet\n", encoding="utf-8")
                    elif flag.exists():
                        flag.unlink()
                except OSError:
                    pass
                break
            # Prozess ist vor der Bereitmeldung beendet worden
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            time.sleep(0.2)  # stderr vollständig einlesen
            detail = " | ".join(self._stderr_tail)[-600:]
            code = self.proc.poll()
            self.stop(force=True)
            log.warning("TTS-Worker beim Start beendet (Exit %s, direkter Start: %s): %s", code, use_direct, detail)
            if attempt_no == len(attempts) - 1:
                raise WorkerUnavailable(
                    tr("Der TTS-Prozess konnte nicht gestartet werden.")
                    + (f"\n{detail[-300:]}" if detail else "")
                    + "\n"
                    + tr("Ggf. in der Modellverwaltung die TTS-Laufzeit neu installieren.")
                )
            log.info("Neuer Versuch: %s", "über den venv-Starter" if attempts[attempt_no + 1] is False else "Basis-Interpreter direkt (ohne venv-Starter)")
        self.hello = self.request("hello", {}, timeout=180)
        log.info("Worker bereit: %s", self.hello)
        return self.hello

    def stop(self, force: bool = False) -> None:
        p = self.proc
        if p is None:
            return
        if not force and p.poll() is None:
            try:
                self.request("shutdown", {}, timeout=15)
            except Exception:  # noqa: BLE001
                pass
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        if p.poll() is None:
            kill_tree(p.pid)
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        self.proc = None
        self.loaded = {}
        self.engines = {}
        self._fail_all(tr("Worker beendet"))

    # ------------------------------------------------------------ Kommunikation
    def _read_stdout(self) -> None:
        p = self.proc
        assert p is not None and p.stdout is not None
        for raw in p.stdout:
            try:
                msg = json.loads(raw.decode("utf-8", "replace"))
            except json.JSONDecodeError:
                wlog.info("%s", raw.decode("utf-8", "replace").rstrip())
                continue
            t = msg.get("type")
            if t == "ready":
                self._got_ready = True
                self._ready.set()
            elif t == "response":
                q = self._pending.get(msg.get("id"))
                if q is not None:
                    q.put(msg)
            elif t == "event":
                cb = self._handlers.get(msg.get("id"))
                if cb is not None:
                    try:
                        cb(msg)
                    except Exception:  # noqa: BLE001
                        log.exception("Fehler im Event-Handler")
        self._ready.set()
        self._fail_all(tr("Worker-Prozess beendet"))

    def _read_stderr(self) -> None:
        p = self.proc
        assert p is not None and p.stderr is not None
        for raw in p.stderr:
            line = raw.decode("utf-8", "replace").rstrip()
            if line:
                self._stderr_tail.append(line[:500])
                wlog.info("%s", line[:2000])

    def _fail_all(self, reason: str) -> None:
        with self._lock:
            for q in self._pending.values():
                q.put({"type": "crash", "reason": reason})

    def request(self, cmd: str, args: dict[str, Any], timeout: float | None = None, on_event: EventCb | None = None) -> dict:
        if not self.is_alive():
            raise WorkerCrashed(tr("Der TTS-Worker läuft nicht."))
        rid = next(self._ids)
        q: "queue.Queue[dict]" = queue.Queue()
        with self._lock:
            self._pending[rid] = q
            if on_event:
                self._handlers[rid] = on_event
        try:
            line = json.dumps({"id": rid, "cmd": cmd, "args": args}, ensure_ascii=False) + "\n"
            with self._send_lock:
                assert self.proc is not None and self.proc.stdin is not None
                self.proc.stdin.write(line.encode("utf-8"))
                self.proc.stdin.flush()
            deadline = None if timeout is None else time.monotonic() + timeout
            while True:
                remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
                try:
                    msg = q.get(timeout=1.0 if remaining is None else min(1.0, remaining))
                except queue.Empty:
                    if not self.is_alive():
                        raise WorkerCrashed(tr("Der TTS-Worker wurde unerwartet beendet."))
                    if deadline is not None and time.monotonic() >= deadline:
                        raise TimeoutError(tr("Zeitüberschreitung bei Worker-Befehl {cmd}", cmd=cmd))
                    continue
                if msg.get("type") == "crash":
                    raise WorkerCrashed(msg.get("reason", tr("Worker beendet")))
                if msg.get("ok"):
                    return msg.get("result") or {}
                err = msg.get("error") or {}
                raise WorkerRequestError(err.get("code", "error"), err.get("message", tr("Unbekannter Fehler")), err.get("detail", ""))
        except (BrokenPipeError, OSError) as e:
            raise WorkerCrashed(tr("Verbindung zum Worker unterbrochen: {error}", error=e)) from e
        finally:
            with self._lock:
                self._pending.pop(rid, None)
                self._handlers.pop(rid, None)

    def send_cancel(self) -> None:
        """Bricht die laufende Synthese nach dem aktuellen Stapel ab (nicht blockierend)."""
        if not self.is_alive():
            return
        try:
            line = json.dumps({"id": 0, "cmd": "cancel", "args": {}}) + "\n"
            with self._send_lock:
                assert self.proc is not None and self.proc.stdin is not None
                self.proc.stdin.write(line.encode("utf-8"))
                self.proc.stdin.flush()
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------ Komfort
    def keep_both_engines(self) -> bool:
        """Genug Grafikspeicher, um Qwen3-TTS und Libra-TTS gleichzeitig geladen zu lassen?"""
        return not self.hello.get("cuda_available") or self.hello.get("vram_total_mb", 0) >= 10000

    def ensure_engine(self, engine: str, load_args: dict) -> dict:
        key = json.dumps({"engine": engine, **load_args}, sort_keys=True)
        if engine in self.engines and self.engines[engine].get("_key") == key:
            self.loaded = self.engines[engine]
            return self.loaded
        exclusive = not self.keep_both_engines()
        info = self.request("load", {"engine": engine, "exclusive": exclusive, **load_args}, timeout=1800)
        info["_key"] = key
        if exclusive:
            self.engines.clear()
        self.engines[engine] = info
        self.loaded = info
        return info
