"""Gekoppelte Geräte (JSON). Der Zugangsschlüssel selbst wird nie gespeichert, nur sein SHA-256-Hash."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

log = logging.getLogger(__name__)

PAIRING_SECONDS = 300


@dataclass
class Device:
    id: str
    name: str
    token_hash: str
    created: float
    last_seen: float = 0.0
    last_route: str = ""


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class DeviceStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._devices: dict[str, Device] = {}
        self._pair_code: str | None = None
        self._pair_until = 0.0
        self._pair_fails = 0
        self.server_id = secrets.token_hex(8)
        self._load()

    # ------------------------------------------------------------ Datei
    def _load(self) -> None:
        if not self.path.exists():
            self._save()
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.server_id = str(data.get("server_id") or self.server_id)
            for d in data.get("devices", []):
                dev = Device(**{k: d[k] for k in Device.__dataclass_fields__ if k in d})
                self._devices[dev.id] = dev
        except Exception:  # noqa: BLE001
            log.exception("Geräteliste konnte nicht gelesen werden")

    def _save(self) -> None:
        data = {"server_id": self.server_id, "devices": [asdict(d) for d in self._devices.values()]}
        tmp = self.path.with_suffix(".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            log.exception("Geräteliste konnte nicht gespeichert werden")

    # ------------------------------------------------------------ Kopplung
    def open_pairing(self, seconds: int = PAIRING_SECONDS) -> str:
        """Erlaubt für kurze Zeit genau eine Kopplung und liefert den Einmalcode."""
        with self._lock:
            self._pair_code = secrets.token_urlsafe(16)
            self._pair_until = time.monotonic() + seconds
            self._pair_fails = 0
            return self._pair_code

    def close_pairing(self) -> None:
        with self._lock:
            self._pair_code = None
            self._pair_until = 0.0

    def pairing_seconds_left(self) -> int:
        with self._lock:
            if self._pair_code is None:
                return 0
            return max(0, int(self._pair_until - time.monotonic()))

    def pair(self, code: str, name: str) -> tuple[Device, str] | None:
        """Prüft den Einmalcode; bei Erfolg (Gerät, Zugangsschlüssel)."""
        with self._lock:
            if self._pair_code is None or time.monotonic() > self._pair_until:
                return None
            if not hmac.compare_digest(self._pair_code.encode(), str(code).encode("utf-8", "replace")):
                self._pair_fails += 1
                if self._pair_fails >= 10:
                    log.warning("Kopplung nach zu vielen falschen Codes geschlossen")
                    self.close_pairing()
                return None
            self.close_pairing()
            token = secrets.token_urlsafe(32)
            clean = " ".join(str(name).split())[:60] or "Android"
            dev = Device(secrets.token_hex(6), clean, _hash(token), time.time())
            self._devices[dev.id] = dev
            self._save()
            return dev, token

    # ------------------------------------------------------------ Zugriff
    def authenticate(self, token: str, route: str) -> Device | None:
        if not token:
            return None
        h = _hash(token)
        with self._lock:
            for d in self._devices.values():
                if hmac.compare_digest(d.token_hash, h):
                    now = time.time()
                    # höchstens einmal je Minute auf die Platte schreiben
                    write = now - d.last_seen > 60 or d.last_route != route
                    d.last_seen, d.last_route = now, route
                    if write:
                        self._save()
                    return d
        return None

    def devices(self) -> list[Device]:
        with self._lock:
            return sorted(self._devices.values(), key=lambda d: d.created)

    def remove(self, device_id: str) -> bool:
        with self._lock:
            if self._devices.pop(device_id, None) is None:
                return False
            self._save()
            return True
