"""Transkribiert eine MP3 einmal mit erzwungenem Englisch und einmal mit Deutsch (Prüfung gemischter Sprache)."""
import subprocess
import sys

import numpy as np
import torch
from transformers import pipeline

mp3, whisper_dir, ffmpeg = sys.argv[1:4]
x = np.frombuffer(subprocess.run([ffmpeg, "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout, dtype=np.float32)
asr = pipeline("automatic-speech-recognition", model=whisper_dir, dtype=torch.float16, device="cuda:0")
# in 3 Abschnitte an Pausen schneiden: einfach in Fenster zu 6 s
for lang in ("english", "german"):
    print(lang, "::", asr({"raw": x, "sampling_rate": 16000}, generate_kwargs={"language": lang, "task": "transcribe"}, return_timestamps=True)["text"])
seg = 16000 * 6
for i in range(0, len(x), seg):
    print(f"[{i/16000:5.1f}s]", asr({"raw": x[i:i + seg], "sampling_rate": 16000}, generate_kwargs={"task": "transcribe"})["text"])
