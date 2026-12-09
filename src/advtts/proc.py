"""Hilfsfunktionen zum Starten externer Prozesse ohne Konsolenfenster."""
from __future__ import annotations

import os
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
    return kw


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
    """Beendet einen Prozess samt Kindprozessen (Windows: taskkill /T)."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                timeout=15,
                **hidden_popen_kwargs(),
            )
        else:
            os.kill(pid, 9)
    except Exception:
        pass
