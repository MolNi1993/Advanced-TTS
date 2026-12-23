"""Qwen3-TTS (12 Hz, 1.7B) – Standard-Engine mit hoher Sprachqualität.

- Base-Modell: Stimmklonen aus Referenzaufnahme (mitgelieferte Stimmen + eigene)
- CustomVoice-Modell: eingebaute Sprecher (z. B. Aiden, Ryan)
- bf16 auf Ampere-GPUs (RTX 3090), SDPA-Attention (kein flash-attn nötig)
- Stapelverarbeitung mehrerer Abschnitte, OOM-Erkennung mit Rückfall auf
  kleinere Stapel, Plausibilitätsprüfung der Audiodauer mit Neuversuch.
"""
from __future__ import annotations

import gc
import logging
import math
import os
import random
import time

import numpy as np

from ..server import WorkerError, _is_oom
from . import BaseEngine, density, expected_seconds, plausibility, write_wav

log = logging.getLogger("ttsworker.qwen3")

LANG_NAMES = {"de": "German", "en": "English", "fr": "French", "es": "Spanish", "pt": "Portuguese", "ru": "Russian", "zh": "Chinese",
              "it": "Italian", "ja": "Japanese", "ko": "Korean"}
TOKENS_PER_SECOND = 12.5


class Qwen3Engine(BaseEngine):
    uses_gpu = True

    def __init__(self, server):
        super().__init__(server)
        self.models: dict[str, object] = {}  # kind -> Qwen3TTSModel
        self.model_paths: dict[str, str] = {}
        self.device = "cpu"
        self.dtype = None
        self.precision = "fp32"
        self.prompts: dict[str, object] = {}
        self.attn = "sdpa"
        self.fast: dict[str, object] = {}  # kind -> FasterQwen3TTS (CUDA-Graphs)
        self.accel = "auto"

    # ---------------------------------------------------------------- Laden
    def load(self, args: dict) -> dict:
        try:
            import torch
            import qwen_tts  # noqa: F401
        except Exception as e:  # noqa: BLE001
            raise WorkerError("dependency", "Qwen3-TTS ist in der TTS-Laufzeit nicht installiert.", repr(e))

        want_dev = args.get("device", "auto")
        if want_dev in ("auto", "cuda") and torch.cuda.is_available():
            self.device = "cuda:0"
        else:
            if want_dev == "cuda":
                log.warning("CUDA angefordert, aber nicht verfügbar – CPU wird verwendet")
            self.device = "cpu"
        prec = args.get("precision", "auto")
        if self.device == "cpu":
            self.dtype, self.precision = torch.float32, "fp32"
        elif prec in ("auto", "bf16") and torch.cuda.is_bf16_supported():
            self.dtype, self.precision = torch.bfloat16, "bf16"
        elif prec == "fp32":
            self.dtype, self.precision = torch.float32, "fp32"
        else:
            self.dtype, self.precision = torch.float16, "fp16"
        if self.device.startswith("cuda"):
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True

        accel = args.get("accel", "auto")
        if accel != self.accel:
            for kind in list(self.models):
                self._drop(kind)
            self.accel = accel
        paths = args.get("models") or {}
        # nicht mehr gewünschte Modelle entladen
        for kind in list(self.models):
            if paths.get(kind) != self.model_paths.get(kind):
                self._drop(kind)
        self.model_paths = {k: v for k, v in paths.items() if v}
        preload = args.get("preload") or list(self.model_paths)
        for kind in preload:
            if kind in self.model_paths:
                self._get_model(kind)
        info = {
            "engine": "qwen3",
            "device": self.device,
            "precision": self.precision,
            "sample_rate": 24000,
            "loaded": list(self.models),
            "accelerated": sorted(self.fast),
        }
        if self.device.startswith("cuda"):
            info["gpu_name"] = torch.cuda.get_device_name(0)
            free, total = torch.cuda.mem_get_info()
            info["vram_free_mb"] = free // 2**20
            info["vram_total_mb"] = total // 2**20
        return info

    def _get_model(self, kind: str):
        m = self.models.get(kind)
        if m is not None:
            return m
        path = self.model_paths.get(kind)
        if not path or not os.path.isdir(path):
            raise WorkerError("model_missing", f"Das Qwen3-TTS-Modell ({kind}) ist nicht installiert.", str(path))
        import torch
        from qwen_tts import Qwen3TTSModel

        t0 = time.time()
        if self.accel != "off" and self.device.startswith("cuda"):
            try:
                from faster_qwen3_tts import FasterQwen3TTS

                log.info("Lade Qwen3-TTS %s mit CUDA-Graph-Beschleunigung von %s (%s)", kind, path, self.precision)
                fast = FasterQwen3TTS.from_pretrained(path, device="cuda", dtype=self.dtype, attn_implementation=self.attn, max_seq_len=2048)
                try:
                    fast.warmup()
                except Exception:  # noqa: BLE001
                    log.warning("Warmup der CUDA-Graphen fehlgeschlagen", exc_info=True)
                self.fast[kind] = fast
                self.models[kind] = fast.model
                log.info("Modell %s (beschleunigt) geladen in %.1fs, VRAM %.0f MB", kind, time.time() - t0, torch.cuda.memory_allocated() / 2**20)
                return fast.model
            except ImportError:
                log.info("faster-qwen3-tts nicht installiert – Standard-Inferenz")
            except Exception as e:  # noqa: BLE001
                if _is_oom(e):
                    self._free()
                log.warning("Beschleunigte Inferenz nicht verfügbar (%s) – Standard-Inferenz wird verwendet", e, exc_info=True)
                self.fast.pop(kind, None)
                self._free()
        log.info("Lade Qwen3-TTS %s von %s (%s, %s)", kind, path, self.device, self.precision)
        try:
            m = Qwen3TTSModel.from_pretrained(path, device_map=self.device, dtype=self.dtype, attn_implementation=self.attn, local_files_only=True)
        except Exception as e:  # noqa: BLE001
            if _is_oom(e):
                self._free()
                raise WorkerError("oom", "Nicht genug Grafikspeicher (VRAM), um das Modell zu laden.", repr(e))
            if "attn" in str(e).lower() and self.attn != "eager":
                log.warning("SDPA nicht verfügbar (%s) – verwende eager attention", e)
                self.attn = "eager"
                m = Qwen3TTSModel.from_pretrained(path, device_map=self.device, dtype=self.dtype, attn_implementation="eager", local_files_only=True)
            else:
                raise
        self.models[kind] = m
        log.info("Modell %s geladen in %.1fs", kind, time.time() - t0)
        if self.device.startswith("cuda"):
            log.info("VRAM belegt: %.0f MB", torch.cuda.memory_allocated() / 2**20)
        return m

    def _drop(self, kind: str) -> None:
        self.models.pop(kind, None)
        self.fast.pop(kind, None)
        if kind == "base":
            self.prompts.clear()
        self._free()

    def _free(self) -> None:
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:  # noqa: BLE001
            pass

    def unload(self) -> None:
        self.fast.clear()
        self.models.clear()
        self.prompts.clear()
        self._free()

    # ---------------------------------------------------------------- Stimmen
    def _clone_prompt(self, voice: dict):
        key = voice.get("key") or voice.get("ref_audio")
        if key in self.prompts:
            return self.prompts[key]
        model = self._get_model("base")
        ref_audio = voice.get("ref_audio")
        if not ref_audio or not os.path.isfile(ref_audio):
            raise WorkerError("voice", "Die Referenzaufnahme der Stimme wurde nicht gefunden.", str(ref_audio))
        import soundfile as sf

        wav, sr = sf.read(ref_audio, dtype="float32", always_2d=False)
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        ref_text = (voice.get("ref_text") or "").strip()
        xvec = bool(voice.get("x_vector_only")) or not ref_text
        items = model.create_voice_clone_prompt(ref_audio=(wav, sr), ref_text=ref_text or None, x_vector_only_mode=xvec)
        self.prompts[key] = items
        return items

    def prepare_voice(self, voice: dict) -> dict:
        if voice.get("type") == "clone":
            self._clone_prompt(voice)
        elif voice.get("type") == "speaker":
            self._get_model("custom")
        return {"ok": True}

    # ---------------------------------------------------------------- Synthese
    def _generate(self, batch: list[dict], seed: int, gen_opts: dict) -> list[tuple[np.ndarray, int]]:
        import torch

        voice = batch[0]["voice"]
        texts = [it["text"] for it in batch]
        langs = [LANG_NAMES.get(it.get("lang", "de"), "Auto") for it in batch]
        # Obergrenze der Tokens je Text aus der erwarteten Sprechdauer
        limits = [min(4096, int(TOKENS_PER_SECOND * (len(it["text"]) / density(it.get("lang", "de")) / 7.0 + 5.0)) + 24) for it in batch]
        kwargs = dict(max_new_tokens=max(limits))
        for k in ("temperature", "top_p", "top_k", "repetition_penalty"):
            if k in gen_opts and gen_opts[k] is not None:
                kwargs[k] = gen_opts[k]
        torch.manual_seed(seed)
        random.seed(seed)
        np.random.seed(seed % (2**32))
        if self.device.startswith("cuda"):
            torch.cuda.manual_seed_all(seed)
        kind = "custom" if voice.get("type") == "speaker" else "base"
        self._get_model(kind)
        fast = self.fast.get(kind)
        if fast is not None:
            outs = []
            g = {k: kwargs[k] for k in ("temperature", "top_p", "top_k", "repetition_penalty") if k in kwargs}
            for t, lg, n_tok in zip(texts, langs, limits):
                if kind == "custom":
                    wavs, sr = fast.generate_custom_voice(text=t, speaker=voice["speaker"], language=lg, instruct=voice.get("instruct") or None, max_new_tokens=n_tok, **g)
                else:
                    wavs, sr = fast.generate_voice_clone(text=t, language=lg, voice_clone_prompt=self._clone_prompt(voice), max_new_tokens=n_tok, **g)
                outs.append((np.asarray(wavs[0], dtype=np.float32).reshape(-1), int(sr)))
            return outs
        if voice.get("type") == "speaker":
            model = self._get_model("custom")
            instruct = voice.get("instruct") or ""
            wavs, sr = model.generate_custom_voice(
                text=texts, language=langs, speaker=[voice["speaker"]] * len(texts), instruct=[instruct] * len(texts) if instruct else None, **kwargs
            )
        elif voice.get("type") == "clone":
            model = self._get_model("base")
            prompt = self._clone_prompt(voice)
            wavs, sr = model.generate_voice_clone(text=texts, language=langs, voice_clone_prompt=prompt, **kwargs)
        else:
            raise WorkerError("voice", f"Unbekannter Stimmentyp für Qwen3: {voice.get('type')}")
        return [(np.asarray(w, dtype=np.float32).reshape(-1), int(sr)) for w in wavs]

    def synthesize(self, req_id, items: list[dict], options: dict, cancel_flag) -> dict:
        batch_size = max(1, int(options.get("batch_size", 4)))
        if self.fast:
            # CUDA-Graph-Pfad arbeitet abschnittsweise – so wird jeder fertige Abschnitt sofort gemeldet
            batch_size = 1
        max_retries = int(options.get("retries", 2))
        gen_opts = options.get("generation") or {}
        base_seed = int(options.get("seed", 1234))
        done = 0
        oom_downgrades = 0

        # Stapel nur aus Abschnitten mit gleicher Stimme bilden, Reihenfolge erhalten
        groups: list[list[dict]] = []
        for it in items:
            vkey = repr(sorted(it["voice"].items()))
            if groups and len(groups[-1]) < batch_size and repr(sorted(groups[-1][0]["voice"].items())) == vkey:
                groups[-1].append(it)
            else:
                groups.append([it])

        queue = list(groups)
        while queue:
            if cancel_flag.is_set():
                break
            batch = queue.pop(0)
            t0 = time.time()
            try:
                outs = self._generate(batch, base_seed + done, gen_opts)
            except WorkerError:
                raise
            except Exception as e:  # noqa: BLE001
                if _is_oom(e):
                    self._free()
                    oom_downgrades += 1
                    log.warning("CUDA-OOM bei Stapelgröße %d – Neuversuch mit kleinerem Stapel", len(batch))
                    self.server.event(req_id, "warning", code="oom_retry", message=f"Grafikspeicher knapp – Stapelgröße {len(batch)} wird reduziert")
                    if len(batch) > 1:
                        half = math.ceil(len(batch) / 2)
                        queue[0:0] = [batch[:half], batch[half:]]
                        continue
                    raise WorkerError("oom", "Nicht genug Grafikspeicher (VRAM) für diesen Textabschnitt.", repr(e))
                raise
            elapsed = time.time() - t0
            for it, (wav, sr) in zip(batch, outs):
                dur = len(wav) / sr
                lang = it.get("lang", "de")
                problem = plausibility(it["text"], dur, lang)
                attempt = 0
                best = (wav, sr, problem)
                while problem and attempt < max_retries and not cancel_flag.is_set():
                    attempt += 1
                    log.warning("Abschnitt %s: Dauer %.1fs bei %d Zeichen (%s) – Neuversuch %d", it["id"], dur, len(it["text"]), problem, attempt)
                    try:
                        (wav2, sr2), = self._generate([it], base_seed + 7919 * attempt + done, gen_opts)
                    except Exception as e:  # noqa: BLE001
                        if _is_oom(e):
                            self._free()
                            break
                        raise
                    dur2 = len(wav2) / sr2
                    p2 = plausibility(it["text"], dur2, lang)
                    if p2 is None or abs(dur2 - expected_seconds(it["text"], lang)) < abs(len(best[0]) / best[1] - expected_seconds(it["text"], lang)):
                        best = (wav2, sr2, p2)
                    problem = p2
                    dur = dur2
                wav, sr, problem = best
                dur_written = write_wav(it["out"], wav, sr)
                done += 1
                self.server.event(
                    req_id,
                    "item_done",
                    item_id=it["id"],
                    duration=dur_written,
                    seconds=round(elapsed / len(batch), 3),
                    warning=problem,
                )
        return {"done": done, "cancelled": cancel_flag.is_set(), "oom_downgrades": oom_downgrades}
