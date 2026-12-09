"""Nahtloses Zusammensetzen der TTS-Abschnitte.

- Stille am Anfang/Ende jedes Abschnitts wird bis auf einen kleinen Rand entfernt,
  danach wird eine definierte, natürliche Pause eingefügt (Satz/Absatz/Überschrift).
- Lautstärke wird pro Abschnitt sanft auf einen gemeinsamen Zielpegel gebracht
  (begrenzte Verstärkung), damit es keine Lautstärkesprünge gibt.
- Kurze Ein-/Ausblendungen an den Kanten verhindern Klicks.
- Es wird verlustfrei (PCM 16 bit) in eine Zwischendatei gestreamt; so bleibt
  auch bei sehr langen Dokumenten der Speicherbedarf gering.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

log = logging.getLogger(__name__)

TARGET_RMS_DB = -20.0
MAX_GAIN_DB = 9.0
MIN_GAIN_DB = -12.0
PEAK_LIMIT = 10 ** (-1.0 / 20)  # -1 dBFS


def _db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-9))


def trim_silence(audio: np.ndarray, sr: int, threshold_db: float = -42.0, keep_ms: int = 40) -> np.ndarray:
    if audio.size == 0:
        return audio
    frame = max(1, int(sr * 0.01))
    n = len(audio) // frame
    if n == 0:
        return audio
    frames = audio[: n * frame].reshape(n, frame)
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1) + 1e-12)
    peak = float(np.max(np.abs(audio))) or 1e-9
    thr = peak * 10 ** (threshold_db / 20)
    voiced = np.where(rms > thr)[0]
    if voiced.size == 0:
        return audio[:0]
    keep = int(sr * keep_ms / 1000)
    start = max(0, voiced[0] * frame - keep)
    end = min(len(audio), (voiced[-1] + 1) * frame + keep + int(sr * 0.03))
    return audio[start:end]


def speech_rms(audio: np.ndarray, sr: int) -> float:
    frame = max(1, int(sr * 0.02))
    n = len(audio) // frame
    if n == 0:
        return float(np.sqrt(np.mean(audio**2) + 1e-12))
    frames = audio[: n * frame].reshape(n, frame).astype(np.float64)
    rms = np.sqrt(np.mean(frames**2, axis=1) + 1e-12)
    loud = rms[rms > np.max(rms) * 10 ** (-30 / 20)]
    if loud.size == 0:
        return float(np.mean(rms))
    return float(np.sqrt(np.mean(loud**2)))


def fade_edges(audio: np.ndarray, sr: int, fade_in_ms: float = 6, fade_out_ms: float = 12) -> np.ndarray:
    a = audio.copy()
    fi = min(len(a) // 2, int(sr * fade_in_ms / 1000))
    fo = min(len(a) // 2, int(sr * fade_out_ms / 1000))
    if fi > 0:
        a[:fi] *= np.linspace(0.0, 1.0, fi, dtype=a.dtype) ** 2
    if fo > 0:
        a[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=a.dtype) ** 2
    return a


def prepare_chunk(audio: np.ndarray, sr: int, level_match: bool = True) -> np.ndarray:
    a = np.asarray(audio, dtype=np.float32).reshape(-1)
    a = np.nan_to_num(a)
    a = a - float(np.mean(a)) if a.size else a  # Gleichanteil entfernen
    a = trim_silence(a, sr)
    if a.size == 0:
        return a
    if level_match:
        rms = speech_rms(a, sr)
        gain_db = np.clip(TARGET_RMS_DB - _db(rms), MIN_GAIN_DB, MAX_GAIN_DB)
        a = a * (10 ** (gain_db / 20))
    peak = float(np.max(np.abs(a)))
    if peak > PEAK_LIMIT:
        a = a * (PEAK_LIMIT / peak)
    return fade_edges(a, sr)


@dataclass
class OutputSegment:
    path: Path
    index: int
    title: str = ""
    samples: int = 0


@dataclass
class StreamingAssembler:
    workdir: Path
    sample_rate: int = 24000
    split_minutes: float = 0.0  # 0 = keine Zeitaufteilung
    level_match: bool = True
    segments: list[OutputSegment] = field(default_factory=list)
    _file: sf.SoundFile | None = None
    _pending_pause: int = 0

    def _open(self, title: str = "") -> None:
        self._close()
        idx = len(self.segments)
        path = self.workdir / f"segment_{idx:03d}.wav"
        self._file = sf.SoundFile(path, "w", samplerate=self.sample_rate, channels=1, subtype="PCM_16", format="RF64")
        self.segments.append(OutputSegment(path, idx, title))
        self._pending_pause = 0

    def _close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    @property
    def current(self) -> OutputSegment | None:
        return self.segments[-1] if self.segments else None

    def total_seconds(self) -> float:
        return sum(s.samples for s in self.segments) / self.sample_rate

    def new_section(self, title: str = "") -> None:
        if self.current is not None and self.current.samples == 0:
            self.current.title = title or self.current.title
            return
        self._open(title)

    def add(self, audio: np.ndarray, sr: int, pause_after_ms: int, section_title: str = "", paragraph_end: bool = False) -> None:
        if sr != self.sample_rate:
            audio = resample(audio, sr, self.sample_rate)
        if self._file is None:
            self._open(section_title)
        a = prepare_chunk(audio, self.sample_rate, self.level_match)
        if a.size == 0:
            log.warning("Leerer Audioabschnitt nach Stille-Entfernung")
            self._pending_pause = max(self._pending_pause, int(self.sample_rate * pause_after_ms / 1000))
            return
        if self._pending_pause and self.current.samples > 0:
            self._write(np.zeros(self._pending_pause, dtype=np.float32))
        self._write(a)
        self._pending_pause = int(self.sample_rate * pause_after_ms / 1000)
        # Zeitbasierte Aufteilung bevorzugt an Absatzgrenzen
        if self.split_minutes > 0:
            secs = self.current.samples / self.sample_rate
            limit = self.split_minutes * 60
            if (paragraph_end and secs >= limit) or secs >= limit * 1.15:
                self._open(section_title)

    def _write(self, a: np.ndarray) -> None:
        self._file.write(np.clip(a, -1.0, 1.0))
        self.current.samples += len(a)

    def finish(self) -> list[OutputSegment]:
        if self._file is not None and self._pending_pause and self.current.samples > 0:
            # kurze Ausklingzeit am Ende
            self._write(np.zeros(int(self.sample_rate * 0.3), dtype=np.float32))
        self._close()
        segs = [s for s in self.segments if s.samples > 0]
        for s in self.segments:
            if s.samples == 0:
                try:
                    s.path.unlink()
                except OSError:
                    pass
        self.segments = segs
        return segs

    def abort(self) -> None:
        self._close()


def resample(audio: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out or audio.size == 0:
        return audio.astype(np.float32)
    try:
        from scipy.signal import resample_poly  # type: ignore

        g = np.gcd(sr_in, sr_out)
        return resample_poly(audio, sr_out // g, sr_in // g).astype(np.float32)
    except Exception:
        n_out = int(round(len(audio) * sr_out / sr_in))
        x_old = np.linspace(0, 1, len(audio), endpoint=False)
        x_new = np.linspace(0, 1, n_out, endpoint=False)
        return np.interp(x_new, x_old, audio).astype(np.float32)
