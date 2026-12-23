"""Katalog der unterstützten TTS-Engines, Modelle und Stimmen.

Neue Engines/Modelle werden hier eingetragen; Worker-seitig kommt ein Backend
in worker/ttsworker/engines hinzu. Der Rest der Anwendung bleibt unverändert.
"""
from __future__ import annotations

import json
import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .. import paths
from ..i18n import N_, tr
from .. import langs

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EngineDef:
    id: str
    name: str
    description: str
    gpu: bool
    default: bool = False
    supports_cloning: bool = False
    tunables: tuple[str, ...] = ()  # zusätzliche, sinnvolle Regler


@dataclass(frozen=True)
class ModelDef:
    id: str
    engine: str
    name: str
    version: str
    languages: tuple[str, ...]
    description: str
    hf_repo: str
    files: tuple[str, ...] = ()  # leer = komplettes Repository
    size_mb: int = 0
    license: str = ""
    license_url: str = ""
    role: str = ""  # qwen3: base | custom; piper: voice
    required: bool = False  # für Engine zwingend nötig
    voice_name: str = ""  # Piper: Anzeigename der Stimme
    voice_lang: str = ""
    voice_desc: str = ""
    revision: str = "main"  # Stand des Modell-Repositorys

    @property
    def local_dir(self) -> Path:
        return paths.models_dir() / self.id


ENGINES: dict[str, EngineDef] = {
    "qwen3": EngineDef(
        "qwen3",
        tr("Qwen3-TTS 1.7B (Standard, höchste Qualität, GPU)"),
        tr(
            "KI-Sprachsynthese von Alibaba Qwen (Apache-2.0). Sehr natürliche Aussprache in Deutsch, Englisch, Französisch, "
            "Spanisch, Portugiesisch, Russisch und Chinesisch; die übrigen Sprachen liest Libra-TTS. Läuft lokal auf der NVIDIA-GPU."
        ),
        gpu=True,
        default=True,
        supports_cloning=True,
        tunables=("expressiveness",),
    ),
    "libra": EngineDef(
        "libra",
        tr("Libra-TTS (alle Sprachen, sehr schnell)"),
        tr(
            "Kleines, schnelles Sprachmodell (Apache-2.0) mit acht Stimmen, die jede der elf Sprachen sprechen – "
            "auch Hindi, Arabisch, Bengalisch und Urdu. Läuft auf der GPU und auf der CPU."
        ),
        gpu=True,
    ),
    "piper": EngineDef(
        "piper",
        tr("Piper (schneller Fallback, CPU)"),
        tr("Sehr schnelle, schlanke Sprachsynthese auf der CPU. Hörbar einfachere Qualität – als Ausweichlösung gedacht."),
        gpu=False,
    ),
}

