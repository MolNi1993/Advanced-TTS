"""Optionale Textbereinigung vor der Sprachsynthese.

Arbeitet auf dem strukturierten Klartext (Absätze durch Leerzeilen getrennt,
Überschriften mit #). Absätze und Überschriften bleiben erhalten.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .model import HEADING_RE


@dataclass
class CleanupOptions:
    whitespace: bool = True
    blank_lines: bool = True
    hyphenation: bool = True
    join_lines: bool = True
    unicode: bool = True

    @classmethod
    def from_settings(cls, s) -> "CleanupOptions":
        if not s.cleanup_enabled:
            return cls(False, False, False, False, False)
        return cls(s.cleanup_whitespace, s.cleanup_blank_lines, s.cleanup_hyphenation, s.cleanup_join_lines, s.cleanup_unicode)


_LIGATURES = {
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
    "ﬅ": "st",
    "ﬆ": "st",
}
_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)  # inkl. weiches Trennzeichen
_SPACES = re.compile(r"[ \t  -   　]+")
_BULLET = re.compile(r"^\s*([•●▪■◦○‣∙·\-–—*]|\(?[0-9]{1,3}[.)]|\(?[a-zA-Z][.)])\s+")
_END_PUNCT = ("." , "!", "?", ":", ";", "…", "\"", "“", "”", "»", "«", ")")


def normalize_unicode(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    for k, v in _LIGATURES.items():
        text = text.replace(k, v)
    text = text.translate(_ZERO_WIDTH)
    # typografische Sonderzeichen vereinheitlichen
    text = (
        text.replace(" ", "\n")
        .replace(" ", "\n\n")
        .replace("‐", "-")
        .replace("‑", "-")
        .replace("−", "-")
        .replace("⁄", "/")
        .replace("∕", "/")
        .replace("￼", "")
        .replace("�", "")
    )
    # Steuerzeichen außer Zeilenumbruch/Tab entfernen
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch) != "Cc")
    return text


def _fix_hyphenation(para: str) -> str:
    # „Verarbei-\ntung“ -> „Verarbeitung“; „E-\nMail“ -> „E-Mail“
    para = re.sub(r"(\w)-\n[ \t]*([a-zäöüß])", r"\1\2", para)
    para = re.sub(r"(\w)-\n[ \t]*([A-ZÄÖÜ0-9])", r"\1-\2", para)
    return para


def _join_lines(para: str) -> str:
    lines = para.split("\n")
    if len(lines) <= 1:
        return para
    out = [lines[0]]
    for ln in lines[1:]:
        prev = out[-1].rstrip()
        cur = ln.strip()
        if not cur:
            continue
        starts_lower = cur[:1].islower()
        is_item = bool(_BULLET.match(cur))
        if not is_item and prev and not prev.endswith(_END_PUNCT) and (starts_lower or len(prev) >= 25):
            out[-1] = prev + " " + cur
        else:
            out.append(cur)
    return "\n".join(out)


def clean_text(text: str, opt: CleanupOptions) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if opt.unicode:
        text = normalize_unicode(text)
    if opt.whitespace:
        text = "\n".join(_SPACES.sub(" ", ln).strip() for ln in text.split("\n"))
    # in Absätze zerlegen (Überschriften bleiben eigene Absätze)
    paras = re.split(r"\n[ \t]*\n", text)
    out = []
    for p in paras:
        if not p.strip():
            if not opt.blank_lines:
                out.append("")
            continue
        if HEADING_RE.match(p.strip()) and "\n" not in p.strip():
            out.append(p.strip())
            continue
        if opt.hyphenation:
            p = _fix_hyphenation(p)
        if opt.join_lines:
            p = _join_lines(p)
        out.append(p.strip("\n"))
    sep = "\n\n"
    result = sep.join(out)
    if opt.blank_lines:
        result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip() + "\n"
