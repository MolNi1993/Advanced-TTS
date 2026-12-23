"""Einfache Wiedergabe von Hörproben (WAV) ohne zusätzliche Abhängigkeiten."""
from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from pathlib import Path

from ..proc import hidden_popen_kwargs

log = logging.getLogger(__name__)
_proc: subprocess.Popen | None = None
# Linux: PulseAudio/PipeWire, ALSA und verbreitete Player ohne Fenster
_PLAYERS = (("pw-play",), ("paplay",), ("aplay", "-q"), ("ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"), ("mpv", "--no-video", "--really-quiet"))


def play_wav(path: Path) -> None:
    global _proc
    stop()
    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return
    for player, *options in _PLAYERS:
        exe = shutil.which(player)
        if exe:
            _proc = subprocess.Popen([exe, *options, str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, **hidden_popen_kwargs())
            return
    log.warning("Kein Audioplayer gefunden, die Hörprobe öffnet sich im Standardprogramm")
    from .opener import open_path

    open_path(path)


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
