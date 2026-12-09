"""Benutzerdefiniertes Aussprachewörterbuch mit getrennten Regeln für DE und EN."""
from __future__ import annotations

import json
import logging
import re
import threading
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .. import paths

log = logging.getLogger(__name__)


@dataclass
class LexiconEntry:
    original: str
    replacement: str
    lang: str = "both"  # de | en | both
    case_sensitive: bool = True
    whole_word: bool = True
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])


class Lexicon:
    def __init__(self, path: Path | None = None):
        self.path = path or paths.lexicon_file()
        self.entries: list[LexiconEntry] = []
        self._lock = threading.Lock()
        self._compiled: dict[str, list[tuple[re.Pattern, str]]] = {}
        self.load()

    def load(self) -> None:
        self.entries = []
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for d in data.get("entries", []):
                    self.entries.append(LexiconEntry(**{k: v for k, v in d.items() if k in LexiconEntry.__dataclass_fields__}))
            except Exception:
                log.exception("Aussprachewörterbuch konnte nicht gelesen werden")
        else:
            # Beispiel-Eintrag aus der Spezifikation
            self.entries = [LexiconEntry("ADV", "A De Fau", "de")]
            self.save()
        self._compiled.clear()

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "entries": [asdict(e) for e in self.entries]}, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)
        self._compiled.clear()

    def set_entries(self, entries: list[LexiconEntry]) -> None:
        with self._lock:
            self.entries = list(entries)
            self.save()

    def _rules(self, lang: str) -> list[tuple[re.Pattern, str]]:
        with self._lock:
            if lang not in self._compiled:
                rules = []
                # längere Einträge zuerst, damit „ADV-Team“ vor „ADV“ greift
                for e in sorted(self.entries, key=lambda e: len(e.original), reverse=True):
                    if not e.enabled or not e.original.strip():
                        continue
                    if e.lang not in ("both", lang):
                        continue
                    pat = re.escape(e.original)
                    if e.whole_word:
                        pat = rf"(?<![\w]){pat}(?![\w])"
                    flags = 0 if e.case_sensitive else re.IGNORECASE
                    try:
                        rules.append((re.compile(pat, flags), e.replacement))
                    except re.error:
                        log.warning("Ungültiger Wörterbucheintrag: %r", e.original)
                self._compiled[lang] = rules
            return self._compiled[lang]

    def apply(self, text: str, lang: str) -> str:
        for rx, rep in self._rules(lang):
            text = rx.sub(lambda _m, r=rep: r, text)
        return text
