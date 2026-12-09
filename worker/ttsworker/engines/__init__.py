from __future__ import annotations

import logging
import os

import numpy as np

log = logging.getLogger("ttsworker.engine")

TARGET_SR = 24000


def write_wav(path: str, audio: np.ndarray, sr: int) -> float:
    """Schreibt float32-WAV mit 24 kHz (Resampling falls nötig). Liefert Dauer in s."""
    import soundfile as sf

    a = np.asarray(audio, dtype=np.float32).reshape(-1)
    if sr != TARGET_SR and a.size:
        try:
            import librosa

            a = librosa.resample(a, orig_sr=sr, target_sr=TARGET_SR, res_type="soxr_hq")
        except Exception:  # noqa: BLE001
            n_out = int(round(len(a) * TARGET_SR / sr))
            a = np.interp(np.linspace(0, len(a), n_out, endpoint=False), np.arange(len(a)), a).astype(np.float32)
        sr = TARGET_SR
    tmp = path + ".tmp.wav"
    sf.write(tmp, a, sr, subtype="FLOAT")
    os.replace(tmp, path)
    return len(a) / sr


def expected_seconds(text: str) -> float:
    return max(0.6, len(text) / 14.0)


def plausibility(text: str, seconds: float) -> str | None:
    """Prüft, ob die erzeugte Audiodauer zur Textlänge passt."""
    n = len(text)
    if seconds <= 0.05:
        return "leer"
    if seconds > n / 6.0 + 4.0:
        return "zu lang"
    if n >= 20 and seconds < n / 32.0:
        return "zu kurz"
    return None


class BaseEngine:
    uses_gpu = False

    def __init__(self, server):
        self.server = server

    def load(self, args: dict) -> dict:  # pragma: no cover - Schnittstelle
        raise NotImplementedError

    def prepare_voice(self, voice: dict) -> dict:
        return {}

    def synthesize(self, req_id, items: list[dict], options: dict, cancel_flag) -> dict:  # pragma: no cover
        raise NotImplementedError

    def unload(self) -> None:
        pass
