"""Einfache Wiedergabe von Hörproben (WAV) ohne zusätzliche Abhängigkeiten."""
from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)
_proc: subprocess.Popen | None = None


def play_wav(path: Path) -> None:
    global _proc
    stop()
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return
    for player in ("paplay", "aplay", "ffplay"):
        exe = shutil.which(player)
        if exe:
            args = [exe, str(path)] if player != "ffplay" else [exe, "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
            _proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    log.warning("Kein Audioplayer gefunden – Hörprobe: %s", path)


def stop() -> None:
    global _proc
    if sys.platform == "win32":
        try:
            import winsound

            winsound.PlaySound(None, 0)
        except Exception:
            pass
    if _proc is not None and _proc.poll() is None:
        _proc.terminate()
    _proc = None
