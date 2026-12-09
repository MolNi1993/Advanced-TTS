"""GPU-Benchmark und Qualitätsprüfung (läuft mit der TTS-Laufzeit-Python).

Teil A: erzeugt die mitgelieferten Stimmen mit dem Qwen3-VoiceDesign-Modell
        (mehrere Kandidaten, Auswahl per Whisper-Wortfehlerrate).
Teil B: testet den echten TTS-Worker (Protokoll, Stapelgrößen, RTF) und prüft
        jede Ausgabe automatisch mit Whisper (Spracherkennung) auf Verständlichkeit.

Aufruf: python bench.py <ausgabeordner> [design|worker|all]
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("ADVTTS_WORKER_DIR", str(ROOT / "worker"))

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "bench_out")
MODE = sys.argv[2] if len(sys.argv) > 2 else "all"
OUT.mkdir(parents=True, exist_ok=True)
REPORT: dict = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}
LOCAL = Path(os.environ["LOCALAPPDATA"]) / "ADV TTS (W01)" / "models"


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ Whisper
_asr = None


def asr(audio: np.ndarray, sr: int, lang: str) -> str:
    global _asr
    import librosa
    import torch
    from transformers import pipeline

    if _asr is None:
        from huggingface_hub import snapshot_download

        d = snapshot_download("openai/whisper-large-v3-turbo", local_dir=str(OUT.parent / "whisper-large-v3-turbo"))
        _asr = pipeline("automatic-speech-recognition", model=d, torch_dtype=torch.float16, device="cuda:0")
    a16 = librosa.resample(audio.astype(np.float32), orig_sr=sr, target_sr=16000)
    res = _asr({"raw": a16, "sampling_rate": 16000}, generate_kwargs={"language": "german" if lang == "de" else "english", "task": "transcribe"},
               return_timestamps=len(a16) > 16000 * 29)
    return res["text"].strip()


def _norm_words(t: str) -> list[str]:
    t = unicodedata.normalize("NFKC", t.lower())
    t = re.sub(r"[^\w\säöüß]", " ", t)
    return t.split()


def wer(ref: str, hyp: str) -> float:
    r, h = _norm_words(ref), _norm_words(hyp)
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


# ------------------------------------------------------------------ Testtexte


def normalize(t, lang):  # Testtexte sind bereits ausgeschrieben
    return t


DE = [
    "Die Sonne ging langsam hinter den Hügeln unter, und über dem stillen See lag ein warmes, goldenes Licht.",
    "Am dritten Oktober zweitausendsechsundzwanzig beginnt um vierzehn Uhr dreißig die Informationsveranstaltung im großen Saal.",
    "Bitte beachten Sie, dass die Anmeldung nur noch bis Freitag möglich ist. Danach werden keine weiteren Teilnehmer mehr aufgenommen.",
    "Der Bericht zeigt deutlich, dass sich die Ausgaben im vergangenen Jahr um etwa zwölf Prozent erhöht haben.",
    "Wissenschaftlerinnen und Wissenschaftler untersuchen seit Jahrzehnten, wie Sprache im menschlichen Gehirn verarbeitet wird.",
    "Kurz gesagt: Es funktioniert.",
    "Zwischen den beiden Weltkriegen veränderte sich das politische Gefüge Europas grundlegend, und viele Grenzen wurden neu gezogen, was zu Spannungen führte, die über Jahrzehnte nachwirkten.",
    "Herr Doktor Müller wohnt in der Bahnhofstraße zwölf und ist telefonisch am besten vormittags erreichbar.",
]
EN = [
    "The sun slowly set behind the hills, and a warm golden light lay over the quiet lake.",
    "On October third, twenty twenty-six, the information session begins at two thirty P M in the main hall.",
    "Please note that registration is only possible until Friday. After that, no further participants will be accepted.",
    "The report clearly shows that expenses rose by approximately twelve percent over the past year.",
    "In short: it works.",
    "Scientists have been studying for decades how language is processed in the human brain, and new imaging methods keep revealing surprising details about this remarkable process.",
]

DESIGNS = [
    {
        "id": "de_lena", "name": "Lena", "lang": "de", "gender": "weiblich",
        "description": "Weiblich, deutsch, warm und klar – ruhige Hörbuch-Erzählerin",
        "instruct": "A warm, clear female voice in her early thirties speaking standard High German without any accent, like a professional audiobook narrator: calm, friendly, natural intonation, moderate pace, very clear articulation.",
        "text": "Guten Tag und herzlich willkommen. Ich lese Ihnen heute einen Text vor, ruhig, deutlich und in angenehmem Tempo, damit Sie gut zuhören können.",
    },
    {
        "id": "de_jonas", "name": "Jonas", "lang": "de", "gender": "männlich",
        "description": "Männlich, deutsch, ruhig und sonor – professioneller Sprecher",
        "instruct": "A calm, warm male voice around forty years old speaking standard High German without any accent, like a professional audiobook narrator: deep, steady, natural intonation, moderate pace, clear articulation.",
        "text": "Guten Tag und herzlich willkommen. Ich lese Ihnen heute einen Text vor, ruhig, deutlich und in angenehmem Tempo, damit Sie gut zuhören können.",
    },
    {
        "id": "en_emma", "name": "Emma", "lang": "en", "gender": "female",
        "description": "Weiblich, amerikanisches Englisch, warm und klar – Hörbuch-Erzählerin",
        "instruct": "A warm, clear female voice in her early thirties with a General American accent, like a professional audiobook narrator: calm, friendly, natural intonation, moderate pace, very clear articulation.",
        "text": "Hello, and welcome. Today I will read a text to you, calmly, clearly and at a comfortable pace, so that you can listen with ease.",
    },
    {
        "id": "en_daniel", "name": "Daniel", "lang": "en", "gender": "male",
        "description": "Männlich, britisches Englisch, ruhig und sonor – professioneller Sprecher",
        "instruct": "A calm, warm male voice around forty years old with a neutral British English accent, like a professional audiobook narrator: deep, steady, natural intonation, moderate pace, clear articulation.",
        "text": "Hello, and welcome. Today I will read a text to you, calmly, clearly and at a comfortable pace, so that you can listen with ease.",
    },
]


def part_design():
    import torch
    from qwen_tts import Qwen3TTSModel

    vd = LOCAL / "qwen3-voicedesign-1.7b"
    log("== VoiceDesign laden", vd)
    t0 = time.time()
    m = Qwen3TTSModel.from_pretrained(str(vd), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")
    log("geladen in", round(time.time() - t0, 1), "s")
    voices_out = OUT / "voices"
    results = []
    for d in DESIGNS:
        lang = "German" if d["lang"] == "de" else "English"
        cands = []
        for seed in (11, 22, 33, 44):
            torch.manual_seed(seed)
            t0 = time.time()
            wavs, sr = m.generate_voice_design(text=d["text"], language=lang, instruct=d["instruct"], max_new_tokens=600)
            gen = time.time() - t0
            a = np.asarray(wavs[0], dtype=np.float32)
            dur = len(a) / sr
            hyp = asr(a, sr, d["lang"])
            w = wer(d["text"], hyp)
            p = OUT / "design" / f"{d['id']}_{seed}.wav"
            p.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(p), a, sr)
            log(f"  {d['id']} seed {seed}: {dur:.1f}s audio in {gen:.1f}s, WER {w:.3f} :: {hyp}")
            cands.append({"seed": seed, "wer": w, "dur": dur, "hyp": hyp, "path": str(p), "rtf": gen / max(dur, 0.1)})
        ok = [c for c in cands if 6 <= c["dur"] <= 16]
        best = min(ok or cands, key=lambda c: (c["wer"], abs(c["dur"] - 10)))
        vdir = voices_out / d["id"]
        vdir.mkdir(parents=True, exist_ok=True)
        a, sr = sf.read(best["path"], dtype="float32")
        # Referenz: Stille trimmen, 24 kHz mono
        thr = np.max(np.abs(a)) * 0.01
        idx = np.where(np.abs(a) > thr)[0]
        a = a[max(0, idx[0] - int(0.05 * sr)): idx[-1] + int(0.15 * sr)]
        sf.write(str(vdir / "ref.wav"), a, sr, subtype="PCM_16")
        meta = {"name": d["name"], "lang": d["lang"], "description": d["description"], "ref_audio": "ref.wav", "ref_text": d["text"],
                "created_with": "Qwen3-TTS-12Hz-1.7B-VoiceDesign", "instruct": d["instruct"], "seed": best["seed"], "asr_wer": best["wer"]}
        (vdir / "voice.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        results.append({"id": d["id"], **{k: best[k] for k in ("seed", "wer", "dur", "hyp", "rtf")}})
        log(f"  -> gewählt: seed {best['seed']} (WER {best['wer']:.3f})")
    REPORT["design"] = results
    del m
    torch.cuda.empty_cache()


def part_worker():
    import logging

    logging.basicConfig(level=logging.INFO, filename=str(OUT / f"bench_worker_{os.environ.get('BENCH_ACCEL', 'auto')}.log"),
                        format="%(asctime)s %(name)s %(message)s", encoding="utf-8")
    os.environ["ADVTTS_RUNTIME_PYTHON"] = sys.executable
    from advtts import paths
    from advtts.tts.client import WorkerClient

    # Worker-Quellcode aus dem Projekt verwenden
    paths.worker_source_dir = lambda: ROOT / "worker"  # type: ignore
    voices_dir = OUT / "voices"
    c = WorkerClient()
    t0 = time.time()
    hello = c.start()
    log("== Worker hello", hello, round(time.time() - t0, 1), "s")
    REPORT["hello"] = hello
    models = {"base": str(LOCAL / "qwen3-base-1.7b"), "custom": str(LOCAL / "qwen3-custom-1.7b")}
    t0 = time.time()
    accel = os.environ.get("BENCH_ACCEL", "auto")
    info = c.request("load", {"engine": "qwen3", "models": models, "device": "auto", "precision": "auto", "preload": ["base", "custom"], "accel": accel}, timeout=900)
    log("== load", info, round(time.time() - t0, 1), "s")
    REPORT["load"] = info
    voices = []
    for vd in sorted(voices_dir.glob("*/voice.json")):
        meta = json.loads(vd.read_text(encoding="utf-8"))
        voices.append((vd.parent.name, meta["lang"], {"type": "clone", "key": vd.parent.name, "ref_audio": str(vd.parent / "ref.wav"), "ref_text": meta["ref_text"]}))
    voices.append(("speaker_Aiden", "en", {"type": "speaker", "speaker": "Aiden"}))
    voices.append(("speaker_Ryan", "en", {"type": "speaker", "speaker": "Ryan"}))
    only = [v for v in os.environ.get("BENCH_VOICES", "").split(",") if v]
    if only:
        voices = [v for v in voices if v[0] in only]
    langs_only = [l for l in os.environ.get("BENCH_LANGS", "").split(",") if l]
    runs = []
    wav_dir = OUT / f"worker_{accel}"
    wav_dir.mkdir(parents=True, exist_ok=True)
    for vid, vlang, spec in voices:
        for lang, texts in (("de", DE), ("en", EN)):
            if langs_only and lang not in langs_only:
                continue
            if vid.startswith("speaker") and lang == "de" and vid != "speaker_Aiden":
                continue
            for bs in ((1, 4, 8) if vid == "de_lena" and lang == "de" and accel == "off" else (4,)):
                items = [{"id": i, "text": normalize(t, lang), "lang": lang, "voice": spec, "out": str(wav_dir / f"{vid}_{lang}_bs{bs}_{i}.wav")} for i, t in enumerate(texts)]
                events = []
                t0 = time.time()
                res = c.request("synth", {"engine": "qwen3", "items": items, "options": {"batch_size": bs, "retries": 2, "seed": 1234}}, timeout=3600,
                                on_event=lambda m: events.append(m))
                el = time.time() - t0
                total_audio = sum(e.get("duration", 0) for e in events if e.get("event") == "item_done")
                wers = []
                for it in items:
                    a, sr = sf.read(it["out"], dtype="float32")
                    hyp = asr(a, sr, lang)
                    w = wer(it["text"], hyp)
                    wers.append(w)
                    if w > 0.15:
                        log(f"     ! WER {w:.2f}: {it['text'][:80]} -> {hyp[:120]}")
                warn = [e for e in events if e.get("warning")]
                r = {"accel": accel, "voice": vid, "voice_lang": vlang, "lang": lang, "batch": bs, "elapsed": round(el, 1), "audio": round(total_audio, 1),
                     "rtf": round(el / max(total_audio, 0.1), 3), "wer_mean": round(float(np.mean(wers)), 3), "wer_max": round(float(np.max(wers)), 3),
                     "warnings": len(warn), "result": res}
                runs.append(r)
                log(f"  {vid:14s} {lang} bs={bs}: {total_audio:6.1f}s Audio in {el:6.1f}s  RTF {r['rtf']:.2f}  WER Ø {r['wer_mean']:.3f} max {r['wer_max']:.3f}  Warn {len(warn)}")
    REPORT["runs"] = runs
    mem = c.request("memory", {})
    REPORT["memory"] = mem
    log("== VRAM", mem)
    c.stop()


if __name__ == "__main__":
    try:
        if MODE in ("design", "all"):
            part_design()
        if MODE in ("worker", "all"):
            part_worker()
    finally:
        REPORT["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        (OUT / f"report_{MODE}_{os.environ.get('BENCH_ACCEL', 'auto')}.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=2), encoding="utf-8")
        log("Bericht fertig")
