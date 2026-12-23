"""Übersetzungen der Benutzeroberfläche.

Quellsprache ist Deutsch: Jeder Oberflächentext steht im Code auf Deutsch und wird mit ``tr()``
übersetzt. Die Übersetzungen liegen je Sprache als JSON-Datei neben diesem Modul
(``en.json``, ``zh.json`` …) und bilden den deutschen Text auf die Übersetzung ab.

Regeln:
* ``tr("Text mit {platzhalter}", platzhalter=wert)`` – Platzhalter im Stil von ``str.format``.
* ``N_("Text")`` markiert Texte nur für die Extraktion (gibt den Text unverändert zurück);
  übersetzt wird später mit ``tr(variable)``.
* Die Sprache wird beim Programmstart festgelegt (vor dem Import der Oberfläche);
  ein Wechsel wird nach einem Neustart wirksam.
* Debug-Protokoll-Meldungen bleiben deutsch und werden nicht übersetzt.

Werkzeuge: ``scripts/i18n_extract.py`` (Textkatalog erzeugen), ``scripts/i18n_check.py`` (Vollständigkeit).
"""
from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path

from .. import EDITION

log = logging.getLogger(__name__)

# (Code, Name in der eigenen Sprache) – Reihenfolge = Anzeige in den Einstellungen
UI_LANGUAGES: list[tuple[str, str]] = [
    ("de", "Deutsch"),
    ("en", "English"),
    ("zh", "中文（普通话）"),
    ("hi", "हिन्दी"),
    ("es", "Español"),
    ("fr", "Français"),
    ("ar", "العربية"),
    ("bn", "বাংলা"),
    ("pt", "Português"),
    ("ru", "Русский"),
    ("ur", "اردو"),
]
UI_LANGUAGES.sort(key=lambda x: (x[0] != EDITION["default_language"], x[0] != "en", x[0] != "de"))  # Vorgabe zuerst
# Deutscher Name jeder Sprache (für Hinweise, z. B. „Englisch“)
LANGUAGE_NAMES_DE = {
    "de": "Deutsch", "en": "Englisch", "zh": "Chinesisch (Mandarin)", "hi": "Hindi", "es": "Spanisch",
    "fr": "Französisch", "ar": "Arabisch (Hocharabisch)", "bn": "Bengalisch", "pt": "Portugiesisch",
    "ru": "Russisch", "ur": "Urdu",
}
CODES = [c for c, _ in UI_LANGUAGES]
DEFAULT = "de"
RTL = {"ar", "ur"}
# Qt-Systemübersetzungen (qtbase_*.qm), soweit mit PySide6 ausgeliefert
QT_LOCALE = {"zh": "zh_CN", "pt": "pt_BR"}
# BCP-47-Locale für QLocale (Zahlen, Datumsformate)
LOCALE = {"de": "de_DE", "en": "en_US", "zh": "zh_CN", "hi": "hi_IN", "es": "es_ES", "fr": "fr_FR",
          "ar": "ar", "bn": "bn_BD", "pt": "pt_PT", "ru": "ru_RU", "ur": "ur_PK"}

_DIR = Path(__file__).resolve().parent
_current = DEFAULT
_catalog: dict[str, str] = {}
_pseudo = False
used_before_set = False
_set_called = False


def native_name(code: str) -> str:
    return dict(UI_LANGUAGES).get(code, code)


def load_catalog(code: str) -> dict[str, str]:
    if code == DEFAULT:
        return {}
    f = _DIR / f"{code}.json"
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, str) and v and not k.startswith("@")}
    except FileNotFoundError:
        log.warning("Übersetzung fehlt: %s", f)
    except Exception:  # noqa: BLE001
        log.exception("Übersetzung %s konnte nicht gelesen werden", f)
    return {}


def set_language(code: str | None) -> str:
    """Legt die Oberflächensprache fest (unbekannt → Deutsch). Gibt den verwendeten Code zurück."""
    global _current, _catalog, _pseudo, _set_called
    _set_called = True
    code = (code or DEFAULT).strip()
    _pseudo = code == "qps"  # Pseudosprache für Tests: markiert alle übersetzten Texte
    if code not in CODES and not _pseudo:
        code = DEFAULT
    _current = code
    _catalog = {} if _pseudo else load_catalog(code)
    return code


