"""Libra-TTS inference code (Apache-2.0, see LICENSE), https://github.com/ekambrar100/Libra-TTS

Taken from commit 700cd13010f71a99f0ae8e84910351fcafff9fe7 (version 0.1.2). Changes: the MLX and ONNX
backends, the command line and the Japanese reading helper package are left out; ``end_run_on`` was
moved here from api.py. The other files are unmodified.
"""
from __future__ import annotations

import numpy as np

__version__ = "0.1.2"


def end_run_on(audio: np.ndarray, estimated_frames: float, sample_rate: int = 24000, frame_rate: float = 12.5,
               silence_db: float = -50.0, silent_s: float = 3.5, min_fraction: float = 0.3,
               tail_s: float = 0.35) -> np.ndarray:
    """An utterance the voice has finished but kept padding with near-silence instead of stopping: once speech has
    been heard, ``silent_s`` of consecutive near-silent frames (RMS at or below ``silence_db`` dBFS) ends it, but not
    before ``min_fraction`` of its estimated frames; ``tail_s`` of the silence after the last voiced frame is kept."""
    n = int(round(sample_rate / frame_rate))
    k = len(audio) // n
    loud = np.square(audio[:k * n].reshape(k, n).astype(np.float64)).mean(1) > 10 ** (silence_db / 10)
    need = max(1, int(round(silent_s * frame_rate)))
    voiced, run, last = False, 0, 0
    for i, v in enumerate(loud):
        if v:
            voiced, run, last = True, 0, i + 1
        elif voiced:
            run += 1
            if run >= need and i + 1 >= min_fraction * estimated_frames:
                return audio[:last * n + int(round(tail_s * sample_rate))]
    return audio
