"""Gemeinsames Dokumentmodell für alle Importer.

Der extrahierte Text wird als leicht strukturierter Klartext weitergereicht:
- Absätze werden durch Leerzeilen getrennt,
- Zeilen, die mit "# " (bzw. "## ", "### ") beginnen, sind Überschriften,
- einzelne Zeilenumbrüche innerhalb eines Blocks (Listen, Tabellenzeilen)
  bleiben erhalten und gelten als Satzgrenze.
Dadurch bleibt die Struktur auch nach manueller Bearbeitung in der Vorschau
erhalten (Pausen nach Überschriften, Aufteilung nach Überschriften).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


class ExtractionError(Exception):
    """Fehler beim Import mit verständlicher Meldung für die Oberfläche."""

    def __init__(self, user_message: str, detail: str = ""):
        super().__init__(user_message)
        self.user_message = user_message
        self.detail = detail or user_message


@dataclass
class Block:
    kind: str  # heading | paragraph
    text: str
    level: int = 0

    def markup(self) -> str:
        if self.kind == "heading":
            return "#" * max(1, min(6, self.level or 1)) + " " + self.text.replace("\n", " ")
        return self.text


@dataclass
class ExtractedDocument:
    source: Path | None
    fmt: str
    blocks: list[Block] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ocr_pages: int = 0
    steps: list[str] = field(default_factory=list)

    def add_heading(self, text: str, level: int = 1) -> None:
        text = " ".join(text.split())
        if text:
            self.blocks.append(Block("heading", text, level))

    def add_paragraph(self, text: str) -> None:
        text = text.strip("\n")
        if text.strip():
            self.blocks.append(Block("paragraph", text))

    def to_text(self) -> str:
        return "\n\n".join(b.markup() for b in self.blocks if b.text.strip())


def parse_structured_text(text: str) -> list[Block]:
    """Wandelt (ggf. bearbeiteten) Klartext mit #-Überschriften in Blöcke um."""
    blocks: list[Block] = []
    para: list[str] = []

    def flush():
        if para:
            t = "\n".join(para).strip("\n")
            if t.strip():
                blocks.append(Block("paragraph", t))
            para.clear()

    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.rstrip()
        m = HEADING_RE.match(line)
        if m:
            flush()
            blocks.append(Block("heading", m.group(2).strip(), len(m.group(1))))
        elif not line.strip():
            flush()
        else:
            para.append(line)
    flush()
    return blocks
