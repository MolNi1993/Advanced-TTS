"""Sprachspezifische Textnormalisierung für TTS (Deutsch/Englisch).

Zahlen, Jahreszahlen, Datumsangaben, Uhrzeiten, Prozentangaben, Geldbeträge,
Einheiten und Abkürzungen werden in ausgeschriebene Wörter umgewandelt.
Deutscher Text wird ausschließlich mit deutschen Regeln behandelt und
englischer Text ausschließlich mit englischen – eine deutsche Jahreszahl
wird also nie englisch normalisiert.
"""
from __future__ import annotations

import logging
import re
import unicodedata

from num2words import num2words

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- Hilfen

MONTHS_DE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]
MONTHS_EN = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
_MONTH_DE_RE = "|".join(MONTHS_DE + ["Jan", "Feb", "Mär", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Okt", "Nov", "Dez", "Jänner"])
_MONTH_EN_RE = "|".join(MONTHS_EN + ["Jan", "Feb", "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Oct", "Nov", "Dec"])

_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F900-\U0001F9FF\U00002B00-\U00002BFF️‍\U0001F3FB-\U0001F3FF]+"
)


def _n(value, lang: str, **kw) -> str:
    try:
        return num2words(value, lang=lang, **kw)
    except Exception:
        return str(value)


def _digits(s: str, lang: str) -> str:
    """Ziffernfolge einzeln vorlesen (z. B. Telefonnummern, Nachkommastellen)."""
    words = {"de": ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun"],
             "en": ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]}[lang]
    return " ".join(words[int(c)] for c in s if c.isdigit())


def _phone(s: str, lang: str) -> str:
    plus = "plus " if s.strip().startswith("+") else ""
    groups = [g for g in re.split(r"[\s\-/.()+]+", s) if g.strip()]
    return plus + ", ".join(_digits(g, lang) for g in groups)


def _month_index(name: str, lang: str) -> int | None:
    name = name.strip(".").lower()
    table = MONTHS_DE if lang == "de" else MONTHS_EN
    for i, m in enumerate(table):
        if m.lower() == name or (len(name) >= 3 and m.lower().startswith(name)):
            return i
    if name == "jänner":
        return 0
    if lang == "de" and name in ("mär", "maerz"):
        return 2
    if lang == "de" and name == "okt":
        return 9
    if lang == "de" and name == "dez":
        return 11
    return None


def _strip_emoji(text: str) -> str:
    return _EMOJI_RE.sub(" ", text)


# ---------------------------------------------------------------- Deutsch

_DE_ABBR = [
    (r"\bz\.\s?B\.", "zum Beispiel"),
    (r"\bz\.\s?T\.", "zum Teil"),
    (r"\bd\.\s?h\.", "das heißt"),
    (r"\bu\.\s?a\.", "unter anderem"),
    (r"\bu\.\s?U\.", "unter Umständen"),
    (r"\bu\.\s?v\.\s?m\.", "und vieles mehr"),
    (r"\bo\.\s?Ä\.", "oder Ähnliches"),
    (r"\bi\.\s?d\.\s?R\.", "in der Regel"),
    (r"\bs\.\s?o\.", "siehe oben"),
    (r"\bs\.\s?u\.", "siehe unten"),
    (r"\bn\.\s?Chr\.", "nach Christus"),
    (r"\bv\.\s?Chr\.", "vor Christus"),
    (r"\bbzw\.", "beziehungsweise"),
    (r"\busw\.", "und so weiter"),
    (r"\betc\.", "et cetera"),
    (r"\bca\.", "circa"),
    (r"\bggf\.", "gegebenenfalls"),
    (r"\bevtl\.", "eventuell"),
    (r"\bvgl\.", "vergleiche"),
    (r"\binkl\.", "inklusive"),
    (r"\bexkl\.", "exklusive"),
    (r"\bbspw\.", "beispielsweise"),
    (r"\bsog\.", "sogenannte"),
    (r"\bmind\.", "mindestens"),
    (r"\bgem\.", "gemäß"),
    (r"\blt\.", "laut"),
    (r"\bzzgl\.", "zuzüglich"),
    (r"\bMwSt\.?", "Mehrwertsteuer"),
    (r"\bNr\.(?=\s*\d)", "Nummer"),
    (r"\bNrn\.", "Nummern"),
    (r"\bDr\.", "Doktor"),
    (r"\bProf\.", "Professor"),
    (r"\bHr\.", "Herr"),
    (r"\bFr\.(?=\s+[A-ZÄÖÜ])", "Frau"),
    (r"\bAbs\.", "Absatz"),
    (r"\bArt\.(?=\s*\d)", "Artikel"),
    (r"\bKap\.", "Kapitel"),
    (r"\bAbb\.", "Abbildung"),
    (r"\bTab\.(?=\s*\d)", "Tabelle"),
    (r"\bS\.(?=\s*\d)", "Seite"),
    (r"\bTel\.", "Telefon"),
    (r"\bStr\.", "Straße"),
    (r"\bJh\.", "Jahrhundert"),
    (r"\bJhd\.", "Jahrhundert"),
    (r"\bMio\.", "Millionen"),
    (r"\bMrd\.", "Milliarden"),
    (r"\bTsd\.", "Tausend"),
    (r"\bStd\.", "Stunden"),
    (r"\bMin\.", "Minuten"),
    (r"\bSek\.", "Sekunden"),
    (r"\bmax\.", "maximal"),
    (r"\bmin\.", "minimal"),
    (r"\bGmbH\b", "G m b H"),
    (r"\bAG\b", "A G"),
    (r"\be\.\s?V\.", "eingetragener Verein"),
]
_DE_ABBR_RE = [(re.compile(p), r) for p, r in _DE_ABBR]

