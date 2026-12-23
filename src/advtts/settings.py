"""Dauerhafte Einstellungen (JSON unter Datenordner\\settings.json)."""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import EDITION, paths

log = logging.getLogger(__name__)


@dataclass
class Settings:
    # Sprache & Stimme
    language: str = "auto"  # auto oder Sprachcode (siehe langs.CODES)
    engine: str = "qwen3"  # Engine-ID (siehe tts.catalog)
    voices: dict = field(default_factory=dict)  # Sprachcode → Stimmen-ID; ohne Eintrag gilt die Standardstimme
    speed: float = 1.0  # 0.7 … 1.5
    # Ausgabe
    output_dir: str = ""
    output_next_to_source: bool = False
    bitrate_kbps: int = 192
    mp3_quality: str = "high"  # standard | high | best (LAME-Algorithmusqualität)
    loudness_normalize: bool = False
    on_existing: str = "number"  # overwrite | number | skip
    split_mode: str = "none"  # none | headings | minutes | chars
    split_minutes: int = 30
    split_chars: int = 50000
    # Import
    recursive: bool = True
    ocr_enabled: bool = True
    ocr_languages: str = "auto"  # auto oder Tesseract-Kürzel, z. B. deu+eng
    cleanup_enabled: bool = True
    cleanup_whitespace: bool = True
    cleanup_blank_lines: bool = True
    cleanup_hyphenation: bool = True
    cleanup_join_lines: bool = True
    cleanup_unicode: bool = True
    read_headers_footers: bool = False
    # Pausen (ms)
    pause_sentence_ms: int = 350
    pause_paragraph_ms: int = 750
    pause_heading_ms: int = 1100
    # Oberfläche
    ui_language: str = EDITION["default_language"]  # Sprache der Benutzeroberfläche (siehe i18n.UI_LANGUAGES)
    theme: str = "system"  # system | light | dark
    tray_on_close: bool = False
    show_tray_icon: bool = True
    notify_when_done: bool = True
    window_geometry: str = ""
    # Fernzugriff (Android-App) – standardmäßig aus
    remote_enabled: bool = False
    remote_lan: bool = True  # Zugriff aus dem Heimnetz
    remote_tailscale: bool = True  # Zugriff von unterwegs über Tailscale
    remote_port: int = 47815
    remote_keep_awake: bool = False  # Energiesparmodus verhindern, solange der Fernzugriff läuft
    # Technik
    device: str = "auto"  # auto | cuda | cpu
    precision: str = "auto"  # auto | bf16 | fp16 | fp32
    batch_size: int = 4
    max_chunk_chars: int = 300
    use_lexicon: bool = True
    libreoffice_path: str = ""
    tesseract_path: str = ""
    last_input_dir: str = ""
    first_run_done: bool = False
    extra: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or paths.settings_file()
        s = cls()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                names = {f.name for f in fields(cls)}
                for k, v in data.items():
                    if k in names:
                        setattr(s, k, v)
                if "voices" not in data:  # bis Version 3 gab es nur je eine Stimme für Deutsch und Englisch
                    s.voices = {lg: data[f"voice_{lg}"] for lg in ("de", "en") if data.get(f"voice_{lg}")}
            except Exception:
                log.exception("Einstellungen konnten nicht gelesen werden – Standardwerte werden verwendet")
        s._sanitize()
        return s

    def _sanitize(self) -> None:
        from .langs import CODES as TTS_LANGUAGES

        if self.language not in ("auto", *TTS_LANGUAGES):
            self.language = "auto"
        if not isinstance(self.voices, dict):
            self.voices = {}
        self.voices = {lg: v for lg, v in self.voices.items() if lg in TTS_LANGUAGES and isinstance(v, str)}
        if self.ocr_languages == "deu+eng":  # frühere Vorgabe; jetzt richtet sich die Texterkennung nach der Schrift
            self.ocr_languages = "auto"
        if self.bitrate_kbps not in (128, 160, 192, 224, 256, 320):
            self.bitrate_kbps = 192
        if self.on_existing not in ("overwrite", "number", "skip"):
            self.on_existing = "number"
        if self.split_mode not in ("none", "headings", "minutes", "chars"):
            self.split_mode = "none"
        if self.theme not in ("system", "light", "dark"):
            self.theme = "system"
        from .i18n import CODES

        if self.ui_language not in CODES:
            self.ui_language = EDITION["default_language"]
        try:
            self.speed = min(1.5, max(0.7, float(self.speed)))
        except (TypeError, ValueError):
            self.speed = 1.0
        try:
            self.remote_port = int(self.remote_port)
        except (TypeError, ValueError):
            self.remote_port = 0
        if not 1024 <= self.remote_port <= 65535:
            self.remote_port = 47815
        self.batch_size = max(1, min(16, int(self.batch_size or 1)))
        self.max_chunk_chars = max(120, min(600, int(self.max_chunk_chars or 300)))

    def save(self, path: Path | None = None) -> None:
        path = path or paths.settings_file()
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
        except Exception:
            log.exception("Einstellungen konnten nicht gespeichert werden")
