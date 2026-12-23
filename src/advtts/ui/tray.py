"""Infobereich unter Linux: beim Autostart auf ihn warten, Benachrichtigungen auch ohne ihn."""
from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time

from .. import APP_NAME, APP_UNIX_NAME
from ..proc import hidden_popen_kwargs

log = logging.getLogger(__name__)
_WATCHER = "org.kde.StatusNotifierWatcher"


def _host_registered() -> bool:
    from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage

    # Eigenschaft direkt abfragen: QDBusInterface.property() verlangt eine Selbstbeschreibung, die nicht jede Leiste liefert
    call = QDBusMessage.createMethodCall(_WATCHER, "/StatusNotifierWatcher", "org.freedesktop.DBus.Properties", "Get")
    call.setArguments([_WATCHER, "IsStatusNotifierHostRegistered"])
    reply = QDBusConnection.sessionBus().call(call, QDBus.CallMode.Block, 2000)
    if reply.type() != QDBusMessage.MessageType.ReplyMessage or not reply.arguments():
        return False
    value = reply.arguments()[0]
    return bool(value.variant() if hasattr(value, "variant") else value)


def wait_for_tray(app, seconds: float = 15) -> None:
    """Wartet nach dem Anmelden, bis die Leiste des Desktops Symbole annimmt.

    Qt fragt nur einmal, ob es einen Infobereich gibt, und merkt sich die Antwort. Kommt die Frage zu früh, bliebe die
    Anwendung ohne Symbol. Hat der Desktop keinen Infobereich, geht es nach der Wartezeit mit sichtbarem Fenster weiter.
    """
    if sys.platform != "linux":
        return
    end = time.monotonic() + seconds
    try:
        while not _host_registered():
            if time.monotonic() >= end:
                log.info("Kein Infobereich gefunden")
                return
            app.processEvents()
            time.sleep(0.25)
    except ImportError:
        log.warning("QtDBus fehlt, Infobereich wird nicht abgewartet")


def notify_without_tray(title: str, text: str) -> None:
    """Desktop-Benachrichtigung über notify-send (GNOME ohne Erweiterung für den Infobereich)."""
    exe = shutil.which("notify-send") if sys.platform == "linux" else None
    if exe:
        try:
            subprocess.Popen([exe, "-a", APP_NAME, "-i", APP_UNIX_NAME, title, text], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **hidden_popen_kwargs())
        except OSError as e:
            log.warning("Benachrichtigung nicht möglich: %s", e)