_DE_UNITS = {
    "km/h": "Kilometer pro Stunde", "m/s": "Meter pro Sekunde", "km²": "Quadratkilometer", "m²": "Quadratmeter",
    "m³": "Kubikmeter", "cm²": "Quadratzentimeter", "kWh": "Kilowattstunden", "MWh": "Megawattstunden",
    "kW": "Kilowatt", "MW": "Megawatt", "W": "Watt", "V": "Volt", "A": "Ampere", "km": "Kilometer",
    "m": "Meter", "cm": "Zentimeter", "mm": "Millimeter", "kg": "Kilogramm", "g": "Gramm", "mg": "Milligramm",
    "t": "Tonnen", "l": "Liter", "ml": "Milliliter", "h": "Stunden", "min": "Minuten", "s": "Sekunden",
    "ms": "Millisekunden", "°C": "Grad Celsius", "°F": "Grad Fahrenheit", "°": "Grad", "KB": "Kilobyte",
    "MB": "Megabyte", "GB": "Gigabyte", "TB": "Terabyte", "Hz": "Hertz", "kHz": "Kilohertz", "MHz": "Megahertz",
    "GHz": "Gigahertz", "PS": "PS", "Mbit/s": "Megabit pro Sekunde",
}
_FEM_NOUNS = {"stunde", "minute", "sekunde", "woche", "million", "milliarde", "person", "seite", "frau", "tonne", "stunden"}

_CURRENCY_DE = {"€": ("Euro", "Euro", "Cent"), "EUR": ("Euro", "Euro", "Cent"), "$": ("Dollar", "Dollar", "Cent"),
                "USD": ("Dollar", "US-Dollar", "Cent"), "£": ("Pfund", "Pfund", "Pence"), "GBP": ("Pfund", "Pfund", "Pence"),
                "CHF": ("Franken", "Franken", "Rappen"), "¥": ("Yen", "Yen", "Sen")}

_DE_NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"


def _de_number_value(s: str) -> tuple[int, str | None]:
    s = s.replace(".", "").replace(" ", "").replace(" ", "")
    if "," in s:
        a, b = s.split(",", 1)
        return int(a or 0), b
    return int(s), None


def _de_cardinal(s: str, follow: str = "") -> str:
    ip, frac = _de_number_value(s)
    if frac is None:
        if ip == 1:
            nxt = follow.strip().split(" ")[0].lower() if follow.strip() else ""
            if nxt and nxt[:1].isalpha():
                return "eine" if nxt.rstrip(".,;:") in _FEM_NOUNS else "ein"
            return "eins"
        return _n(ip, "de")
    return f"{_n(ip, 'de')} Komma {_digits(frac, 'de')}"


def _de_ordinal(n: int, case: str = "nom") -> str:
    w = _n(n, "de", to="ordinal")  # z. B. "dritte"
    if case == "dat":
        return w + "n"
    if case == "nom_m":
        return w + "r"
    return w


