"""Piper (ONNX, CPU) – schneller, qualitativ einfacherer Fallback."""
from __future__ import annotations

import logging
import time

import numpy as np

from ..server import WorkerError
from . import BaseEngine, plausibility, write_wav

log = logging.getLogger("ttsworker.piper")


class PiperEngine(BaseEngine):
    uses_gpu = False

    def __init__(self, server):
        super().__init__(server)
        self.voices: dict[str, object] = {}

    def load(self, args: dict) -> dict:
        try:
            import piper  # noqa: F401
        except Exception as e:  # noqa: BLE001
            raise WorkerError("dependency", "Das Paket piper-tts ist in der TTS-Laufzeit nicht installiert.", repr(e))
        return {"engine": "piper", "device": "cpu", "precision": "fp32 (ONNX)", "sample_rate": 24000}

    def _voice(self, spec: dict):
        path = spec.get("model")
        if not path:
            raise WorkerError("voice", "Piper-Stimme ohne Modellpfad.")
        v = self.voices.get(path)
        if v is None:
            from piper import PiperVoice

            try:
                v = PiperVoice.load(path, config_path=path + ".json", use_cuda=False)
            except FileNotFoundError as e:
                raise WorkerError("model_missing", "Die Piper-Stimme ist nicht installiert.", repr(e))
            self.voices[path] = v
        return v

    def prepare_voice(self, voice: dict) -> dict:
        self._voice(voice)
        return {"ok": True}

    def synthesize(self, req_id, items, options, cancel_flag) -> dict:
        from piper.config import SynthesisConfig

        results = []
        for it in items:
            if cancel_flag.is_set():
                break
            t0 = time.time()
            voice = self._voice(it["voice"])
            cfg = SynthesisConfig(length_scale=float(options.get("length_scale", 1.0)), normalize_audio=True)
            parts = []
            sr = voice.config.sample_rate
            for ch in voice.synthesize(it["text"], syn_config=cfg):
                parts.append(ch.audio_float_array.astype(np.float32))
                sr = ch.sample_rate
                # natürliche kurze Pause zwischen Sätzen innerhalb eines Abschnitts
                parts.append(np.zeros(int(sr * 0.25), dtype=np.float32))
            audio = np.concatenate(parts) if parts else np.zeros(0, np.float32)
            dur = write_wav(it["out"], audio, sr)
            warn = plausibility(it["text"], dur, it.get("lang", "de"))
            res = {"item_id": it["id"], "duration": dur, "seconds": round(time.time() - t0, 3), "warning": warn}
            results.append(res)
            self.server.event(req_id, "item_done", **res)
        return {"done": len(results), "cancelled": cancel_flag.is_set()}

    def unload(self) -> None:
        self.voices.clear()
