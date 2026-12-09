"""MP3-Codierung über FFmpeg (libmp3lame), optional Tempoänderung und Loudness-Normalisierung."""
from __future__ import annotations

import logging
import os
import shutil
import sys
from pathlib import Path

from .. import paths
from ..i18n import tr
from ..proc import run_hidden

log = logging.getLogger(__name__)

QUALITY_LEVELS = {"standard": 5, "high": 2, "best": 0}


class EncodeError(Exception):
    def __init__(self, user_message: str, detail: str = ""):
        super().__init__(user_message)
        self.user_message = user_message
        self.detail = detail


def find_ffmpeg() -> Path | None:
    exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    for c in (
        paths.bundled_tools_dir() / "ffmpeg" / exe,
        paths.bundled_tools_dir() / exe,
        paths.tools_dir() / "ffmpeg" / exe,
    ):
        if c.is_file():
            return c
    w = shutil.which("ffmpeg")
    return Path(w) if w else None


def _atempo_chain(speed: float) -> list[str]:
    filters = []
    s = speed
    while s > 2.0:
        filters.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        filters.append("atempo=0.5")
        s /= 0.5
    filters.append(f"atempo={s:.4f}")
    return filters


def encode_mp3(
    wav: Path,
    mp3: Path,
    bitrate_kbps: int = 192,
    quality: str = "high",
    speed: float = 1.0,
    loudnorm: bool = False,
    tags: dict[str, str] | None = None,
) -> None:
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        raise EncodeError(tr("FFmpeg wurde nicht gefunden – MP3-Erstellung nicht möglich."))
    filters: list[str] = []
    if abs(speed - 1.0) > 0.01:
        filters += _atempo_chain(speed)
    if loudnorm:
        filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    tmp = mp3.with_name(mp3.stem + ".part.mp3")
    cmd = [str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", str(wav)]
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += [
        "-vn",
        "-ac",
        "1",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        f"{int(bitrate_kbps)}k",
        "-compression_level",
        str(QUALITY_LEVELS.get(quality, 2)),
        "-id3v2_version",
        "3",
    ]
    # MPEG-1 Layer III (44,1 kHz) erlaubt 128–320 kbit/s; bei 24 kHz wären max. 160 kbit/s möglich
    cmd += ["-ar", "44100"]
    for k, v in (tags or {}).items():
        if v:
            cmd += ["-metadata", f"{k}={v}"]
    cmd.append(str(tmp))
    log.info("MP3-Codierung: %d kbit/s, Qualität %s, Tempo %.2f, Loudnorm %s", bitrate_kbps, quality, speed, loudnorm)
    try:
        res = run_hidden(cmd, timeout=6 * 3600)
    except OSError as e:
        raise EncodeError(tr("FFmpeg konnte nicht gestartet werden."), repr(e)) from e
    if res.returncode != 0 or not tmp.exists():
        try:
            tmp.unlink()
        except OSError:
            pass
        raise EncodeError(tr("Die MP3-Datei konnte nicht erstellt werden."), res.stderr[-3000:])
    try:
        os.replace(tmp, mp3)
    except PermissionError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise EncodeError(tr("Keine Schreibberechtigung für „{path}“ (Datei geöffnet oder Ordner geschützt?).", path=mp3), repr(e)) from e
    except OSError as e:
        raise EncodeError(tr("MP3 konnte nicht gespeichert werden: {error}", error=e), repr(e)) from e


def probe_duration(path: Path) -> float | None:
    try:
        import soundfile as sf

        info = sf.info(str(path))
        return info.frames / info.samplerate
    except Exception:
        return None
