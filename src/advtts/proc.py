"""Hilfsfunktionen zum Starten externer Prozesse (unter Windows ohne Konsolenfenster)."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import Sequence

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def hidden_popen_kwargs() -> dict:
    kw: dict = {}
    if sys.platform == "win32":
        kw["creationflags"] = CREATE_NO_WINDOW
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kw["startupinfo"] = si
    else:
        clean_child_environment()
        kw["start_new_session"] = True  # eigene Prozessgruppe, damit kill_tree auch Kindprozesse beendet
    return kw


_foreign_env: dict[str, str | None] = {}


def clean_child_environment(**values: str | None) -> None:
    """Linux: Pfade des gepackten Programms nicht an fremde Programme vererben.

    PyInstaller, Qt und OpenCV setzen LD_LIBRARY_PATH und QT_PLUGIN_PATH auf den Programmordner. Dateimanager, LibreOffice,
    nvidia-smi, Audioplayer und die Python der TTS-Laufzeit würden dann die mitgelieferten statt ihrer eigenen
    Bibliotheken laden. Auf das laufende Programm wirken die Variablen nur beim Start, sie dürfen danach zurückgesetzt
    werden. ``values`` nennt weitere Variablen mit ihrem ursprünglichen Wert (None = entfernen). OpenCV ändert den Pfad
    beim ersten Import erneut, deshalb räumt jeder Programmstart noch einmal auf.
    """
    if sys.platform == "win32" or not getattr(sys, "frozen", False):
        return
    if not _foreign_env:
        _foreign_env["LD_LIBRARY_PATH"] = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    _foreign_env.update(values)
    for name, value in _foreign_env.items():
        if value:
            os.environ[name] = value
        else:
            os.environ.pop(name, None)


def launch_command() -> list[str]:
    """Befehl, mit dem sich diese Anwendung erneut starten lässt (Neustart, Autostart)."""
    if sys.platform != "win32" and os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"]]  # sys.executable liegt im AppImage, das beim Beenden ausgehängt wird
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, os.path.abspath(sys.argv[0])]


def run_hidden(
    cmd: Sequence[str],
    timeout: float | None = None,
    cwd: str | None = None,
    env: dict | None = None,
    check: bool = False,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess:
    """Führt einen Befehl aus und liefert stdout/stderr als Text (UTF-8, tolerant)."""
    res = subprocess.run(
        list(cmd),
        input=input_bytes,
        capture_output=True,
        timeout=timeout,
        cwd=cwd,
        env=env,
        stdin=None if input_bytes is not None else subprocess.DEVNULL,
        **hidden_popen_kwargs(),
    )
    out = subprocess.CompletedProcess(
        res.args,
        res.returncode,
        res.stdout.decode("utf-8", "replace") if res.stdout else "",
        res.stderr.decode("utf-8", "replace") if res.stderr else "",
    )
    if check and res.returncode != 0:
        raise subprocess.CalledProcessError(res.returncode, res.args, out.stdout, out.stderr)
    return out


def kill_tree(pid: int) -> None:
    """Beendet einen Prozess samt Kindprozessen (Windows: taskkill /T, sonst die Prozessgruppe)."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                timeout=15,
                **hidden_popen_kwargs(),
            )
        elif os.getpgid(pid) == pid:
            os.killpg(pid, signal.SIGKILL)
        else:
            os.kill(pid, signal.SIGKILL)
    except Exception:
        pass