def language() -> str:
    return _current


def is_rtl() -> bool:
    return _current in RTL


_NUM_PAIR = re.compile(r"\d[\d.,\u066b\u066c]*\s*/\s*\d[\d.,\u066b\u066c]*")


def bidi_safe(text: str) -> str:
    """Rechts-nach-links-Sprachen: Zahlenpaare wie „37 / 112“ als links-nach-rechts-Einheit einbetten,
    sonst stellt der Bidi-Algorithmus sie als „112 / 37“ dar."""
    if _current not in RTL or "/" not in text:
        return text
    return _NUM_PAIR.sub(lambda m: "\u202a" + m.group(0) + "\u202c", text)


def _format(s: str, kw: dict) -> str:
    if not kw:
        return s
    try:
        return bidi_safe(s.format(**kw))
    except (KeyError, IndexError, ValueError):
        log.warning("Platzhalter passen nicht: %r", s)
        return s


def tr(text: str, /, **kw) -> str:
    """Übersetzt einen deutschen Oberflächentext in die gewählte Sprache."""
    global used_before_set
    if not _set_called:
        used_before_set = True
    if _pseudo:
        return "⟦" + _format(text, kw) + "⟧"
    return _format(_catalog.get(text, text), kw)


def tr_for(code: str, text: str, /, **kw) -> str:
    """Übersetzt in eine bestimmte Sprache (z. B. Hinweis in der neu gewählten Sprache)."""
    cat = load_catalog(code) if code != _current else _catalog
    return _format(cat.get(text, text), kw)


def fmt_num(value, decimals: int = 0) -> str:
    """Zahl mit Tausendertrennzeichen im Format der Oberflächensprache (Deutsch: 1.234,5)."""
    try:
        from PySide6.QtCore import QLocale

        return QLocale(LOCALE.get(_current, "de_DE")).toString(float(value), "f", decimals)
    except Exception:  # noqa: BLE001
        txt = f"{float(value):,.{decimals}f}"
        return txt.replace(",", "\u202f") if _current != "de" else txt.replace(",", "X").replace(".", ",").replace("X", ".")


def N_(text: str) -> str:
    """Markiert einen Text zur Übersetzung, ohne ihn jetzt zu übersetzen."""
    return text


# Häufige Texte aus Qt-Standarddialogen. Qt liefert nicht für alle Sprachen eigene Übersetzungen
# (z. B. Hindi, Bengalisch, Urdu); diese Tabelle bildet den englischen Qt-Text auf den deutschen
# Katalogtext ab, der dann mit tr() übersetzt wird.
QT_STRINGS = {
    "&Yes": N_("&Ja"), "&No": N_("&Nein"), "Yes to &All": N_("Ja, &alle"), "N&o to All": N_("N&ein, keine"),
    "OK": N_("OK"), "&OK": N_("&OK"), "Cancel": N_("Abbrechen"), "&Cancel": N_("&Abbrechen"),
    "Close": N_("Schließen"), "&Close": N_("&Schließen"), "Apply": N_("Übernehmen"), "&Apply": N_("Ü&bernehmen"),
    "Save": N_("Speichern"), "&Save": N_("&Speichern"), "Discard": N_("Verwerfen"),
    "Don't Save": N_("Nicht speichern"), "Reset": N_("Zurücksetzen"), "Restore Defaults": N_("Standardwerte"),
    "Help": N_("Hilfe"), "Abort": N_("Abbrechen"), "Retry": N_("Wiederholen"), "Ignore": N_("Ignorieren"),
    "Open": N_("Öffnen"), "&Open": N_("Ö&ffnen"),
    "Show Details...": N_("Details einblenden …"), "Hide Details...": N_("Details ausblenden …"),
    "&Undo": N_("&Rückgängig"), "&Redo": N_("Wieder&herstellen"), "Cu&t": N_("&Ausschneiden"),
    "&Copy": N_("&Kopieren"), "Copy &Link Location": N_("&Link-Adresse kopieren"), "&Paste": N_("Einf&ügen"),
    "Delete": N_("Löschen"), "Select All": N_("Alles auswählen"),
}


