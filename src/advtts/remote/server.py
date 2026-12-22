"""HTTPS-Server für den Fernzugriff (Standardbibliothek).

Der Server kennt die Oberfläche nicht: Er liest nur fertige Zustandsabbilder (``Hub.snapshot``) und gibt
Befehle über ``Hub.command`` weiter; beides stellt ``bridge.RemoteBridge`` bereit.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .. import APP_NAME, APP_VERSION
from . import API_VERSION, PROTOCOL, inbox, netinfo
from .store import DeviceStore

log = logging.getLogger(__name__)

MAX_UPLOAD = 1024 * 1024 * 1024  # 1 GB je Datei
MAX_JSON = 8 * 1024 * 1024  # eingegebener Text
MAX_CONNECTIONS = 32
LONG_POLL_MAX = 25
SOCKET_TIMEOUT = 60
CHUNK = 256 * 1024


class CommandError(Exception):
    """Fachlicher Fehler eines Befehls; ``code`` wertet die App aus."""

    def __init__(self, code: str, status: int = 409):
        super().__init__(code)
        self.code = code
        self.status = status


class Hub:
    """Austausch zwischen Server-Threads und Oberfläche."""

    def __init__(self):
        self._cond = threading.Condition()
        self._snapshot: dict = {}
        self.rev = 1
        self.command: Callable[[str, dict], dict] = lambda name, args: {}
        self.find_file: Callable[[str], Path | None] = lambda key: None
        self.library: Callable[[], list[dict]] = lambda: []
        self.accepts: Callable[[str], bool] = lambda ext: True
        self.route_allowed: Callable[[str], bool] = lambda route: False
        self.on_paired: Callable[[str], None] = lambda name: None

    def publish(self, snapshot: dict) -> None:
        with self._cond:
            if snapshot != self._snapshot:
                self._snapshot = snapshot
                self.rev += 1
                self._cond.notify_all()

    def wait_snapshot(self, since: int, timeout: float) -> dict:
        end = time.monotonic() + timeout
        with self._cond:
            while self.rev == since:
                left = end - time.monotonic()
                if left <= 0:
                    break
                self._cond.wait(left)
            return {"rev": self.rev, **self._snapshot}

    def wake(self) -> None:
        with self._cond:
            self.rev += 1
            self._cond.notify_all()


class _FailCounter:
    """Bremst Gegenstellen mit vielen ungültigen Zugangsschlüsseln."""

    LIMIT, WINDOW = 30, 300

    def __init__(self):
        self._lock = threading.Lock()
        self._hits: dict[str, list[float]] = {}

    def blocked(self, ip: str) -> bool:
        with self._lock:
            now = time.monotonic()
            hits = [t for t in self._hits.get(ip, []) if now - t < self.WINDOW]
            if hits:
                self._hits[ip] = hits
            else:
                self._hits.pop(ip, None)
            return len(hits) >= self.LIMIT

    def add(self, ip: str) -> None:
        with self._lock:
            if len(self._hits) > 1000:
                self._hits.clear()
            self._hits.setdefault(ip, []).append(time.monotonic())


class RemoteServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # Windows: verhindert, dass zwei Programme denselben Port belegen
    request_queue_size = 32

    def __init__(self, address: tuple[str, int], cert: Path, key: Path, hub: Hub, store: DeviceStore):
        self.hub = hub
        self.store = store
        self.fails = _FailCounter()
        self.upload_ids: dict[str, dict] = {}
        self.upload_lock = threading.Lock()
        self.closing = False
        self._open: set = set()  # offene Verbindungen, werden beim Beenden sofort getrennt
        self._open_lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(str(cert), str(key))
        self._ctx = ctx
        super().__init__(address, _Handler)

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # ohne HTTPServer.server_bind: dort würde der Rechnername per DNS aufgelöst (langsam)
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = "advtts", self.server_address[1]

    def verify_request(self, request, client_address) -> bool:
        # vor dem TLS-Handshake: nur freigegebene Wege, begrenzte Anzahl Verbindungen
        route = netinfo.classify(client_address[0])
        if self.closing or not self.hub.route_allowed(route):
            return False
        return self._slots.acquire(blocking=False)

    def process_request_thread(self, request, client_address) -> None:
        try:
            try:
                request.settimeout(15)
                tls = self._ctx.wrap_socket(request, server_side=True)
                tls.settimeout(SOCKET_TIMEOUT)
            except (OSError, ssl.SSLError, ValueError) as e:
                log.debug("TLS-Aufbau fehlgeschlagen: %s", type(e).__name__)
                self.shutdown_request(request)
                return
            with self._open_lock:
                self._open.add(tls)
            try:
                self.finish_request(tls, client_address)
            except (OSError, ssl.SSLError):
                pass
            except Exception:  # noqa: BLE001
                log.exception("Fernzugriff: Fehler bei einer Anfrage")
            finally:
                with self._open_lock:
                    self._open.discard(tls)
                self.shutdown_request(tls)
        finally:
            self._slots.release()

    def shutdown_request(self, request) -> None:
        try:
            super().shutdown_request(request)
        except (OSError, ValueError):
            pass

    def disconnect_all(self) -> None:
        with self._open_lock:
            for s in self._open:
                try:
                    socket.socket.shutdown(s, socket.SHUT_RDWR)  # nur die TCP-Ebene, der andere Thread liest noch
                except OSError:
                    pass

    def handle_error(self, request, client_address) -> None:
        log.debug("Fernzugriff: Verbindung abgebrochen", exc_info=True)


class _HttpError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status = status
        self.code = code


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ADVTTS"
    sys_version = ""
    server: RemoteServer

    def log_message(self, fmt, *args) -> None:  # keine Zugriffe (Dateinamen, Schlüssel) protokollieren
        pass

    # ------------------------------------------------------------ Verteiler
    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        self._body_read = False
        self._device = None
        url = urlsplit(self.path)
        self.query = {k: v[-1] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        parts = [unquote(p) for p in url.path.split("/") if p]
        self.route = netinfo.classify(self.client_address[0])
        try:
            if self.server.closing:
                self.close_connection = True
                raise _HttpError(503, "stopping")
            if not self.server.hub.route_allowed(self.route):
                raise _HttpError(403, "route_disabled")
            if self.headers.get("Transfer-Encoding"):
                raise _HttpError(411, "length_required")
            if parts[:2] != ["api", f"v{API_VERSION}"] or len(parts) < 3:
                raise _HttpError(404, "not_found")
            name, rest = parts[2], parts[3:]
            if method == "GET" and name == "hello":
                return self._json(200, {"app": PROTOCOL, "api": API_VERSION, "server_id": self.server.store.server_id})
            if method == "POST" and name == "pair":
                return self._pair()
            self._require_device()
            handler = getattr(self, f"_{method.lower()}_{name}", None)
            if handler is None:
                raise _HttpError(404, "not_found")
            handler(*rest)
        except _HttpError as e:
            self._error(e.status, e.code)
        except CommandError as e:
            self._error(e.status, e.code)
        except TypeError:
            # falsche Anzahl Pfadteile
            log.debug("Fernzugriff: ungültiger Pfad", exc_info=True)
            self._error(404, "not_found")
        except (ConnectionError, TimeoutError, ssl.SSLError):
            self.close_connection = True
        except Exception:  # noqa: BLE001
            log.exception("Fernzugriff: interner Fehler")
            self._error(500, "internal")

    def _require_device(self) -> None:
        ip = self.client_address[0]
        if self.server.fails.blocked(ip):
            raise _HttpError(429, "too_many_attempts")
        auth = self.headers.get("Authorization", "")
        token = auth[7:].strip() if auth.startswith("Bearer ") else ""
        self._device = self.server.store.authenticate(token, self.route)
        if self._device is None:
            self.server.fails.add(ip)
            raise _HttpError(401, "not_paired")
        self._token = token

    # ------------------------------------------------------------ Ein-/Ausgabe
    def _json(self, status: int, data: dict) -> None:
        self._drain()
        body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _error(self, status: int, code: str) -> None:
        try:
            self._json(status, {"error": code})
        except OSError:
            self.close_connection = True

    def _length(self) -> int:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise _HttpError(400, "bad_request") from None
        if n < 0:
            raise _HttpError(400, "bad_request")
        return n

    def _drain(self) -> None:
        """Nicht gelesenen Anfragekörper verwerfen bzw. Verbindung danach schließen."""
        if self._body_read:
            return
        self._body_read = True
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0 or n > 65536:
            self.close_connection = True
        elif n:
            self.rfile.read(n)

    def _read_json(self) -> dict:
        n = self._length()
        if n > MAX_JSON:
            raise _HttpError(413, "too_large")
        self._body_read = True
        try:
            data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except ValueError:
            raise _HttpError(400, "bad_request") from None
        if not isinstance(data, dict):
            raise _HttpError(400, "bad_request")
        return data

    # ------------------------------------------------------------ Kopplung
    def _pair(self) -> None:
        ip = self.client_address[0]
        if self.server.fails.blocked(ip):
            raise _HttpError(429, "too_many_attempts")
        data = self._read_json()
        res = self.server.store.pair(str(data.get("code", "")), str(data.get("device", "")))
        if res is None:
            self.server.fails.add(ip)
            raise _HttpError(403, "pairing_failed")
        dev, token = res
        log.info("Fernzugriff: Gerät gekoppelt (%s, über %s)", dev.id, self.route)
        self.server.hub.on_paired(dev.name)
        self._json(200, {"token": token, "device_id": dev.id, "server_id": self.server.store.server_id})

    def _post_unpair(self) -> None:
        self.server.store.remove(self._device.id)
        log.info("Fernzugriff: Gerät %s hat die Kopplung aufgehoben", self._device.id)
        self._json(200, {"ok": True})

    # ------------------------------------------------------------ Zustand
    def _get_state(self) -> None:
        since = int(self.query["since"]) if self.query.get("since", "").isdigit() else -1
        wait = min(LONG_POLL_MAX, int(self.query["wait"])) if self.query.get("wait", "").isdigit() else 0
        snap = self.server.hub.wait_snapshot(since, wait)
        # nach dem Warten erneut prüfen: Gerät könnte inzwischen entfernt worden sein
        if self.server.closing:
            self.close_connection = True
            raise _HttpError(503, "stopping")
        if self.server.store.authenticate(self._token, self.route) is None:
            raise _HttpError(401, "not_paired")
        snap["route"] = self.route
        self._json(200, snap)

    def _get_library(self) -> None:
        self._json(200, {"files": self.server.hub.library()})

    # ------------------------------------------------------------ Befehle
    def _command(self, name: str, args: dict) -> None:
        self._json(200, {"ok": True, **(self.server.hub.command(name, args) or {})})

    def _post_action(self, name: str) -> None:
        self._read_json()
        if name not in ("start", "restart_all", "pause", "resume", "cancel_current", "cancel_all", "clear_finished"):
            raise _HttpError(404, "not_found")
        self._command(name, {})

    def _post_items(self, item_id: str, action: str) -> None:
        self._read_json()
        if not item_id.isdigit() or action not in ("remove", "retry"):
            raise _HttpError(404, "not_found")
        self._command(f"item_{action}", {"id": int(item_id)})

    def _post_settings(self) -> None:
        self._command("settings", self._read_json())

    def _post_text(self) -> None:
        data = self._read_json()
        text, name = str(data.get("text", "")), str(data.get("name", "")).strip()
        if not text.strip():
            raise _HttpError(400, "empty_text")
        self._once(str(data.get("upload_id", "")), lambda: self.server.hub.command(
            "add_text", {"text": text, "name": name, "start": bool(data.get("start"))}))

    def _once(self, upload_id: str, work: Callable[[], dict]) -> None:
        """Wiederholt gesendete Aufträge (nach Verbindungsabbruch) nicht doppelt einreihen."""
        key = f"{self._device.id}:{upload_id}" if upload_id else ""
        with self.server.upload_lock:
            if key and key in self.server.upload_ids:
                return self._json(200, {"ok": True, "duplicate": True, **self.server.upload_ids[key]})
            res = work() or {}
            if key:
                self.server.upload_ids[key] = res
                while len(self.server.upload_ids) > 500:
                    self.server.upload_ids.pop(next(iter(self.server.upload_ids)))
        self._json(200, {"ok": True, **res})

    def _post_upload(self) -> None:
        name = self.query.get("name", "").strip()
        size = self._length()
        ext = Path(name).suffix.lower()
        if not name or not self.server.hub.accepts(ext):
            raise _HttpError(415, "unsupported_type")
        if "Content-Length" not in self.headers or size == 0:
            raise _HttpError(400, "empty_file")
        if size > MAX_UPLOAD:
            raise _HttpError(413, "too_large")
        upload_id = self.query.get("id", "")
        known = f"{self._device.id}:{upload_id}"
        with self.server.upload_lock:
            if upload_id and known in self.server.upload_ids:
                res = self.server.upload_ids[known]
                self.close_connection = True  # Rest der Datei nicht mehr annehmen
                self._body_read = True
                return self._json(200, {"ok": True, "duplicate": True, **res})
        target = inbox.new_target(name)
        try:
            if shutil.disk_usage(target.parent).free < size + 200 * 2**20:
                raise _HttpError(507, "disk_full")
            self._body_read = True
            left = size
            with open(target, "xb") as f:
                while left > 0:
                    buf = self.rfile.read(min(CHUNK, left))
                    if not buf:
                        raise ConnectionError("Übertragung abgebrochen")
                    f.write(buf)
                    left -= len(buf)
            start = self.query.get("start") == "1"
            self._once(upload_id, lambda: self.server.hub.command(
                "add_file", {"path": target, "name": target.name, "start": start}))
        except BaseException:
            self.close_connection = True
            inbox.discard(target)
            raise

    # ------------------------------------------------------------ Dateien
    def _get_files(self, key: str) -> None:
        path = self.server.hub.find_file(key) if re.fullmatch(r"[0-9a-f]{16,64}", key) else None
        try:
            f = open(path, "rb") if path else None
        except OSError:
            f = None
        if f is None:
            raise _HttpError(404, "file_missing")
        with f:
            size = path.stat().st_size
            start, end, status = 0, size - 1, 200
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206
            self.send_response(status)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(path.name)}")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return
            f.seek(start)
            left = end - start + 1
            while left > 0:
                buf = f.read(min(CHUNK, left))
                if not buf:
                    self.close_connection = True
                    break
                self.wfile.write(buf)
                left -= len(buf)


class ServerRunner:
    """Startet und beendet den Server in einem Hintergrund-Thread."""

    def __init__(self, folder: Path, hub: Hub, store: DeviceStore):
        self.folder, self.hub, self.store = folder, hub, store
        self.server: RemoteServer | None = None
        self.fingerprint = ""

    @property
    def running(self) -> bool:
        return self.server is not None

    @property
    def port(self) -> int:
        return self.server.server_port if self.server else 0

    def start(self, port: int, host: str = "0.0.0.0") -> None:
        """Wirft OSError, wenn der Port belegt ist."""
        from .certs import ensure_certificate

        self.stop()
        cert, key, self.fingerprint = ensure_certificate(self.folder)
        srv = RemoteServer((host, port), cert, key, self.hub, self.store)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.3}, name="remote", daemon=True).start()
        self.server = srv
        log.info("Fernzugriff gestartet (%s %s, Port %d)", APP_NAME, APP_VERSION, srv.server_port)

    def stop(self) -> None:
        srv, self.server = self.server, None
        if srv is None:
            return
        srv.closing = True
        self.hub.wake()
        srv.shutdown()
        srv.server_close()
        srv.disconnect_all()
        log.info("Fernzugriff beendet")
