"""Datenmodell der Warteschlange."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from pathlib import Path

from ..i18n import N_

_ids = itertools.count(1)

# Status – der deutsche Text ist zugleich die Kennung; angezeigt wird immer tr(status)
WAITING = N_("Wartend")
EXTRACTING = N_("Text wird extrahiert")
OCR = N_("OCR")
PREPARING = N_("Text wird vorbereitet")
LOADING = N_("Modell wird geladen")
SYNTH = N_("Sprachsynthese")
ENCODING = N_("MP3 wird erstellt")
DONE = N_("Fertig")
ERROR = N_("Fehler")
CANCELLED = N_("Abgebrochen")
SKIPPED = N_("Übersprungen")
PAUSED = N_("Pausiert")

FINAL_STATES = {DONE, ERROR, CANCELLED, SKIPPED}


@dataclass
class JobItem:
    source: Path | None
    display_name: str
    fmt: str
    text_override: str | None = None  # bearbeiteter Text aus der Vorschau oder direkte Eingabe
    output_name: str | None = None  # gewünschter Dateiname (ohne .mp3), v. a. bei direkter Eingabe
    id: int = field(default_factory=lambda: next(_ids))
    status: str = WAITING
    lang: str = ""
    chunks_total: int = 0
    chunks_done: int = 0
    chars_total: int = 0
    est_audio_seconds: float = 0.0
    audio_seconds: float = 0.0
    error: str = ""
    warnings: list[str] = field(default_factory=list)
    outputs: list[Path] = field(default_factory=list)
    started: float = 0.0
    finished: float = 0.0
    extracted_text: str | None = None  # Cache für die Vorschau
    remote: bool = False  # von einem gekoppelten Gerät gesendet (Quelldatei liegt im Eingangsordner)

    @property
    def fraction(self) -> float:
        if self.status in FINAL_STATES and self.status != CANCELLED:
            return 1.0
        if self.chunks_total <= 0:
            return 0.0
        # Synthese ~95 %, MP3-Erstellung ~5 %
        f = 0.95 * self.chunks_done / self.chunks_total
        if self.status == ENCODING:
            f = 0.97
        return min(1.0, f)

    def reset(self) -> None:
        self.status = WAITING
        self.chunks_done = 0
        self.chunks_total = 0
        self.error = ""
        self.warnings = []
        self.outputs = []
        self.audio_seconds = 0.0
        self.started = self.finished = 0.0