MODELS: list[ModelDef] = [
    ModelDef(
        id="qwen3-base-1.7b",
        engine="qwen3",
        name="Qwen3-TTS 12Hz 1.7B Base",
        version="12Hz-1.7B (Jan. 2026)",
        languages=("de", "en", "fr", "es", "it", "pt", "ru", "zh", "ja", "ko"),
        description=tr(
            "Basismodell für die mitgelieferten deutschen/englischen Stimmen und eigene Referenzaufnahmen (Voice Cloning)."
        ),
        hf_repo="Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        size_mb=4540,
        license="Apache-2.0",
        license_url="https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        role="base",
        required=True,
    ),
    ModelDef(
        id="qwen3-custom-1.7b",
        engine="qwen3",
        name="Qwen3-TTS 12Hz 1.7B CustomVoice",
        version="12Hz-1.7B (Jan. 2026)",
        languages=("de", "en", "fr", "es", "it", "pt", "ru", "zh", "ja", "ko"),
        description=tr("Optionales Modell mit 9 eingebauten Sprechern (u. a. Aiden und Ryan, englische Muttersprachler)."),
        hf_repo="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        size_mb=4520,
        license="Apache-2.0",
        license_url="https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        role="custom",
    ),
    ModelDef(
        id="libra-tts",
        engine="libra",
        name="Libra-TTS",
        version="0.1.1 (Nov. 2026)",
        languages=("de", "en", "fr", "es", "pt", "ru", "zh", "hi", "ar", "bn", "ur"),
        description=tr("Acht Stimmen für alle elf Sprachen. Nötig für Hindi, Arabisch, Bengalisch und Urdu."),
        hf_repo="Ekam/Libra-TTS",
        files=("config.json", "tokenizer.json", "model.safetensors", "codec.safetensors", "LICENSE",
               "frontend/en_acronyms.txt", "frontend/en_lexicon.tsv", "frontend/zh_rare_tokens.json"),
        size_mb=953,
        license="Apache-2.0",
        license_url="https://huggingface.co/Ekam/Libra-TTS",
        role="libra",
        required=True,
        revision="a29b9e64155bffd08966f180502ca412cb358c92",
    ),
    ModelDef(
        id="piper-de-thorsten-high",
        engine="piper",
        name=tr("Piper – Thorsten (Deutsch, high)"),
        version=tr("Piper 1.x, Qualität high"),
        languages=("de",),
        description=tr("Deutsche Männerstimme (Thorsten-Voice), schneller CPU-Fallback."),
        hf_repo="rhasspy/piper-voices",
        files=("de/de_DE/thorsten/high/de_DE-thorsten-high.onnx", "de/de_DE/thorsten/high/de_DE-thorsten-high.onnx.json"),
        size_mb=109,
        license=tr("CC0-1.0 (Thorsten-Voice-Datensatz), Piper: GPL-3.0"),
        license_url="https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/thorsten/high",
        role="voice",
        voice_name="Thorsten",
        voice_lang="de",
        voice_desc=tr("Männlich, deutsch, klar und neutral"),
    ),
    ModelDef(
        id="piper-de-kerstin-low",
        engine="piper",
        name=tr("Piper – Kerstin (Deutsch, low)"),
        version=tr("Piper 1.x, Qualität low"),
        languages=("de",),
        description=tr("Deutsche Frauenstimme, sehr klein und schnell."),
        hf_repo="rhasspy/piper-voices",
        files=("de/de_DE/kerstin/low/de_DE-kerstin-low.onnx", "de/de_DE/kerstin/low/de_DE-kerstin-low.onnx.json"),
        size_mb=61,
        license="CC0-1.0, Piper: GPL-3.0",
        license_url="https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/kerstin/low",
        role="voice",
        voice_name="Kerstin",
        voice_lang="de",
        voice_desc=tr("Weiblich, deutsch"),
    ),
    ModelDef(
        id="piper-en-lessac-high",
        engine="piper",
        name=tr("Piper – Lessac (Englisch US, high)"),
        version=tr("Piper 1.x, Qualität high"),
        languages=("en",),
        description=tr("Amerikanisch-englische Stimme, schneller CPU-Fallback."),
        hf_repo="rhasspy/piper-voices",
        files=("en/en_US/lessac/high/en_US-lessac-high.onnx", "en/en_US/lessac/high/en_US-lessac-high.onnx.json"),
        size_mb=109,
        license=tr("Blizzard-2013-Lizenz (nur nicht-kommerziell), Piper: GPL-3.0"),
        license_url="https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/lessac/high",
        role="voice",
        voice_name="Lessac",
        voice_lang="en",
        voice_desc=tr("Weiblich, amerikanisches Englisch"),
    ),
]

QWEN_SPEAKERS = [
    # (Name, Muttersprache, Beschreibung)
    ("Aiden", "en", tr("Männlich, amerikanisches Englisch, klare Mittellage")),
    ("Ryan", "en", tr("Männlich, englisch, dynamisch und rhythmisch")),
    ("Serena", "zh", tr("Weiblich, warm und sanft (Muttersprache Chinesisch)")),
    ("Vivian", "zh", tr("Weiblich, hell (Muttersprache Chinesisch)")),
    ("Uncle_Fu", "zh", tr("Männlich, tief und ruhig (Muttersprache Chinesisch)")),
    ("Dylan", "zh", tr("Männlich, jugendlich (Muttersprache Chinesisch)")),
    ("Eric", "zh", tr("Männlich, lebhaft (Muttersprache Chinesisch)")),
    ("Ono_Anna", "ja", tr("Weiblich, leicht und verspielt (Muttersprache Japanisch)")),
    ("Sohee", "ko", tr("Weiblich, warm (Muttersprache Koreanisch)")),
]


