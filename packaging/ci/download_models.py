"""Build-Hilfsskript: lädt alle Modelle herunter (inkl. VoiceDesign für die Stimm-Presets)."""
import logging
import sys
import time
from dataclasses import replace

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
from advtts.tts import catalog, download  # noqa: E402

last = [0.0]


def prog(d, t, f):
    if time.time() - last[0] > 30:
        last[0] = time.time()
        print(f"  {d/2**20:.0f}/{t/2**20:.0f} MB {f}", flush=True)


ids = sys.argv[1:] or ["piper-de-thorsten-high", "piper-de-kerstin-low", "piper-en-lessac-high", "qwen3-base-1.7b", "qwen3-custom-1.7b", "voicedesign"]
for mid in ids:
    if mid == "voicedesign":
        m = replace(catalog.model_by_id("qwen3-base-1.7b"), id="qwen3-voicedesign-1.7b", hf_repo="Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", role="design")
    else:
        m = catalog.model_by_id(mid)
    t0 = time.time()
    download.download_model(m, prog)
    print("OK", m.id, round(time.time() - t0), "s", round(catalog.installed_size_mb(m)), "MB", flush=True)
