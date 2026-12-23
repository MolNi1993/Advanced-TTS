"""Linux-Funktionen für den Fernzugriff: Firewall (ufw, firewalld), Autostart, Wachhalten.

Gleiche Schnittstelle wie ``winconf``; welches Modul gilt, entscheidet ``osconf``.
"""
from __future__ import annotations

import logging
import os
import re
import shlex
import shutil
import subprocess
import threading
from pathlib import Path

from .. import APP_NAME, APP_UNIX_NAME, EDITION
from ..proc import clean_child_environment, launch_command, run_hidden

log = logging.getLogger(__name__)

RULE_NAME = EDITION["firewall_rule"]
AUTOSTART_SUPPORTED = True
# Nur private Netze und Tailscale, nicht das Internet
ALLOWED_NETS = ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12", "100.64.0.0/10")
_SBIN = os.pathsep.join(("/usr/sbin", "/sbin", "/usr/local/sbin", "/usr/bin", "/bin"))


def _which(name: str) -> str | None:
    # Systemordner zuerst: /usr/sbin steht bei Debian nicht im PATH gewöhnlicher Benutzer, und mit Administratorrechten
    # soll nie ein gleichnamiges Programm aus einem privaten Ordner laufen
    return shutil.which(name, path=_SBIN) or shutil.which(name)


# ------------------------------------------------------------------ Firewall
def firewall_name() -> str:
    """Aktive Firewall: 'ufw', 'firewalld' oder '' (keine der beiden läuft)."""
    if _which("ufw"):
        try:
            if re.search(r"^\s*ENABLED\s*=\s*yes", Path("/etc/ufw/ufw.conf").read_text(encoding="utf-8", errors="replace"), re.M | re.I):
                return "ufw"
        except OSError:
            pass
    if _which("firewall-cmd"):
        try:
            res = run_hidden(["systemctl", "is-active", "firewalld"], timeout=5)
            if res.stdout.strip() == "active":
                return "firewalld"
        except (OSError, subprocess.SubprocessError):
            pass
    return ""


def _marker() -> Path:
    from .. import paths

    return paths.data_dir() / "remote" / "firewall.txt"


def firewall_rule_present(port: int) -> bool | None:
    """True, wenn nichts zu tun ist. Regeln von ufw darf nur root lesen, daher zählt die eigene Notiz über die Freigabe."""
    name = firewall_name()
    if not name:
        return True
    try:
        return _marker().read_text(encoding="utf-8").split() == [name, str(port)]
    except OSError:
        return False


def firewall_commands(name: str, port: int) -> list[list[str]]:
    port = int(port)
    if name == "ufw":
        exe = _which("ufw") or "ufw"
        return [[exe, "allow", "proto", "tcp", "from", net, "to", "any", "port", str(port), "comment", RULE_NAME] for net in ALLOWED_NETS]
    exe = _which("firewall-cmd") or "firewall-cmd"
    rules = [f'rule family="ipv4" source address="{net}" port port="{port}" protocol="tcp" accept' for net in ALLOWED_NETS]
    # dauerhaft und sofort; ein „--reload“ würde andere, nur vorübergehende Regeln verwerfen
    return [[exe, *permanent, f"--add-rich-rule={r}"] for r in rules for permanent in ((), ("--permanent",))]


def open_firewall(port: int) -> bool:
    """Startet die Freigabe mit Administratorrechten (das System fragt nach dem Kennwort). False = nicht möglich."""
    name = firewall_name()
    pkexec = _which("pkexec")
    if not name or not pkexec:
        return False
    clean_child_environment()
    script = " && ".join(shlex.join(c) for c in firewall_commands(name, port))
    try:
        p = subprocess.Popen([pkexec, "/bin/sh", "-c", script], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as e:
        log.error("pkexec konnte nicht gestartet werden: %s", e)
        return False

    def wait() -> None:
        out = p.communicate()[0].decode("utf-8", "replace").strip()
        log.info("Firewall-Einrichtung (%s, Port %s) beendet mit Code %s %s", name, port, p.returncode, out[-300:])
        if p.returncode == 0:
            m = _marker()
            m.parent.mkdir(parents=True, exist_ok=True)
            m.write_text(f"{name} {port}\n", encoding="utf-8")

    threading.Thread(target=wait, name="firewall", daemon=True).start()
    return True


def firewall_manual_commands(port: int) -> str:
    """Dieselben Befehle zum Eingeben im Terminal, falls es kein pkexec gibt."""
    return "\n".join("sudo " + shlex.join(c) for c in firewall_commands(firewall_name() or "ufw", port))


# ------------------------------------------------------------------ Autostart
def _autostart_file() -> Path:
    cfg = os.environ.get("XDG_CONFIG_HOME", "")
    base = Path(cfg) if os.path.isabs(cfg) else Path.home() / ".config"
    return base / "autostart" / f"{APP_UNIX_NAME}.desktop"


def _desktop_quote(arg: str) -> str:
    """Argument für die Exec-Zeile einer .desktop-Datei (Desktop Entry Specification)."""
    arg = arg.replace("%", "%%")
    if re.fullmatch(r"[A-Za-z0-9_@%+=:,./-]+", arg):
        return arg
    # erst die Regeln für Anführungszeichen, dann die für Zeichenketten in .desktop-Dateien (jeder \ doppelt)
    return '"' + re.sub(r'(["`$\\])', r"\\\1", arg).replace("\\", "\\\\") + '"'


def autostart_command() -> str:
    return " ".join(_desktop_quote(a) for a in (*launch_command(), "--tray"))


def autostart_enabled() -> bool:
    try:
        txt = _autostart_file().read_text(encoding="utf-8")
    except OSError:
        return False
    return not re.search(r"^(Hidden=true|X-GNOME-Autostart-enabled=false)\s*$", txt, re.M | re.I)


def set_autostart(on: bool) -> None:
    f = _autostart_file()
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(
            "[Desktop Entry]\nType=Application\n"
            f"Name={APP_NAME}\nExec={autostart_command()}\nIcon={APP_UNIX_NAME}\n"
            "Terminal=false\nX-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=5\n",
            encoding="utf-8",
        )
    else:
        f.unlink(missing_ok=True)
    log.info("Autostart %s", "eingeschaltet" if on else "ausgeschaltet")


# ------------------------------------------------------------------ Wachhalten
_inhibitor: subprocess.Popen | None = None


def keep_awake(on: bool) -> None:
    """Verhindert Bereitschaft und Ruhezustand über systemd-logind (der Bildschirm darf ausgehen).

    Der Hilfsprozess liest von einer Leitung zu diesem Programm und endet mit ihm, auch nach einem Absturz.
    """
    global _inhibitor
    active = _inhibitor is not None and _inhibitor.poll() is None
    if on == active:
        return
    if not on:
        assert _inhibitor is not None and _inhibitor.stdin is not None
        _inhibitor.stdin.close()
        try:
            _inhibitor.wait(timeout=3)
        except subprocess.TimeoutExpired:
            _inhibitor.kill()
        _inhibitor = None
        log.info("Energiesparmodus wieder erlaubt")
        return
    exe = _which("systemd-inhibit")
    if not exe:
        log.warning("systemd-inhibit fehlt, der Energiesparmodus lässt sich nicht verhindern")
        return
    clean_child_environment()
    try:
        _inhibitor = subprocess.Popen(
            [exe, "--what=idle:sleep", f"--who={APP_NAME}", f"--why={RULE_NAME}", "--mode=block", "/bin/cat"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
    except OSError as e:
        log.warning("systemd-inhibit konnte nicht gestartet werden: %s", e)
        return
    log.info("Energiesparmodus verhindert")
