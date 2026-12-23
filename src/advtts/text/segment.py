"""Satzzerlegung und intelligentes Chunking für die Sprachsynthese.

Reihenfolge der Trennstellen:
1. Absatz, 2. Satzgrenze, 3. geeignete Satzzeichen (; : , –),
4. erst als letzte Möglichkeit an einem Leerzeichen nach maximaler Länge.
Es wird nie mitten in einem Wort getrennt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..langs import CHARS_PER_SECOND
from .langdetect import assign_languages, detect_document_language
from .lexicon import Lexicon
from .model import Block
from .normalize import normalize
from .normalize_more import sentence_end

# Abkürzungen, nach denen ein Punkt kein Satzende ist
_ABBR = {
    "z", "b", "bzw", "usw", "etc", "ca", "dr", "prof", "nr", "hr", "fr", "str", "abs", "art", "kap", "abb", "tab",
    "s", "vgl", "ggf", "evtl", "inkl", "exkl", "bspw", "sog", "mind", "gem", "lt", "zzgl", "mio", "mrd", "tsd",
    "std", "min", "sek", "max", "jh", "jhd", "tel", "d", "h", "u", "a", "o", "i", "v", "n", "chr", "e", "g", "ie",
    "mr", "mrs", "ms", "st", "jr", "sr", "vs", "no", "fig", "pp", "p", "inc", "ltd", "corp", "co", "dept", "approx",
    "jan", "feb", "mär", "apr", "jun", "jul", "aug", "sep", "sept", "okt", "oct", "nov", "dez", "dec", "ff", "evtl",
}

# Abkürzungen der übrigen Sprachen (dort sind z. B. „no“, „a“ und „o“ ganz normale Wörter am Satzende)
_ABBR_MORE = {
    "fr": set("m mm mme mlle dr pr cf ex av apr env art chap p pp tél fig vol éd j c n st ste max min".split()),
    "es": set("sr sra srta dr dra ud uds ej pág págs núm art cap tel aprox máx mín ee uu c d fig vol av n".split()),
    "pt": set("sr sra dr dra ex pág págs núm art cap tel aprox máx mín c d fig vol av n prof eng".split()),
    "ru": set("г гг т д е п к н э им ул руб коп тыс млн млрд см стр рис др пр гл вв напр проф тел обл сек мин".split()),
    "hi": {"डॉ", "प्रो", "श्री", "रु", "सु"},
    "ar": {"د", "أ", "م", "ص", "ج"},
    "bn": {"ড", "ডা", "মো", "মোঃ", "প্রো"},
    "ur": {"ڈاکٹر", "پروفیسر"},
}

# Satzende: . ! ? … ؟ ۔ mit folgendem Leerzeichen; chinesische Satzzeichen und Danda (। ॥) auch ohne
_CLOSE = "\"'»«“”’)\\]」』）》"
_CLOSE_HAN = _CLOSE.replace("“", "").replace("«", "")  # dort öffnet “ die wörtliche Rede
_SENT_END = re.compile(rf"([.!?…؟۔]+[{_CLOSE}]*)(\s+)|((?:[。！？!?]+(?=[^\s\x00-\x7f])|[。！？।॥]+)[{_CLOSE_HAN}]*)(\s*)")
_HAN = re.compile(r"[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]")


def _join(a: str, b: str) -> str:
    """Zwei Textteile verbinden – zwischen chinesischen Zeichen ohne Leerzeichen."""
    if not a or not b:
        return a or b
    return a + b if _HAN.match(a[-1]) and _HAN.match(b[0]) else f"{a} {b}"


def split_sentences(text: str, lang: str = "de") -> list[str]:
    """Zerlegt einen Absatz in Sätze; Zeilenumbrüche gelten als Satzgrenze."""
    abbr = _ABBR_MORE.get(lang, _ABBR if lang in ("de", "en") else set())
    sentences: list[str] = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        start = 0
        for m in _SENT_END.finditer(line):
            punct = m.group(1) or m.group(3)
            end = m.end(1) if m.group(1) else m.end(3)
            before = line[start:m.start()]
            nxt = line[m.end():m.end() + 1]
            if punct.startswith(".") and len(punct.rstrip("\"'»«“”’)]")) == 1:
                word = re.search(r"([^\s.,;:!?()\[\]\"'«»„“”-]+)$", before)
                w0 = word[1] if word else ""
                w = w0.lower()
                if w == "no" and not nxt.isdigit():  # „He said no. Then …“
                    pass
                elif w in abbr or (w.isdigit() and nxt[:1].islower()) or (len(w0) == 1 and w0.islower()):
                    continue
                if w.isdigit() and len(w) <= 2 and nxt[:1].isupper() and _looks_like_ordinal_context(before):
                    continue
                if len(w0) == 1 and w0.isupper():  # Initiale „A. Merkel“
                    continue
            if m.group(1) and nxt and nxt.islower():
                continue
            if m.group(1) and nxt and not (nxt.isalnum() or nxt in "\"'„“«»([¿¡（「『《"):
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
    parts = [p for p in re.split(r"(?<=[;:,–—،؛])\s+|(?<=[，、；：])\s*", sentence) if p]
    out: list[str] = []
    cur = ""
    for p in parts:
        if len(p) > max_chars:
            if cur:
                out.append(cur)
                cur = ""
            # letzte Möglichkeit: an Leerzeichen, im Chinesischen zwischen zwei Zeichen
            buf = ""
            for w in p.split(" "):
                while len(w) > max_chars and _HAN.search(w):
                    if buf:
                        out.append(buf)
                        buf = ""
                    out.append(w[:max_chars])
                    w = w[max_chars:]
                if buf and len(buf) + 1 + len(w) > max_chars:
                    out.append(buf)
                    buf = w
                else:
                    buf = _join(buf, w)
            if buf:
                cur = buf
            continue
        if cur and len(cur) + 1 + len(p) > max_chars:
            out.append(cur)
            cur = p
        else:
            cur = _join(cur, p)
    if cur:
        out.append(cur)
    return out


def chunk_limit(lang: str, max_chars: int) -> int:
    """max_chars gilt für Deutsch; andere Schriften brauchen für dieselbe Sprechdauer weniger Zeichen."""
    return max(40, round(max_chars * min(1.0, CHARS_PER_SECOND.get(lang, 14.0) / CHARS_PER_SECOND["de"])))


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
    fallback_language: str = "de",
) -> ChunkPlan:
    """fallback_language: Sprache für Text ohne Buchstaben (z. B. nur Zahlen)."""
    all_text = "\n".join(b.text for b in blocks)
    doc_lang = detect_document_language(all_text, fallback_language) if language == "auto" else language

    para_sentences: list[list[str]] = []
    for b in blocks:
        if b.kind == "heading":
            para_sentences.append([" ".join(b.text.split())])
        else:
            para_sentences.append(split_sentences(b.text, doc_lang))

    if language == "auto":
        langs = assign_languages(para_sentences, doc_lang, [b.kind == "heading" for b in blocks])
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
            limit = chunk_limit(lg, max_chars)
            for piece in _split_long(s, limit):
                if groups and groups[-1][0] == lg and sum(len(x) + 1 for x in groups[-1][1]) + len(piece) <= limit and b.kind != "heading":
                    groups[-1][1].append(piece)
                else:
                    groups.append((lg, [piece]))
        for gi, (lg, pieces) in enumerate(groups):
            src = ""
            for piece in pieces:
                src = _join(src, piece)
            txt = src
            if lexicon is not None:
                txt = lexicon.apply(txt, lg)
            txt = normalize(txt, lg)
            if b.kind == "heading" and txt and txt[-1] not in ".!?:।॥۔؟。！？：…":
                txt += sentence_end(lg)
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
