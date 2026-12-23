"""Debug-Protokoll: pro Programmstart eine neue Datei <Programm>_JJJJ-MM-TT_HH-MM-SS.txt.

Aus Datenschutzgründen werden keine Dokumentinhalte protokolliert, nur
Metadaten (Dateiname, Format, Zeichenanzahl, Chunk-Anzahl …). Der persönliche Benutzerordner
(C:\\Users\\<Name>) wird in jeder Zeile durch %USERPROFILE% ersetzt, der Rechnername durch
%COMPUTERNAME%, damit Protokolle ohne persönliche Angaben weitergegeben werden können. Unter Linux stehen
dafür $HOME, $USER und $HOSTNAME.
"""
from __future__ import annotations

import faulthandler
import logging
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

from . import APP_NAME, APP_SLUG, APP_VERSION, paths

LOG_PREFIX = APP_SLUG

_log_path: Path | None = None
_fault_file = None
log = logging.getLogger("advtts")


class PrivacyFormatter(logging.Formatter):
    """Ersetzt Benutzerordner, Benutzer- und Rechnernamen in jeder Protokollzeile."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        import os
        import re

        if sys.platform != "win32":
            self._subs = _unix_masks()
            return
        subs: list[tuple[re.Pattern, str]] = []
        home = str(Path.home())
        if len(home) > 3:
            for variant in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
                subs.append((re.compile(re.escape(variant), re.IGNORECASE), "%USERPROFILE%"))
        user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
        if len(user) >= 3:
            # nur als Pfadbestandteil (…\\Users\\name\\…), nicht als beliebiges Wort
            subs.append((re.compile(r"(?i)([\\/]Users[\\/]+)" + re.escape(user) + r"(?=[\\/'\"\s]|$)"), r"\1%USERNAME%"))
        host = os.environ.get("COMPUTERNAME") or ""
        if len(host) >= 3:
            subs.append((re.compile(r"(?i)\b" + re.escape(host) + r"\b"), "%COMPUTERNAME%"))
        self._subs = subs

    def mask(self, text: str) -> str:
        for rx, rep in self._subs:
            text = rx.sub(rep, text)
        return text

    def format(self, record: logging.LogRecord) -> str:
        return self.mask(super().format(record))


def _unix_masks() -> list:
    import os
    import re
    import socket

    subs: list[tuple[re.Pattern, str]] = []
    # auch der echte Pfad, falls der Benutzerordner ein Verweis ist (z. B. /home → /var/home bei Fedora Silverblue)
    for home in sorted({str(Path.home()), os.path.realpath(Path.home())}, key=len, reverse=True):
        if len(home) > 3:
            subs.append((re.compile(re.escape(home) + r"(?![\w.-])"), "$HOME"))
    user = os.environ.get("USER") or os.environ.get("LOGNAME") or Path.home().name
    if len(user) >= 3:
        # nur als Pfadbestandteil (/home/name, /media/name, /run/media/name …), nicht als beliebiges Wort
        subs.append((re.compile(r"(/(?:home|media)/)" + re.escape(user) + r"(?![\w.-])"), r"\1$USER"))
    host = socket.gethostname().split(".")[0]
    # übliche Vorgabenamen verraten nichts und stehen auch als gewöhnliche Wörter im Protokoll
    if len(host) >= 3 and host.lower() not in ("localhost", "linux", "ubuntu", "debian", "fedora", "archlinux", "opensuse", "mint", "desktop", "laptop"):
        subs.append((re.compile(r"(?i)\b" + re.escape(host) + r"\b"), "$HOSTNAME"))
    return subs


def current_log_path() -> Path | None:
    return _log_path


def setup_logging(level: int = logging.DEBUG) -> Path:
    global _log_path, _fault_file
    if _log_path is not None:
        return _log_path
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = paths.logs_dir() / f"{LOG_PREFIX}_{stamp}.txt"
    n = 2
    while path.exists():
        path = paths.logs_dir() / f"{LOG_PREFIX}_{stamp}_{n}.txt"
        n += 1
    _log_path = path

    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(
        PrivacyFormatter("%(asctime)s.%(msecs)03d [%(levelname)s] %(threadName)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    )
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)
    if not getattr(sys, "frozen", False) and sys.stderr is not None:
        sh = logging.StreamHandler()
        sh.setLevel(logging.INFO)
        sh.setFormatter(PrivacyFormatter("[%(levelname)s] %(name)s: %(message)s"))
        root.addHandler(sh)
    # laute Bibliotheken drosseln
    for noisy in ("urllib3", "filelock", "huggingface_hub", "PIL", "fsspec", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # harte Abstürze (Segfaults) zusätzlich festhalten
    try:
        _fault_file = open(path.with_suffix(".fault.txt"), "w", encoding="utf-8")
        faulthandler.enable(_fault_file)
    except Exception:
        pass

    sys.excepthook = _excepthook
    threading.excepthook = _thread_excepthook
    log.info("%s %s gestartet", APP_NAME, APP_VERSION)
    return path


def _excepthook(exc_type, exc, tb):
    log.critical("Unbehandelte Ausnahme:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))


def _thread_excepthook(args):
    log.critical(
        "Unbehandelte Ausnahme in Thread %s:\n%s",
        getattr(args.thread, "name", "?"),
        "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)),
    )


def log_system_info() -> None:
    from . import sysinfo

    try:
        info = sysinfo.collect()
        log.info("App-Version: %s %s", APP_NAME, APP_VERSION)
        for line in info.lines():
            log.info(line)
    except Exception:
        log.exception("Systeminformationen konnten nicht ermittelt werden")


def shutdown_logging() -> None:
    global _fault_file
    try:
        faulthandler.disable()
        if _fault_file:
            name = _fault_file.name
            _fault_file.close()
            p = Path(name)
            if p.exists() and p.stat().st_size == 0:
                p.unlink()
    except Exception:
        pass
    _fault_file = None
    logging.shutdown()


def list_logs() -> list[Path]:
    return sorted(paths.logs_dir().glob(f"{LOG_PREFIX}_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)


def delete_old_logs(keep_days: int = 0, keep_current: bool = True) -> int:
    """Löscht Protokolle älter als keep_days Tage (0 = alle außer dem aktuellen)."""
    cutoff = time.time() - keep_days * 86400
    n = 0
    for p in list_logs():
        if keep_current and _log_path is not None and p.resolve() == _log_path.resolve():
            continue
        if keep_current and _log_path is not None and p.name.startswith(_log_path.stem):
            continue
        try:
            if keep_days == 0 or p.stat().st_mtime < cutoff:
                p.unlink()
                n += 1
        except OSError:
            pass
    return n
