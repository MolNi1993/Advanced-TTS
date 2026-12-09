"""Satzzerlegung und intelligentes Chunking für die Sprachsynthese.

Reihenfolge der Trennstellen:
1. Absatz, 2. Satzgrenze, 3. geeignete Satzzeichen (; : , –),
4. erst als letzte Möglichkeit an einem Leerzeichen nach maximaler Länge.
Es wird nie mitten in einem Wort getrennt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .langdetect import assign_languages, detect_document_language
from .lexicon import Lexicon
from .model import Block
from .normalize import normalize

# Abkürzungen, nach denen ein Punkt kein Satzende ist
_ABBR = {
    "z", "b", "bzw", "usw", "etc", "ca", "dr", "prof", "nr", "hr", "fr", "str", "abs", "art", "kap", "abb", "tab",
    "s", "vgl", "ggf", "evtl", "inkl", "exkl", "bspw", "sog", "mind", "gem", "lt", "zzgl", "mio", "mrd", "tsd",
    "std", "min", "sek", "max", "jh", "jhd", "tel", "d", "h", "u", "a", "o", "i", "v", "n", "chr", "e", "g", "ie",
    "mr", "mrs", "ms", "st", "jr", "sr", "vs", "no", "fig", "pp", "p", "inc", "ltd", "corp", "co", "dept", "approx",
    "jan", "feb", "mär", "apr", "jun", "jul", "aug", "sep", "sept", "okt", "oct", "nov", "dez", "dec", "ff", "evtl",
}

_SENT_END = re.compile(r"([.!?…]+[\"'»«“”’)\]]*)(\s+)")


def split_sentences(text: str) -> list[str]:
    """Zerlegt einen Absatz in Sätze; Zeilenumbrüche gelten als Satzgrenze."""
    sentences: list[str] = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        start = 0
        for m in _SENT_END.finditer(line):
            end = m.end(1)
            before = line[start:m.start(1)]
            word = re.findall(r"(\w+)$", before)
            nxt = line[m.end():m.end() + 1]
            punct = m.group(1)
            if punct.startswith(".") and len(punct.rstrip("\"'»«“”’)]")) == 1:
                w = word[0].lower() if word else ""
                if w in _ABBR or (w.isdigit() and nxt[:1].islower()) or (len(w) == 1 and w.isalpha() and w.isupper() is False):
                    continue
                if w.isdigit() and len(w) <= 2 and nxt[:1].isupper() and _looks_like_ordinal_context(before):
                    continue
                if len(w) == 1 and w.isupper():  # Initiale „A. Merkel“
                    continue
            if nxt and not (nxt.isupper() or nxt.isdigit() or nxt in "\"'„“«»(["):
                continue
            seg = line[start:end].strip()
            if seg:
                sentences.append(seg)
            start = m.end()
        rest = line[start:].strip()
        if rest:
            sentences.append(rest)
    return sentences


def _looks_like_ordinal_context(before: str) -> bool:
    return bool(re.search(r"\b(der|die|das|den|dem|des|am|im|zum|zur|vom|beim|ein|eine|einem|einen|seit|bis)\s+\d+$", before, re.I))


def _split_long(sentence: str, max_chars: int) -> list[str]:
    if len(sentence) <= max_chars:
        return [sentence]
    # an Satzzeichen trennen
    parts = re.split(r"(?<=[;:,–—])\s+", sentence)
    out: list[str] = []
    cur = ""
    for p in parts:
        if len(p) > max_chars:
            if cur:
                out.append(cur)
                cur = ""
            # letzte Möglichkeit: an Leerzeichen
            words = p.split(" ")
            buf = ""
            for w in words:
                if buf and len(buf) + 1 + len(w) > max_chars:
                    out.append(buf)
                    buf = w
                else:
                    buf = f"{buf} {w}" if buf else w
            if buf:
                cur = buf
            continue
        if cur and len(cur) + 1 + len(p) > max_chars:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}" if cur else p
    if cur:
        out.append(cur)
    return out


@dataclass
class Chunk:
    index: int
    text: str  # normalisierter Text für TTS
    source_text: str  # Originaltext (für Prüfung/Fortschritt)
    lang: str
    kind: str  # heading | paragraph
    pause_after_ms: int
    section: int = 0  # für Aufteilung nach Überschriften/Zeichen
    section_title: str = ""

    @property
    def chars(self) -> int:
        return len(self.text)


@dataclass
class ChunkPlan:
    chunks: list[Chunk]
    doc_lang: str
    total_chars: int

    def languages(self) -> set[str]:
        return {c.lang for c in self.chunks}


def build_chunks(
    blocks: list[Block],
    language: str = "auto",
    max_chars: int = 300,
    pause_sentence_ms: int = 350,
    pause_paragraph_ms: int = 750,
    pause_heading_ms: int = 1100,
    lexicon: Lexicon | None = None,
    split_mode: str = "none",
    split_chars: int = 50000,
) -> ChunkPlan:
    all_text = "\n".join(b.text for b in blocks)
    doc_lang = detect_document_language(all_text) if language == "auto" else language

    para_sentences: list[list[str]] = []
    for b in blocks:
        if b.kind == "heading":
            para_sentences.append([" ".join(b.text.split())])
        else:
            para_sentences.append(split_sentences(b.text))

    if language == "auto":
        langs = assign_languages(para_sentences, doc_lang)
    else:
        langs = [[language] * len(s) for s in para_sentences]

    chunks: list[Chunk] = []
    section = 0
    section_title = ""
    chars_in_section = 0
    for bi, (b, sents, sl) in enumerate(zip(blocks, para_sentences, langs)):
        if not sents:
            continue
        if b.kind == "heading":
            if split_mode == "headings" and chunks and b.level <= 2:
                section += 1
            if split_mode == "headings" and b.level <= 2:
                section_title = b.text
        # Sätze gleicher Sprache bis max_chars bündeln
        groups: list[tuple[str, list[str]]] = []
        for s, lg in zip(sents, sl):
            pieces = _split_long(s, max_chars)
            for piece in pieces:
                if groups and groups[-1][0] == lg and len(" ".join(groups[-1][1])) + 1 + len(piece) <= max_chars and b.kind != "heading":
                    groups[-1][1].append(piece)
                else:
                    groups.append((lg, [piece]))
        for gi, (lg, pieces) in enumerate(groups):
            src = " ".join(pieces)
            txt = src
            if lexicon is not None:
                txt = lexicon.apply(txt, lg)
            txt = normalize(txt, lg)
            if b.kind == "heading" and txt and txt[-1] not in ".!?:":
                txt += "."
            if not re.search(r"\w", txt):
                continue
            last_in_block = gi == len(groups) - 1
            if b.kind == "heading":
                pause = pause_heading_ms
            elif last_in_block:
                pause = pause_paragraph_ms
            else:
                pause = pause_sentence_ms
            if split_mode == "chars" and chars_in_section >= split_chars and chunks:
                section += 1
                chars_in_section = 0
            chunks.append(Chunk(len(chunks), txt, src, lg, b.kind, pause, section, section_title))
            chars_in_section += len(src)
    # Pause vor Überschriften: vorherigen Chunk verlängern
    for i in range(1, len(chunks)):
        if chunks[i].kind == "heading":
            chunks[i - 1].pause_after_ms = max(chunks[i - 1].pause_after_ms, pause_heading_ms)
    if chunks:
        chunks[-1].pause_after_ms = 0
    total = sum(len(c.text) for c in chunks)
    return ChunkPlan(chunks, doc_lang, total)