# Libra-TTS: jede Stimme spricht jede Sprache
LIBRA_VOICES = [
    ("nina", "Nina", tr("Weiblich, warm")),
    ("omar", "Omar", tr("Männlich, tief")),
    ("sofia", "Sofia", tr("Weiblich, sanft")),
    ("jon", "Jon", tr("Männlich, klar")),
    ("aliya", "Aliya", tr("Weiblich, voll")),
    ("bob", "Bob", tr("Männlich, erzählend")),
    ("maya", "Maya", tr("Weiblich, behaglich")),
    ("sam", "Sam", tr("Männlich")),
]
# Komponenten der Schaltfläche „Empfohlene Komponenten installieren“
RECOMMENDED = ("qwen3-base-1.7b", "libra-tts", "piper-de-thorsten-high", "piper-en-lessac-high")
ALL_LANGUAGES = "*"  # Voice.lang: spricht jede Sprache wie eine Muttersprache
FALLBACK_ENGINE = "libra"  # liest Sprachen, die die gewählte Engine nicht kennt


def model_by_id(mid: str) -> ModelDef | None:
    return next((m for m in MODELS if m.id == mid), None)


def models_for_engine(engine: str) -> list[ModelDef]:
    return [m for m in MODELS if m.engine == engine]


def engine_languages(engine: str) -> set[str]:
    return {lg for m in models_for_engine(engine) for lg in m.languages}


def engine_for(engine: str, lang: str) -> str:
    """Engine, die diese Sprache liest: die gewählte oder ersatzweise Libra-TTS."""
    return engine if lang in engine_languages(engine) else FALLBACK_ENGINE


def engine_ready(engine: str, language: str = "auto") -> bool:
    """Ist ein Modell installiert, mit dem sich diese Sprache (bzw. die Hauptsprachen der Engine) lesen lässt?"""
    e = engine if language == "auto" else engine_for(engine, language)
    return any(is_installed(m) for m in models_for_engine(e))


def default_engine() -> str:
    return next(e.id for e in ENGINES.values() if e.default)


# ------------------------------------------------------------------ Installation


MARKER = ".installed.json"


def is_installed(m: ModelDef) -> bool:
    d = m.local_dir
    if not (d / MARKER).exists():
        return False
    if m.files:
        return all((d / f).exists() for f in m.files)
    return any(d.glob("*.safetensors")) or any(d.rglob("*.safetensors"))


def installed_size_mb(m: ModelDef) -> float:
    d = m.local_dir
    if not d.exists():
        return 0.0
    return sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 2**20


def delete_model(m: ModelDef) -> None:
    if m.local_dir.exists():
        shutil.rmtree(m.local_dir)


def model_file_path(m: ModelDef) -> Path:
    """Für Piper: Pfad der .onnx-Datei; sonst der Modellordner."""
    if m.engine == "piper":
        onnx = next((f for f in m.files if f.endswith(".onnx")), m.files[0])
        return m.local_dir / onnx
    return m.local_dir


# ------------------------------------------------------------------ Stimmen


@dataclass
class Voice:
    id: str
    engine: str
    name: str
    lang: str  # Muttersprache: de | en | …
    description: str
    model: str  # Modell-ID, die benötigt wird
    spec: dict = field(default_factory=dict)  # wird an den Worker übergeben
    source: str = "builtin"  # builtin | preset | user

    @property
    def label(self) -> str:
        return self.name if self.lang == ALL_LANGUAGES else f"{self.name} ({langs.name(self.lang)})"

    def native(self, lang: str) -> bool:
        return self.lang in (lang, ALL_LANGUAGES)


# Beschreibungen der mitgelieferten Stimmen (assets/voices/*/voice.json) für den Textkatalog;
# angezeigt wird tr(Beschreibung). Eigene Stimmen behalten ihre Beschreibung unverändert.
_PRESET_DESCRIPTIONS = (
    N_("Männlich, deutsch, ruhig und sonor – professioneller Sprecher"),
    N_("Weiblich, deutsch, warm und klar – ruhige Hörbuch-Erzählerin"),
    N_("Männlich, britisches Englisch, ruhig und sonor – professioneller Sprecher"),
    N_("Weiblich, amerikanisches Englisch, warm und klar – Hörbuch-Erzählerin"),
)