def _de_year(y: int) -> str:
    if 1100 <= y <= 1999:
        return _n(y, "de", to="year")
    return _n(y, "de")


def _de_date(d: int, m: int, y: int | None, prefix: str) -> str:
    case = "dat" if prefix.strip().lower() in ("am", "vom", "zum", "bis zum", "seit dem", "ab dem", "dem", "seit", "ab") else "nom_m"
    parts = [_de_ordinal(d, case), MONTHS_DE[m - 1]]
    if y is not None:
        parts.append(_de_year(y))
    return " ".join(parts)


def _de_time(h: int, mi: int, sec: int | None) -> str:
    out = f"{_n(h, 'de') if h != 1 else 'ein'} Uhr"
    if mi:
        out += f" {_n(mi, 'de')}"
    if sec:
        out += f" und {_n(sec, 'de')} Sekunde{'n' if sec != 1 else ''}"
    return out


def normalize_de(text: str) -> str:
    t = _strip_emoji(text)
    # E-Mail und URLs
    t = re.sub(r"\b([\w.+-]+)@([\w-]+(?:\.[\w-]+)+)\b",
               lambda m: m.group(1).replace(".", " Punkt ") + " ät " + m.group(2).replace(".", " Punkt "), t)
    t = re.sub(r"\bhttps?://(?:www\.)?([\w-]+(?:\.[\w-]+)+)(?:/\S*)?",
               lambda m: m.group(1).replace(".", " Punkt "), t)
    t = re.sub(r"\bwww\.([\w-]+(?:\.[\w-]+)+)(?:/\S*)?", lambda m: "w w w Punkt " + m.group(1).replace(".", " Punkt "), t)
    for rx, rep in _DE_ABBR_RE:
        t = rx.sub(rep, t)

    # Telefonnummern: +49 (0)6151 12345-67, 0170 1234567
    t = re.sub(r"(?<![\w,.])(\+\d{1,3}[\s\-/]?(?:\(\d+\)[\s\-/]?)?\d[\d\s\-/]{5,}\d|0\d{2,5}[\s\-/]\d[\d\s\-/]{3,}\d)",
               lambda m: _phone(m.group(1), "de"), t)

    # Datum: 03.10.2026 / 3.10.26 / 2026-10-03 / 3. Oktober 2026 / 3.10.
    def date_num(m):
        pre, d, mo, y = m.group(1) or "", int(m.group(2)), int(m.group(3)), m.group(4)
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return m.group(0)
        yy = None
        if y:
            yy = int(y)
            if len(y) == 2:
                yy += 2000 if yy < 50 else 1900
        return pre + _de_date(d, mo, yy, pre)

    t = re.sub(r"((?:\b(?:am|vom|zum|bis zum|seit dem|ab dem|seit|ab|dem)\s+)?)\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})?(?![\d,])", date_num, t, flags=re.I)

    def date_iso(m):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if not (1 <= d <= 31 and 1 <= mo <= 12):
            return m.group(0)
        return _de_date(d, mo, y, "")

    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", date_iso, t)

    def date_word(m):
        pre, d, mon, y = m.group(1) or "", int(m.group(2)), m.group(3), m.group(4)
        mi = _month_index(mon, "de")
        if mi is None or not 1 <= d <= 31:
            return m.group(0)
        return pre + _de_date(d, mi + 1, int(y) if y else None, pre)

    t = re.sub(rf"((?:\b(?:am|vom|zum|bis zum|seit dem|ab dem|seit|ab|dem)\s+)?)\b(\d{{1,2}})\.\s*({_MONTH_DE_RE})\.?(?:\s+(\d{{4}}))?\b", date_word, t, flags=re.I)

    # Uhrzeiten: 14:30 Uhr, 14.30 Uhr, 14:30:45, 9 Uhr
    def time_rep(m):
        h, mi, s = int(m.group(1)), int(m.group(2)), m.group(3)
        if h > 24 or mi > 59 or (s and int(s) > 59):
            return m.group(0)
        return _de_time(h, mi, int(s) if s else None)

    t = re.sub(r"\b(\d{1,2})[:.](\d{2})(?::(\d{2}))?\s*Uhr\b", time_rep, t)
    t = re.sub(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b(?!\s*(?:Uhr|h\b))", time_rep, t)
    t = re.sub(r"\b(\d{1,2})\s*Uhr\b", lambda m: f"{'ein' if m.group(1) in ('1', '01') else _n(int(m.group(1)), 'de')} Uhr", t)

    # Geldbeträge
    def money(amount: str, cur: str) -> str:
        sing, plural, sub = _CURRENCY_DE[cur]
        ip, frac = _de_number_value(amount)
        main = "ein" if ip == 1 else _n(ip, "de")
        out = f"{main} {sing if ip == 1 else plural}"
        if frac:
            cents = int((frac + "0")[:2])
            if cents:
                out += f" {_n(cents, 'de')}"
        return out

    cur_sym = r"€|EUR|\$|USD|£|GBP|CHF|¥"
    amt = rf"\d+\.\d{{2}}(?![\d.])|{_DE_NUM}"

    def money2(amount: str, cur: str) -> str:
        if re.fullmatch(r"\d+\.\d{2}", amount):
            amount = amount.replace(".", ",")
        return money(amount, cur)

    t = re.sub(rf"({amt})\s?({cur_sym})(?!\w)", lambda m: money2(m.group(1), m.group(2)), t)
    t = re.sub(rf"(?<!\w)({cur_sym})\s?({amt})", lambda m: money2(m.group(2), m.group(1)), t)
    t = re.sub(r"(\d)\s?,-\s?(€|EUR)", r"\1 \2", t)

    # Prozent / Promille
    t = re.sub(rf"({_DE_NUM})\s?%", lambda m: _de_cardinal(m.group(1)).replace("eins", "ein") + " Prozent", t)
    t = re.sub(rf"({_DE_NUM})\s?‰", lambda m: _de_cardinal(m.group(1)) + " Promille", t)

    # Ordinalzahlen nach Artikel: „der 2. Weltkrieg“, „am 5. Tag“
    def ordinal(m):
        prep, art, n = (m.group(1) or ""), m.group(2), int(m.group(3))
        a = art.lower()
        case = "nom"
        if a in ("den", "dem", "des", "am", "im", "zum", "zur", "vom", "beim", "ihrem", "seinem", "einem", "einen", "einer"):
            case = "dat"
        elif a == "der" and prep.strip():
            case = "dat"
        return f"{prep}{art} {_de_ordinal(n, case)}"

    preps = "in|an|auf|aus|bei|mit|nach|von|zu|seit|vor|hinter|über|unter|neben|zwischen|während|wegen|trotz|innerhalb|außerhalb"
    t = re.sub(rf"\b((?:{preps})\s+)?(der|die|das|den|dem|des|am|im|zum|zur|vom|beim|ihrem|seinem|einem|einen|einer|ein|eine)\s+(\d{{1,4}})\.(?=\s+\w)", ordinal, t, flags=re.I)
    t = re.sub(r"\b(\d{1,2})\.\s+(Jahrhundert|Jahrhunderts|Mal|Platz|Klasse|Stock|Etage|Auflage|Kapitel)\b",
               lambda m: f"{_de_ordinal(int(m.group(1)), 'nom')}{'s' if False else ''} {m.group(2)}", t)

    # Einheiten nach Zahlen
    unit_keys = sorted(_DE_UNITS, key=len, reverse=True)
    unit_re = "|".join(re.escape(u) for u in unit_keys)
    t = re.sub(rf"({_DE_NUM})\s?({unit_re})(?![\w/²³])", lambda m: f"{_de_cardinal(m.group(1), _DE_UNITS[m.group(2)])} {_DE_UNITS[m.group(2)]}", t)

    # Bereiche „10–20“ -> „10 bis 20“
    t = re.sub(r"(\d)\s?[–—-]\s?(\d)", r"\1 bis \2", t)
    # Jahreszahlen (1100–2099, ohne Tausenderpunkt)
    t = re.sub(r"(?<![\d.,\-/])\b(1[1-9]\d\d|20\d\d)\b(?![\d,.]\d)", lambda m: _de_year(int(m.group(1))), t)
    # Vorzeichen
    t = re.sub(r"(?<![\w\d])[+](\d)", r"plus \1", t)
    t = re.sub(r"(?<![\w\d])[-−](\d)", r"minus \1", t)
    # Restliche Zahlen
    t = re.sub(rf"({_DE_NUM})(?=(\s+\S+)?)", lambda m: _de_cardinal(m.group(1), t[m.end():m.end() + 20]), t)

    # Symbole
    reps = [("&", " und "), ("§§", " Paragrafen "), ("§", " Paragraf "), ("±", " plus minus "), ("×", " mal "),
            ("÷", " geteilt durch "), ("≈", " ungefähr "), ("≠", " ungleich "), ("≤", " kleiner gleich "),
            ("≥", " größer gleich "), ("→", " , "), ("←", " , "), ("•", " "), ("…", "... "), ("°", " Grad "),
            ("∞", " unendlich "), ("√", " Wurzel "), ("π", " Pi "), ("©", " Copyright "), ("®", ""), ("™", ""),
            ("#", " "), ("*", " "), ("_", " "), ("|", ", "), ("~", " circa "), ("^", " "), ("<", " kleiner als "),
            (">", " größer als "), ("=", " gleich "), ("@", " ät ")]
    for a, b in reps:
        t = t.replace(a, b)
    t = re.sub(r"(?<=[A-Za-zÄÖÜäöüß])/(?=[A-Za-zÄÖÜäöüß])", " oder ", t)
    t = t.replace("/", " ")
    return _tidy(t)


# ---------------------------------------------------------------- Englisch

_EN_ABBR = [
    (r"\be\.\s?g\.", "for example"), (r"\bi\.\s?e\.", "that is"), (r"\betc\.", "et cetera"),
    (r"\bvs\.", "versus"), (r"\bMr\.", "Mister"), (r"\bMrs\.", "Missus"), (r"\bMs\.", "Miz"),
    (r"\bDr\.", "Doctor"), (r"\bProf\.", "Professor"), (r"\bapprox\.", "approximately"),
    (r"\bNo\.(?=\s*\d)", "number"), (r"\bFig\.", "Figure"), (r"\bpp\.(?=\s*\d)", "pages"),
    (r"\bp\.(?=\s*\d)", "page"), (r"\bInc\.", "Incorporated"), (r"\bLtd\.", "Limited"),
    (r"\bCorp\.", "Corporation"), (r"\bJr\.", "Junior"), (r"\bSr\.", "Senior"), (r"\bSt\.(?=\s+[A-Z])", "Saint"),
    (r"\bDept\.", "Department"), (r"\bEst\.", "Established"), (r"\bmin\.", "minutes"), (r"\bmax\.", "maximum"),
    (r"\ba\.m\.", "A M"), (r"\bp\.m\.", "P M"), (r"\bU\.S\.", "U S"), (r"\bU\.K\.", "U K"),
]
_EN_ABBR_RE = [(re.compile(p), r) for p, r in _EN_ABBR]
_EN_UNITS = {
    "km/h": "kilometers per hour", "mph": "miles per hour", "m/s": "meters per second", "km²": "square kilometers",
    "m²": "square meters", "kWh": "kilowatt hours", "kW": "kilowatts", "km": "kilometers", "m": "meters",
    "cm": "centimeters", "mm": "millimeters", "kg": "kilograms", "g": "grams", "mg": "milligrams", "lb": "pounds",
    "lbs": "pounds", "oz": "ounces", "ft": "feet", "in": "inches", "mi": "miles", "l": "liters", "ml": "milliliters",
    "h": "hours", "min": "minutes", "s": "seconds", "ms": "milliseconds", "°C": "degrees Celsius",
    "°F": "degrees Fahrenheit", "°": "degrees", "KB": "kilobytes", "MB": "megabytes", "GB": "gigabytes",
    "TB": "terabytes", "Hz": "hertz", "kHz": "kilohertz", "MHz": "megahertz", "GHz": "gigahertz",
}
_CURRENCY_EN = {"$": ("dollar", "dollars", "cent", "cents"), "USD": ("dollar", "dollars", "cent", "cents"),
                "€": ("euro", "euros", "cent", "cents"), "EUR": ("euro", "euros", "cent", "cents"),
                "£": ("pound", "pounds", "penny", "pence"), "GBP": ("pound", "pounds", "penny", "pence"),
                "CHF": ("franc", "francs", "centime", "centimes"), "¥": ("yen", "yen", "sen", "sen")}
_EN_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"


def _en_value(s: str) -> tuple[int, str | None]:
    s = s.replace(",", "")
    if "." in s:
        a, b = s.split(".", 1)
        return int(a or 0), b
    return int(s), None


def _en_cardinal(s: str) -> str:
    ip, frac = _en_value(s)
    if frac is None:
        return _n(ip, "en")
    return f"{_n(ip, 'en')} point {_digits(frac, 'en')}"


def _en_year(y: int) -> str:
    return _n(y, "en", to="year") if 1100 <= y <= 2099 else _n(y, "en")


def _en_date(d: int, m: int, y: int | None) -> str:
    out = f"{MONTHS_EN[m - 1]} {_n(d, 'en', to='ordinal')}"
    if y is not None:
        out += f", {_en_year(y)}"
    return out


def _en_time(h: int, mi: int, sec: int | None, ampm: str | None) -> str:
    if mi == 0 and ampm:
        out = f"{_n(h, 'en')} o'clock"
    elif mi == 0:
        out = f"{_n(h, 'en')} hundred" if h >= 13 or h == 0 else f"{_n(h, 'en')} o'clock"
    elif mi < 10:
        out = f"{_n(h, 'en')} oh {_n(mi, 'en')}"
    else:
        out = f"{_n(h, 'en')} {_n(mi, 'en')}"
    if ampm:
        out += " " + " ".join(ampm.replace(".", "").upper())
    if sec:
        out += f" and {_n(sec, 'en')} second{'s' if sec != 1 else ''}"
    return out


def normalize_en(text: str) -> str:
    t = _strip_emoji(text)
    t = re.sub(r"\b([\w.+-]+)@([\w-]+(?:\.[\w-]+)+)\b",
               lambda m: m.group(1).replace(".", " dot ") + " at " + m.group(2).replace(".", " dot "), t)
    t = re.sub(r"\bhttps?://(?:www\.)?([\w-]+(?:\.[\w-]+)+)(?:/\S*)?", lambda m: m.group(1).replace(".", " dot "), t)
    t = re.sub(r"\bwww\.([\w-]+(?:\.[\w-]+)+)(?:/\S*)?", lambda m: "w w w dot " + m.group(1).replace(".", " dot "), t)
    for rx, rep in _EN_ABBR_RE:
        t = rx.sub(rep, t)

    t = re.sub(r"(?<![\w,.])(\+\d{1,3}[\s\-.]?(?:\(\d+\)[\s\-.]?)?\d[\d\s\-.]{5,}\d|\(\d{3}\)\s?\d{3}[\-.\s]\d{4})",
               lambda m: _phone(m.group(1), "en"), t)

    # Datum
    def iso(m):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return _en_date(d, mo, y) if 1 <= mo <= 12 and 1 <= d <= 31 else m.group(0)

    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", iso, t)

    def slash(m):
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if len(m.group(3)) == 2:
            y += 2000 if y < 50 else 1900
        if a > 12 and b <= 12:
            a, b = b, a  # Tag zuerst
        if not (1 <= a <= 12 and 1 <= b <= 31):
            return m.group(0)
        return _en_date(b, a, y)

    t = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b", slash, t)

    def md(m):
        mi = _month_index(m.group(1), "en")
        d = int(m.group(2))
        if mi is None or not 1 <= d <= 31:
            return m.group(0)
        return _en_date(d, mi + 1, int(m.group(3)) if m.group(3) else None)

    t = re.sub(rf"\b({_MONTH_EN_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?\b", md, t)

    def dm(m):
        d = int(m.group(1))
        mi = _month_index(m.group(2), "en")
        if mi is None or not 1 <= d <= 31:
            return m.group(0)
        out = f"the {_n(d, 'en', to='ordinal')} of {MONTHS_EN[mi]}"
        if m.group(3):
            out += f" {_en_year(int(m.group(3)))}"
        return out

    t = re.sub(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_EN_RE})\.?(?:,?\s+(\d{{4}}))?\b", dm, t)

    # Uhrzeit
    def tm(m):
        h, mi, s, ap = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
        if h > 24 or mi > 59:
            return m.group(0)
        return _en_time(h, mi, int(s) if s else None, ap)

    t = re.sub(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp]\.?[Mm]\.?)?(?!\w)", tm, t)
    t = re.sub(r"\b(\d{1,2})\s*([AaPp]\.?[Mm]\.?)(?!\w)", lambda m: f"{_n(int(m.group(1)), 'en')} " + " ".join(m.group(2).replace('.', '').upper()), t)

    # Geld
    def money(amount: str, cur: str) -> str:
        s1, pl, c1, cpl = _CURRENCY_EN[cur]
        ip, frac = _en_value(amount)
        out = f"{_n(ip, 'en')} {s1 if ip == 1 else pl}"
        if frac:
            cents = int((frac + "0")[:2])
            if cents:
                out += f" and {_n(cents, 'en')} {c1 if cents == 1 else cpl}"
        return out

    cur_sym = r"€|EUR|\$|USD|£|GBP|CHF|¥"
    t = re.sub(rf"(?<!\w)({cur_sym})\s?({_EN_NUM})(\s?(?:million|billion|thousand))?",
               lambda m: (money(m.group(2), m.group(1)) if not m.group(3) else f"{_en_cardinal(m.group(2))}{m.group(3)} {_CURRENCY_EN[m.group(1)][1]}"), t)
    t = re.sub(rf"({_EN_NUM})\s?({cur_sym})(?!\w)", lambda m: money(m.group(1), m.group(2)), t)

    t = re.sub(rf"({_EN_NUM})\s?%", lambda m: _en_cardinal(m.group(1)) + " percent", t)
    # Ordinalzahlen 1st, 2nd …
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", lambda m: _n(int(m.group(1)), "en", to="ordinal"), t)
    def decade(m):
        w = _en_year(int(m.group(1)))
        return w[:-1] + "ies" if w.endswith("y") else w + "s"

    t = re.sub(r"\b(1[1-9]\d0|20\d0)'?s\b", decade, t)
    # Einheiten
    unit_keys = sorted(_EN_UNITS, key=len, reverse=True)
    unit_re = "|".join(re.escape(u) for u in unit_keys)
    t = re.sub(rf"({_EN_NUM})\s?({unit_re})(?![\w/²³])", lambda m: f"{_en_cardinal(m.group(1))} {_EN_UNITS[m.group(2)]}", t)
    t = re.sub(r"(\d)\s?[–—]\s?(\d)", r"\1 to \2", t)
    # Jahre
    t = re.sub(r"(?<![\d.,\-/$€£])\b(1[1-9]\d\d|20\d\d)\b(?![\d,.]\d)(?!s\b)", lambda m: _en_year(int(m.group(1))), t)
    t = re.sub(r"(?<![\w\d])[+](\d)", r"plus \1", t)
    t = re.sub(r"(?<![\w\d])[-−](\d)", r"minus \1", t)
    t = re.sub(rf"{_EN_NUM}", lambda m: _en_cardinal(m.group(0)), t)

    reps = [("&", " and "), ("§§", " sections "), ("§", " section "), ("±", " plus or minus "), ("×", " times "),
            ("÷", " divided by "), ("≈", " approximately "), ("≠", " not equal to "), ("≤", " less than or equal to "),
            ("≥", " greater than or equal to "), ("→", " , "), ("←", " , "), ("•", " "), ("…", "... "),
            ("°", " degrees "), ("∞", " infinity "), ("√", " square root "), ("π", " pi "), ("©", " copyright "),
            ("®", ""), ("™", ""), ("#", " number "), ("*", " "), ("_", " "), ("|", ", "), ("~", " about "),
            ("^", " "), ("<", " less than "), (">", " greater than "), ("=", " equals "), ("@", " at ")]
    for a, b in reps:
        t = t.replace(a, b)
    t = re.sub(r"(?<=[A-Za-z])/(?=[A-Za-z])", " or ", t)
    t = t.replace("/", " ")
    return _tidy(t)


def _tidy(t: str) -> str:
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" +([,.;:!?])", r"\1", t)
    t = re.sub(r"([,;:])\s*\1+", r"\1", t)
    t = re.sub(r"^\s*[,;]\s*", "", t)
    return t.strip()


def normalize(text: str, lang: str) -> str:
    try:
        if lang == "en":
            return normalize_en(text)
        return normalize_de(text)
    except Exception:
        log.exception("Normalisierung fehlgeschlagen – Originaltext wird verwendet")
        return text


def strip_unspeakable(text: str) -> str:
    """Entfernt Zeichen, die von TTS-Modellen nicht sinnvoll gesprochen werden können."""
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith(("L", "N", "Z")) or ch in ".,;:!?'\"-()–—«»„“”‚‘’ \n":
            out.append(ch)
        elif cat.startswith("P"):
            out.append(" ")
        else:
            out.append(" ")
    return re.sub(r"\s+", " ", "".join(out)).strip()
