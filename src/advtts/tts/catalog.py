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

    @property
    def local_dir(self) -> Path:
        return paths.models_dir() / self.id


ENGINES: dict[str, EngineDef] = {
    "qwen3": EngineDef(
        "qwen3",
        tr("Qwen3-TTS 1.7B (Standard, höchste Qualität, GPU)"),
        tr(
            "KI-Sprachsynthese von Alibaba Qwen (Apache-2.0). Sehr natürliche deutsche und englische Aussprache, "
            "läuft lokal auf der NVIDIA-GPU."
        ),
        gpu=True,
        default=True,
        supports_cloning=True,
        tunables=("expressiveness",),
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


def model_by_id(mid: str) -> ModelDef | None:
    return next((m for m in MODELS if m.id == mid), None)


def models_for_engine(engine: str) -> list[ModelDef]:
    return [m for m in MODELS if m.engine == engine]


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
    """Für Piper: Pfad der .onnx-Datei; für Qwen: Modellordner."""
    if m.files:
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
        lang = {"de": tr("Deutsch"), "en": tr("Englisch")}.get(self.lang, self.lang)
        return f"{self.name} ({lang})"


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
    """Stimmen einer Engine, passende Muttersprache zuerst."""
    vs = [v for v in all_voices() if v.engine == engine]
    if installed_only:
        vs = [v for v in vs if (mm := model_by_id(v.model)) is not None and is_installed(mm)]
    if engine == "piper":
        vs = [v for v in vs if v.lang == lang]
    order = {"user": 0, "preset": 1, "builtin": 2}
    vs.sort(key=lambda v: (v.lang != lang, v.lang not in ("de", "en"), order.get(v.source, 3), v.name))
    return vs


def voice_by_id(vid: str) -> Voice | None:
    return next((v for v in all_voices() if v.id == vid), None)


def default_voice(engine: str, lang: str) -> Voice | None:
    vs = voices_for(engine, lang)
    native = [v for v in vs if v.lang == lang]
    return (native or vs or [None])[0]
