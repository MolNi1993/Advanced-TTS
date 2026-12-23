"""Spracherkennung (offline) auf Dokument-, Absatz- und Satzebene für alle elf Vorlesesprachen.

Sprachen mit eigener Schrift werden an der Schrift erkannt (Russisch, Chinesisch, Hindi, Bengalisch,
Arabisch/Urdu), die fünf lateinisch geschriebenen mit py3langid und Listen häufiger Wörter.
"""
from __future__ import annotations

import logging
import re
import threading
from functools import lru_cache

log = logging.getLogger(__name__)

LATIN = ("de", "en", "fr", "es", "pt")

_lock = threading.Lock()
_detector = None
_detector_failed = False

_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_STOPWORDS: dict[str, set[str]] = {
    "de": set(
        "der die das und ist nicht ein eine einen einem einer zu mit von auf für sich dem den des im auch wird werden "
        "sind war wurde wie als aber oder wenn noch nach bei aus um über nur so kann können ich wir sie er es dass "
        "diese dieser dieses durch hat haben sein zum zur vom am mehr schon sehr ihr ihre unsere man".split()
    ),
    "en": set(
        "the and is of to in that it with for as was on are be this by at from or an have has not but which they "
        "you we he she his her their there been were would will can could should what when who all if so than into "
        "about these those its our more also only".split()
    ),
    "fr": set(
        "le la les un une des du de et est que qui dans pour pas sur avec par ce cette ces il elle ils elles nous vous "
        "je on au aux ne se son sa ses leur leurs mais ou où plus sont été être avait était ont comme tout très même "
        "sans si aussi fait entre après".split()
    ),
    "es": set(
        "el la los las un una unos unas de del y es que en para por con no se su sus lo le les al como más pero este "
        "esta estos estas ese esa fue son está están ha han había era muy también sin sobre entre cuando ya porque "
        "hasta desde donde todo hay ser".split()
    ),
    "pt": set(
        "o a os as um uma uns umas de do da dos das e é que em no na nos nas para por com não se seu sua seus suas ao "
        "à aos às mais mas como foi são está estão ele ela eles elas eu nós muito também sem sobre entre quando já "
        "porque até isso este esta esse essa ser ter tem pelo pela".split()
    ),
}
# Buchstaben, die unter den fünf Sprachen (fast) nur in einer vorkommen
_SPECIAL = {"de": re.compile(r"[äöüß]", re.I), "es": re.compile(r"[ñ¿¡]", re.I), "pt": re.compile(r"[ãõ]", re.I),
            "fr": re.compile(r"[èùœëîûÿ]|\b[ldjnmtsc]['’]|\bqu['’]", re.I)}

_SCRIPTS = {
    "latin": re.compile(r"[A-Za-zÀ-ÖØ-öø-ɏ]"),
    "cyrillic": re.compile(r"[\u0400-\u052f]"),
    "han": re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"),
    "devanagari": re.compile(r"[\u0904-\u0939\u0958-\u0961]"),
    "bengali": re.compile(r"[\u0985-\u09b9\u09ce\u09dc-\u09e1]"),
    "arabic": re.compile(r"[\u0620-\u064a\u066e-\u06d3\u06fa-\u06ff\ufb50-\ufdff\ufe70-\ufefc]"),
}
_SCRIPT_LANG = {"cyrillic": "ru", "han": "zh", "devanagari": "hi", "bengali": "bn"}
_WEIGHT = {"han": 3.0}  # ein chinesisches Zeichen steht etwa für eine Silbe bzw. ein halbes Wort
# Buchstaben, die nur im Urdu bzw. nur im Arabischen üblich sind
_URDU = re.compile(r"[ٹڈڑںےۓہۂۃھگچپژکی]")
_ARABIC = re.compile(r"[ةيكىإ]")


def _get_detector():
    """py3langid (BSD, ~3 MB Modell), beschränkt auf die lateinisch geschriebenen Sprachen."""
    global _detector, _detector_failed
    if _detector is not None or _detector_failed:
        return _detector
    with _lock:
        if _detector is None and not _detector_failed:
            try:
                from py3langid.langid import MODEL_FILE, LanguageIdentifier

                det = LanguageIdentifier.from_model_file(MODEL_FILE, norm_probs=True)
                det.set_languages(list(LATIN))
                _detector = det
            except Exception:
                log.warning("py3langid nicht verfügbar – einfache Wortlisten-Erkennung wird verwendet", exc_info=True)
                _detector_failed = True
    return _detector


def _stopword_scores(text: str) -> dict[str, float]:
    words = [w.lower() for w in _WORD.findall(text)]
    if not words:
        return dict.fromkeys(LATIN, 0.0)
    out = {}
    for lg in LATIN:
        n = sum(1.0 for w in words if w in _STOPWORDS[lg])
        if lg in _SPECIAL:
            n += 0.5 * len(_SPECIAL[lg].findall(text))
        out[lg] = n / len(words)
    return out