def install_qt_translators(app) -> list:
    """Installiert Qt-Systemübersetzungen und die eigene Ergänzung. Gibt die Übersetzer zurück."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    installed = []
    qt_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    loc = QT_LOCALE.get(_current, _current)
    t = QTranslator(app)
    if t.load(f"qtbase_{loc}", qt_dir) or (_current == "pt" and t.load("qtbase_pt_PT", qt_dir)):
        app.installTranslator(t)
        installed.append(t)
    if _current != DEFAULT:
        t2 = _QtStringTranslator(app)
        app.installTranslator(t2)  # zuletzt installiert = zuerst gefragt
        installed.append(t2)
    try:
        QLocale.setDefault(QLocale(LOCALE.get(_current, "de_DE")))
    except Exception:  # noqa: BLE001
        pass
    return installed


def _make_qt_translator_class():
    from PySide6.QtCore import QTranslator

    class QtStringTranslator(QTranslator):
        def translate(self, context, source, disambiguation=None, n=-1):  # noqa: D401, ARG002
            de = QT_STRINGS.get(source)
            if de is None:
                return ""
            out = _catalog.get(de)
            return out or ""

        def isEmpty(self):  # noqa: N802
            return False

    return QtStringTranslator


class _LazyQtTranslator:
    cls = None

    def __call__(self, parent):
        if self.cls is None:
            self.cls = _make_qt_translator_class()
        return self.cls(parent)


_QtStringTranslator = _LazyQtTranslator()


# Schriftarten unter Windows, die die jeweilige Schrift sauber darstellen
FONT_FAMILIES = {
    "zh": ["Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"],
    "hi": ["Nirmala UI", "Segoe UI"],
    "bn": ["Nirmala UI", "Segoe UI"],
    "ar": ["Segoe UI", "Tahoma"],
    "ur": ["Segoe UI", "Tahoma"],
}
# Dasselbe für Linux: gewählt wird, was davon installiert ist, danach die Schrift des Desktops
FONT_FAMILIES_LINUX = {
    "zh": ["Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "WenQuanYi Micro Hei", "WenQuanYi Zen Hei"],
    "hi": ["Noto Sans Devanagari UI", "Noto Sans Devanagari", "Lohit Devanagari"],
    "bn": ["Noto Sans Bengali UI", "Noto Sans Bengali", "Lohit Bengali", "Mukti"],
    "ar": ["Noto Sans Arabic UI", "Noto Sans Arabic", "Noto Kufi Arabic", "DejaVu Sans"],
    "ur": ["Noto Sans Arabic UI", "Noto Sans Arabic", "Noto Nastaliq Urdu", "DejaVu Sans"],
}
_desktop_families: list[str] = []


def font_families(code: str | None = None) -> list[str]:
    """Schriften für eine Sprache. Nur mit der passenden Hauptschrift stimmt die Zeilenhöhe (sonst werden z. B. in
    Hindi die Zeichen über der Grundlinie abgeschnitten). Leer = Schrift des Desktops beibehalten (Linux)."""
    if sys.platform != "win32":
        from PySide6.QtGui import QFontDatabase, QGuiApplication

        if not _desktop_families:
            _desktop_families.extend(QGuiApplication.font().families())
        have = set(QFontDatabase.families())
        fams = [f for f in FONT_FAMILIES_LINUX.get(code or _current, []) if f in have]
        return fams + _desktop_families if fams else []
    return list(FONT_FAMILIES.get(code or _current, ["Segoe UI Variable Text", "Segoe UI"]))


def apply_language_to_app(app) -> None:
    """Schreibrichtung, Schriftart und Qt-Übersetzungen für die gewählte Sprache setzen."""
    from PySide6.QtCore import Qt

    app.setLayoutDirection(Qt.RightToLeft if is_rtl() else Qt.LeftToRight)
    fams = FONT_FAMILIES.get(_current) if sys.platform == "win32" else font_families()
    if fams:
        f = app.font()
        f.setFamilies(fams)
        app.setFont(f)
    app._advtts_translators = install_qt_translators(app)  # Referenz halten