def _clone_voices_from(dirpath: Path, source: str) -> list[Voice]:
    voices = []
    if not dirpath.exists():
        return voices
    for d in sorted(dirpath.iterdir()):
        meta = d / "voice.json"
        if not meta.is_file():
            continue
        try:
            info = json.loads(meta.read_text(encoding="utf-8"))
            ref = d / info.get("ref_audio", "ref.wav")
            if not ref.is_file():
                continue
            desc = info.get("description", "")
            voices.append(
                Voice(
                    id=f"qwen3/clone/{source}/{d.name}",
                    engine="qwen3",
                    name=info.get("name", d.name),
                    lang=info.get("lang", "de"),
                    description=tr(desc) if source == "preset" and desc and isinstance(desc, str) else desc,
                    model="qwen3-base-1.7b",
                    spec={
                        "type": "clone",
                        "key": f"{source}/{d.name}",
                        "ref_audio": str(ref),
                        "ref_text": info.get("ref_text", ""),
                        "x_vector_only": bool(info.get("x_vector_only", False)),
                    },
                    source=source,
                )
            )
        except Exception:
            log.exception("Stimme %s konnte nicht gelesen werden", d)
    return voices


def all_voices() -> list[Voice]:
    voices: list[Voice] = []
    voices += _clone_voices_from(paths.bundled_voices_dir(), "preset")
    voices += _clone_voices_from(paths.voices_dir(), "user")
    for name, lang, desc in QWEN_SPEAKERS:
        voices.append(
            Voice(
                id=f"qwen3/speaker/{name}",
                engine="qwen3",
                name=name.replace("_", " "),
                lang=lang,
                description=desc,
                model="qwen3-custom-1.7b",
                spec={"type": "speaker", "speaker": name},
            )
        )
    for vid, name, desc in LIBRA_VOICES:
        voices.append(Voice(id=f"libra/{vid}", engine="libra", name=name, lang=ALL_LANGUAGES, description=desc, model="libra-tts",
                            spec={"type": "libra", "voice": vid}))
    for m in MODELS:
        if m.engine == "piper":
            voices.append(
                Voice(
                    id=f"piper/{m.id}",
                    engine="piper",
                    name=m.voice_name,
                    lang=m.voice_lang,
                    description=m.voice_desc,
                    model=m.id,
                    spec={"type": "piper", "model": str(model_file_path(m))},
                )
            )
    return voices


def voices_for(engine: str, lang: str, installed_only: bool = True) -> list[Voice]:
    """Stimmen für eine Sprache, passende Muttersprache zuerst.

    Zu Qwen3-TTS kommen die Stimmen von Libra-TTS dazu; Sprachen, die die gewählte Engine nicht
    kennt, liest immer Libra-TTS.
    """
    main = engine_for(engine, lang)
    engines = (main, FALLBACK_ENGINE) if main == "qwen3" else (main,)
    vs = [v for v in all_voices() if v.engine in engines]
    if installed_only:
        vs = [v for v in vs if (mm := model_by_id(v.model)) is not None and is_installed(mm)]
    if main == "piper":
        vs = [v for v in vs if v.lang == lang]
    order = {"user": 0, "preset": 1, "builtin": 2}
    libra = {v[0]: i for i, v in enumerate(LIBRA_VOICES)}
    vs.sort(key=lambda v: (not v.native(lang), engines.index(v.engine), v.lang not in ("de", "en"), order.get(v.source, 3),
                           libra.get(v.spec.get("voice"), 0), v.name))
    return vs


def voice_by_id(vid: str) -> Voice | None:
    return next((v for v in all_voices() if v.id == vid), None)


def default_voice(engine: str, lang: str) -> Voice | None:
    vs = voices_for(engine, lang)
    native = [v for v in vs if v.native(lang)]
    return (native or vs or [None])[0]


def voice_for(engine: str, lang: str, voice_id: str = "") -> Voice | None:
    """Gewählte Stimme, falls sie für Engine und Sprache (noch) zur Verfügung steht, sonst die Standardstimme."""
    if voice_id:
        v = next((v for v in voices_for(engine, lang) if v.id == voice_id), None)
        if v is not None:
            return v
    return default_voice(engine, lang)


def load_args(engine: str, settings, roles: list[str] | None = None) -> dict:
    """Argumente für den Worker-Befehl „load“."""
    if engine == "qwen3":
        models = {m.role: str(m.local_dir) for m in models_for_engine("qwen3") if is_installed(m)}
        return {"models": models, "device": settings.device, "precision": settings.precision, "preload": roles or ["base"]}
    if engine == "libra":
        return {"model": str(model_by_id("libra-tts").local_dir), "device": settings.device, "precision": settings.precision}
    return {}