def _best_stopword(text: str) -> str | None:
    """Sprache mit den meisten häufigen Wörtern, None ohne eindeutiges Ergebnis."""
    s = _stopword_scores(text)
    order = sorted(s, key=s.get, reverse=True)
    return order[0] if s[order[0]] > s[order[1]] else None


def script_counts(text: str) -> dict[str, float]:
    return {k: len(rx.findall(text)) * _WEIGHT.get(k, 1.0) for k, rx in _SCRIPTS.items()}


def _arabic_or_urdu(text: str) -> tuple[str, float]:
    u, a = len(_URDU.findall(text)), len(_ARABIC.findall(text))
    if u == a:
        return "ar", 0.5
    return ("ur" if u > a else "ar"), max(u, a) / (u + a)


@lru_cache(maxsize=4096)
def detect_with_confidence(text: str, fallback: str = "de") -> tuple[str, float]:
    """Liefert (Sprachcode, Konfidenz 0..1); ohne Buchstaben den Vorgabewert mit Konfidenz 0."""
    text = text.strip()
    counts = script_counts(text)
    total = sum(counts.values())
    if not total:
        return fallback, 0.0
    script = max(counts, key=counts.get)
    share = counts[script] / total
    if script in _SCRIPT_LANG:
        return _SCRIPT_LANG[script], share
    if script == "arabic":
        lang, conf = _arabic_or_urdu(text)
        return lang, share * conf
    latin = text if share > 0.95 else " ".join(w for w in _WORD.findall(text) if _SCRIPTS["latin"].search(w))
    det = _get_detector()
    if det is not None:
        try:
            lang, prob = det.classify(latin)
            if lang in LATIN:
                return lang, float(prob) * share
        except Exception:
            log.debug("Spracherkennung fehlgeschlagen", exc_info=True)
    s = _stopword_scores(latin)
    best = max(s, key=s.get)
    if s[best] == 0:
        return (fallback if fallback in LATIN else "en"), 0.0
    return best, share * s[best] / sum(s.values())


def detect_document_language(text: str, fallback: str = "de") -> str:
    """Hauptsprache des Dokuments (Anfang, Mitte und Ende werden geprüft)."""
    if len(text) > 20000:
        m = len(text) // 2
        text = text[:10000] + "\n" + text[m:m + 5000] + "\n" + text[-5000:]
    return detect_with_confidence(text, fallback)[0]


def _is_latin(lang: str) -> bool:
    return lang in LATIN


def assign_languages(sentences_by_paragraph: list[list[str]], default: str, headings: list[bool] | None = None) -> list[list[str]]:
    """Weist jedem Satz eine Sprache zu, mit Glättung über Absätze.

    Kurze oder unsichere Sätze (Namen, Zahlen, Einzelwörter) übernehmen die
    Sprache des Absatzes bzw. des Dokuments. Ein Satz in einer anderen Schrift
    wechselt immer die Sprache, denn die Stimme könnte ihn sonst nicht lesen.
    headings: welche Absätze Überschriften sind (kurze richten sich nach dem folgenden Text).
    """
    result: list[list[str]] = []
    for sentences in sentences_by_paragraph:
        para_text = " ".join(sentences)
        para_lang = default
        lang, conf = detect_with_confidence(para_text[:3000], default)
        if conf > 0 and (_is_latin(lang) != _is_latin(default) or (not _is_latin(lang) and lang != default)):
            para_lang = lang if not _is_latin(lang) or conf >= 0.5 else "en"  # andere Schrift als das Dokument
        elif len(para_text) >= 30 and conf >= 0.7:
            para_lang = lang
        langs = []
        for s in sentences:
            lang = para_lang
            if len(sentences) > 1:
                l2, conf = detect_with_confidence(s, para_lang)
                if l2 != para_lang and conf > 0:
                    if not _is_latin(l2):
                        # Arabisch/Urdu nur bei eindeutigen Buchstaben unterscheiden
                        if {l2, para_lang} != {"ar", "ur"} or conf >= 0.75:
                            lang = l2
                    elif not _is_latin(para_lang):
                        lang = l2 if conf >= 0.5 else "en"
                    elif len(s) >= 20:
                        agrees = _best_stopword(s) in (None, l2)
                        if agrees and conf >= (0.9 if len(s) >= 40 else 0.97):
                            lang = l2
            langs.append(lang)
        # Glättung: einzelne kurze Ausreißer zwischen zwei gleichen Nachbarn angleichen (gleiche Schrift)
        for i in range(1, len(langs) - 1):
            a, b = langs[i - 1], langs[i]
            if a == langs[i + 1] != b and len(sentences[i]) < 40 and _is_latin(a) and _is_latin(b):
                langs[i] = a
        result.append(langs)
    for i in range(len(result) - 2, -1, -1):
        if headings and headings[i] and result[i + 1] and all(_is_latin(x) for x in result[i] + result[i + 1][:1]):
            text = " ".join(sentences_by_paragraph[i])
            if len(text) < 30 and _best_stopword(text) is None:
                result[i] = [result[i + 1][0]] * len(result[i])
    return result
