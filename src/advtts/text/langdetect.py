"""Spracherkennung Deutsch/Englisch (offline) auf Dokument-, Absatz- und Satzebene."""
from __future__ import annotations

import logging
import re
import threading
from functools import lru_cache

log = logging.getLogger(__name__)

_lock = threading.Lock()
_detector = None
_detector_failed = False

_WORD = re.compile(r"[A-Za-zÄÖÜäöüß']+")
_DE_WORDS = set(
    "der die das und ist nicht ein eine einen einem einer zu mit von auf für sich dem den des im auch wird werden "
    "sind war wurde wie als aber oder wenn noch nach bei aus um über nur so kann können ich wir sie er es dass "
    "diese dieser dieses durch hat haben sein zum zur vom am mehr schon sehr ihr ihre unsere man".split()
)
_EN_WORDS = set(
    "the and is of to in that it with for as was on are be this by at from or an have has not but which they "
    "you we he she his her their there been were would will can could should what when who all if so than into "
    "about these those its our more also only".split()
)


def _get_detector():
    """py3langid (BSD, ~3 MB Modell), beschränkt auf Deutsch und Englisch."""
    global _detector, _detector_failed
    if _detector is not None or _detector_failed:
        return _detector
    with _lock:
        if _detector is None and not _detector_failed:
            try:
                from py3langid.langid import MODEL_FILE, LanguageIdentifier

                det = LanguageIdentifier.from_model_file(MODEL_FILE, norm_probs=True)
                det.set_languages(["de", "en"])
                _detector = det
            except Exception:
                log.warning("py3langid nicht verfügbar – einfache Wortlisten-Erkennung wird verwendet", exc_info=True)
                _detector_failed = True
    return _detector


def _stopword_scores(text: str) -> tuple[float, float]:
    words = [w.lower() for w in _WORD.findall(text)]
    if not words:
        return 0.0, 0.0
    de = sum(1 for w in words if w in _DE_WORDS)
    en = sum(1 for w in words if w in _EN_WORDS)
    umlaut = len(re.findall(r"[äöüÄÖÜß]", text))
    de += umlaut * 0.5
    return de / len(words), en / len(words)


@lru_cache(maxsize=4096)
def detect_with_confidence(text: str) -> tuple[str, float]:
    """Liefert ('de'|'en', Konfidenz 0..1)."""
    text = text.strip()
    if not text:
        return "de", 0.0
    det = _get_detector()
    if det is not None:
        try:
            lang, prob = det.classify(text)
            return ("en" if lang == "en" else "de"), float(prob)
        except Exception:
            log.debug("Spracherkennung fehlgeschlagen", exc_info=True)
    de, en = _stopword_scores(text)
    if de == en:
        return "de", 0.5
    total = de + en
    return ("de", de / total) if de > en else ("en", en / total)


def detect_document_language(text: str) -> str:
    sample = text[:20000]
    lang, conf = detect_with_confidence(sample)
    return lang


def assign_languages(sentences_by_paragraph: list[list[str]], default: str) -> list[list[str]]:
    """Weist jedem Satz eine Sprache zu, mit Glättung über Absätze.

    Kurze oder unsichere Sätze (Namen, Zahlen, Einzelwörter) übernehmen die
    Sprache des Absatzes bzw. des Dokuments.
    """
    result: list[list[str]] = []
    for sentences in sentences_by_paragraph:
        para_text = " ".join(sentences)
        para_lang = default
        if len(para_text) >= 30:
            lang, conf = detect_with_confidence(para_text[:3000])
            if conf >= 0.7:
                para_lang = lang
        langs = []
        for s in sentences:
            lang = para_lang
            if len(s) >= 20 and len(sentences) > 1:
                l2, conf = detect_with_confidence(s)
                de_sw, en_sw = _stopword_scores(s)
                sw = "de" if de_sw > en_sw else ("en" if en_sw > de_sw else None)
                agrees = sw is None or sw == l2
                if l2 != para_lang and agrees and conf >= (0.9 if len(s) >= 40 else 0.97):
                    lang = l2
            langs.append(lang)
        # Glättung: einzelne kurze Ausreißer zwischen zwei gleichen Nachbarn angleichen
        for i in range(1, len(langs) - 1):
            if langs[i - 1] == langs[i + 1] != langs[i] and len(sentences[i]) < 40:
                langs[i] = langs[i - 1]
        result.append(langs)
    return result
