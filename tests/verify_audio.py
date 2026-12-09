"""Prüft die erzeugten MP3-Dateien automatisch (läuft mit der TTS-Laufzeit-Python):

* MP3 gültig (Dauer, Abtastrate, Bitrate über ffmpeg)
* Verständlichkeit/Vollständigkeit: Whisper-Transkription vs. erwarteter Text (WER),
  dadurch werden fehlende, doppelte oder abgeschnittene Textteile erkannt
* Übergänge: Suche nach Klicks (Sprünge zwischen benachbarten Samples) und unbeabsichtigten Lücken

Aufruf: python verify_audio.py <e2e_report.json> <whisper_dir> <ffmpeg.exe>
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np

report_path = Path(sys.argv[1])
whisper_dir = sys.argv[2]
ffmpeg = sys.argv[3]
rep = json.loads(report_path.read_text(encoding="utf-8"))


def norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFKC", t.lower())
    t = re.sub(r"[^\w\s]", " ", t)
    return t.split()


def wer(ref: str, hyp: str) -> float:
    r, h = norm(ref), norm(hyp)
    if not r:
        return 0.0
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev = cur
    return d[len(h)] / len(r)


def decode(path: str, sr: int = 16000) -> np.ndarray:
    res = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True)
    return np.frombuffer(res.stdout, dtype=np.float32)


def probe(path: str) -> dict:
    res = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+).*?bitrate: (\d+) kb/s", res.stderr, re.S)
    a = re.search(r"Audio: mp3.*?(\d+) Hz, (\w+).*?(\d+) kb/s", res.stderr)
    out = {}
    if m:
        out["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        out["bitrate"] = int(m.group(4))
    if a:
        out["sr"] = int(a.group(1))
        out["channels"] = a.group(2)
        out["stream_kbps"] = int(a.group(3))
    return out


def clicks(x: np.ndarray, sr: int) -> int:
    d = np.abs(np.diff(x))
    thr = max(0.25, 8 * np.percentile(d, 99.9))
    return int(np.sum(d > thr))


def long_gaps(x: np.ndarray, sr: int, max_gap_s: float = 2.0) -> int:
    frame = int(sr * 0.02)
    n = len(x) // frame
    rms = np.sqrt(np.mean(x[: n * frame].reshape(n, frame) ** 2, axis=1))
    silent = rms < 0.003
    run = 0
    gaps = 0
    for s in silent:
        run = run + 1 if s else 0
        if run == int(max_gap_s / 0.02):
            gaps += 1
    return gaps


import torch  # noqa: E402
from transformers import pipeline  # noqa: E402

asr = pipeline("automatic-speech-recognition", model=whisper_dir, dtype=torch.float16, device="cuda:0")
results = []
for it in rep["items"]:
    for out in it["outputs"]:
        info = probe(out)
        x = decode(out)
        r = {"file": Path(out).name, **info, "clicks": clicks(decode(out, 24000), 24000), "gaps_over_2s": long_gaps(x, 16000)}
        if it.get("expected"):
            langs = {c["lang"] for c in it["expected"]}
            ref = " ".join(c["text"] for c in it["expected"])
            lang = "german" if "de" in langs and len(langs) == 1 else ("english" if langs == {"en"} else None)
            kw = {"task": "transcribe"}
            if lang:
                kw["language"] = lang
            hyp = asr({"raw": x, "sampling_rate": 16000}, generate_kwargs=kw, return_timestamps=True, chunk_length_s=30, batch_size=8)["text"]
            r["wer"] = round(wer(ref, hyp), 3)
            r["ref_words"] = len(norm(ref))
            r["hyp_words"] = len(norm(hyp))
            r["hyp_head"] = hyp[:300]
        results.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
(report_path.parent / "verify_report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
