"""Libra-TTS (0,3 Mrd. Parameter) – 16 Sprachen, acht feste Stimmen, die jede Sprache sprechen.

Liest die Sprachen, die Qwen3-TTS nicht kennt (Hindi, Arabisch, Bengalisch, Urdu), und auf Wunsch auch
alle anderen. Läuft in derselben Laufzeit wie Qwen3-TTS (PyTorch), auf der GPU und auf der CPU.
"""
from __future__ import annotations

import gc
import logging
import math
import os
import time

import numpy as np

from ..server import WorkerError, _is_oom
from . import BaseEngine, expected_seconds, plausibility, write_wav

log = logging.getLogger("ttsworker.libra")

GAP_SECONDS = 0.3  # Pause zwischen Teilen, in die das Modell einen langen Abschnitt zerlegt


class LibraEngine(BaseEngine):
    uses_gpu = True

    def __init__(self, server):
        super().__init__(server)
        self.key = None
        self.cfg = self.tok = self.front = self.backend = None
        self.device = "cpu"
        self.precision = "fp32"

    def load(self, args: dict) -> dict:
        try:
            import torch
            from libra_tts.config import Config
            from libra_tts.frontend import FrontEnd
            from libra_tts.prompt import Tokenizer
            from libra_tts.torch_backend import TorchBackend
        except Exception as e:  # noqa: BLE001
            raise WorkerError("dependency", "Libra-TTS lässt sich in der TTS-Laufzeit nicht laden.", repr(e))

        path = args.get("model") or ""
        if not os.path.isfile(os.path.join(path, "model.safetensors")):
            raise WorkerError("model_missing", "Das Modell Libra-TTS ist nicht installiert.", str(path))
        cuda = args.get("device", "auto") in ("auto", "cuda") and torch.cuda.is_available()
        prec = args.get("precision", "auto")
        if not cuda or prec == "fp32":
            dtype, precision = torch.float32, "fp32"
        elif prec in ("auto", "bf16") and torch.cuda.is_bf16_supported():
            dtype, precision = torch.bfloat16, "bf16"
        else:
            dtype, precision = torch.float16, "fp16"
        key = (path, cuda, precision)
        if key != self.key:
            self.unload()
            t0 = time.time()
            self.cfg = Config(path)
            self.tok = Tokenizer(self.cfg)
            self.front = FrontEnd(self.cfg, self.tok)
            try:
                self.backend = TorchBackend(self.cfg, device="cuda" if cuda else "cpu", dtype=dtype, compile=False)
            except Exception as e:  # noqa: BLE001
                if _is_oom(e):
                    self.unload()
                    raise WorkerError("oom", "Nicht genug Grafikspeicher (VRAM), um das Modell zu laden.", repr(e))
                raise
            self.key, self.device, self.precision = key, "cuda:0" if cuda else "cpu", precision
            log.info("Libra-TTS geladen in %.1fs (%s, %s)", time.time() - t0, self.device, precision)
        info = {"engine": "libra", "device": self.device, "precision": self.precision, "sample_rate": self.cfg.sample_rate}
        if cuda:
            info["gpu_name"] = torch.cuda.get_device_name(0)
            free, total = torch.cuda.mem_get_info()
            info["vram_free_mb"], info["vram_total_mb"] = free // 2**20, total // 2**20
        return info

    def prepare_voice(self, voice: dict) -> dict:
        if self.cfg is not None and voice.get("voice") not in self.cfg.voices:
            raise WorkerError("voice", f"Unbekannte Libra-Stimme: {voice.get('voice')}")
        return {"ok": True}

    def unload(self) -> None:
        self.key = None
        self.cfg = self.tok = self.front = self.backend = None
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:  # noqa: BLE001
            pass

    # ---------------------------------------------------------------- Synthese
    def _generate(self, items: list[dict], seed: int, temperature: float | None) -> list[np.ndarray]:
        """Audio je Abschnitt; alle Teile werden gemeinsam in einem Stapel berechnet."""
        from libra_tts import end_run_on
        from libra_tts.config import Sampling
        from libra_tts.prompt import build_prompt

        cfg = self.cfg
        s = Sampling(**cfg.raw["sampling"])
        if temperature is not None:
            s.temperature = s.sub_temperature = temperature
        utts = []  # (Abschnitt, Sprache, Teiltext)
        for i, it in enumerate(items):
            lang = it.get("lang", "en")
            utts += [(i, lang, u) for u in self.front.utterances(it["text"], lang)]
        prompts = [build_prompt(cfg, self.front.encode(u, lg), items[i]["voice"]["voice"], lg) for i, lg, u in utts]
        est = [len(u) / cfg.language(lg)["chars_per_second"] * cfg.frame_rate for _, lg, u in utts]
        caps = [min(cfg.max_frames, int(e * 2.5) + 75) for e in est]
        seeds = [(seed * 1000003 + 7919 * k) & 0x7FFFFFFF for k in range(len(utts))]
        codes = self.backend.generate(prompts, seeds, caps, s) if prompts else []
        pause = np.zeros(int(GAP_SECONDS * cfg.sample_rate), np.float32)
        parts: list[list[np.ndarray]] = [[] for _ in items]
        for (i, _, _), c, e in zip(utts, codes, est):
            audio = end_run_on(self.backend.decode(c), e, cfg.sample_rate, cfg.frame_rate) if len(c) else pause[:0]
            parts[i] += [pause, audio] if parts[i] else [audio]
        return [np.concatenate(p) if p else np.zeros(0, np.float32) for p in parts]

    def synthesize(self, req_id, items: list[dict], options: dict, cancel_flag) -> dict:
        if self.backend is None:
            raise WorkerError("model_missing", "Das Modell Libra-TTS ist nicht geladen.")
        size = max(1, int(options.get("batch_size", 4))) if self.device.startswith("cuda") else 1
        retries = int(options.get("retries", 2))
        base_seed = int(options.get("seed", 1234))
        gen = options.get("generation") or {}
        done = oom = 0
        queue = [items[i:i + size] for i in range(0, len(items), size)]
        while queue and not cancel_flag.is_set():
            batch = queue.pop(0)
            t0 = time.time()
            try:
                outs = self._generate(batch, base_seed + done, gen.get("temperature"))
            except Exception as e:  # noqa: BLE001
                if not _is_oom(e):
                    raise
                self.backend._frames.clear()
                gc.collect()
                oom += 1
                if len(batch) == 1:
                    raise WorkerError("oom", "Nicht genug Grafikspeicher (VRAM) für diesen Textabschnitt.", repr(e))
                self.server.event(req_id, "warning", code="oom_retry", message=f"Grafikspeicher knapp – Stapelgröße {len(batch)} wird reduziert")
                half = math.ceil(len(batch) / 2)
                queue[0:0] = [batch[:half], batch[half:]]
                continue
            elapsed = time.time() - t0
            sr = self.cfg.sample_rate
            for it, wav in zip(batch, outs):
                lang = it.get("lang", "en")
                want = expected_seconds(it["text"], lang)
                problem = plausibility(it["text"], len(wav) / sr, lang)
                for attempt in range(1, retries + 1):
                    if not problem or cancel_flag.is_set():
                        break
                    log.warning("Abschnitt %s: Dauer %.1fs bei %d Zeichen (%s) – Neuversuch %d", it["id"], len(wav) / sr, len(it["text"]), problem, attempt)
                    wav2 = self._generate([it], base_seed + 7919 * attempt + done, gen.get("temperature"))[0]
                    p2 = plausibility(it["text"], len(wav2) / sr, lang)
                    if p2 is None or abs(len(wav2) / sr - want) < abs(len(wav) / sr - want):
                        wav, problem = wav2, p2
                dur = write_wav(it["out"], wav, sr)
                done += 1
                self.server.event(req_id, "item_done", item_id=it["id"], duration=dur, seconds=round(elapsed / len(batch), 3), warning=problem)
        return {"done": done, "cancelled": cancel_flag.is_set(), "oom_downgrades": oom}
