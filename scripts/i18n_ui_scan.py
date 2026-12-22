"""Startet die Oberfläche (offscreen) in der Pseudosprache „qps“ und listet sichtbare Texte,
die nicht über tr() laufen (ohne ⟦…⟧-Markierung). Aufruf: QT_QPA_PLATFORM=offscreen python scripts/i18n_ui_scan.py"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("ADVTTS_HOME", tempfile.mkdtemp(prefix="advtts-scan-"))

from advtts import i18n  # noqa: E402

i18n.set_language(os.environ.get("SCAN_LANG", "qps"))
from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QGroupBox, QLabel, QLineEdit,  # noqa: E402
                               QPlainTextEdit, QTabWidget, QTableView, QTableWidget, QWidget)

from advtts.logsetup import setup_logging  # noqa: E402

setup_logging()
from advtts.settings import Settings  # noqa: E402
from advtts.ui.main_window import MainWindow  # noqa: E402

ALLOWED = re.compile(r"^[\W\d_]*$|^(Advanced TTS.*|Qwen3-TTS.*|Piper.*|CPU|GPU.*|CUDA.*|BF16|FP16|FP32|MP3|OCR|DE|EN|ADV|Lena|Jonas|Emma|Daniel|Aiden|Ryan|.*\.(mp3|pdf|txt|docx?|sdocx)|https?://.*|[A-Z]:\\.*|/.*)$")


def texts(w: QWidget):
    out = []
    for c in [w] + w.findChildren(QWidget):
        try:
            if isinstance(c, QAbstractButton):
                out.append(("button", c.text()))
            elif isinstance(c, QLabel):
                out.append(("label", c.text()))
            elif isinstance(c, QGroupBox):
                out.append(("group", c.title()))
            elif isinstance(c, QLineEdit):
                out.append(("placeholder", c.placeholderText()))
            elif isinstance(c, QPlainTextEdit):
                out.append(("placeholder", c.placeholderText()))
            elif isinstance(c, QComboBox):
                out += [("combo", c.itemText(i)) for i in range(c.count())]
            elif isinstance(c, QTabWidget):
                out += [("tab", c.tabText(i)) for i in range(c.count())]
            elif isinstance(c, (QTableView, QTableWidget)) and c.model() is not None:
                m = c.model()
                out += [("header", str(m.headerData(i, __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.Horizontal))) for i in range(m.columnCount())]
            if c.toolTip():
                out.append(("tooltip", c.toolTip()))
        except RuntimeError:
            pass
    if hasattr(w, "windowTitle"):
        out.append(("title", w.windowTitle()))
    return out


def main() -> int:
    app = QApplication(sys.argv[:1])
    i18n.apply_language_to_app(app)
    s = Settings.load()
    w = MainWindow(s, app)
    w.show()
    app.processEvents()
    found = set()
    windows = [("main", w)]
    from advtts.ui.dialogs.about import LicensesDialog
    from advtts.ui.dialogs.lexicon import LexiconDialog
    from advtts.ui.dialogs.logs import LogsDialog
    from advtts.ui.dialogs.models import ModelManagerDialog
    from advtts.ui.dialogs.settings import SettingsDialog
    from advtts.ui.dialogs.voice import VoiceCloneDialog

    for name, factory in (
        ("models", lambda: ModelManagerDialog(w, s, w.client, w.ctrl, first_run=True)),
        ("settings", lambda: SettingsDialog(w, s, {})),
        ("lexicon", lambda: LexiconDialog(w, w.lexicon)),
        ("logs", lambda: LogsDialog(w)),
        ("voice", lambda: VoiceCloneDialog(w, w)),
        ("licenses", lambda: LicensesDialog(w)),
    ):
        d = factory()
        d.show()
        app.processEvents()
        windows.append((name, d))
    for act in w.findChildren(__import__("PySide6.QtGui", fromlist=["QAction"]).QAction):
        found.add(("main", "action", act.text()))
    for name, win in windows:
        for kind, t in texts(win):
            found.add((name, kind, t))
    bad = []
    pseudo = i18n.language() == "qps"
    german = re.compile(r"[äöüÄÖÜß]|\b(und|nicht|wird|Datei|Dateien|keine|oder|wählen|Stimme|Sprache|Ordner|Einstellungen|Abbrechen|Fertig|Wartend|Laufzeit|installiert|Hinzufügen|Speichern|Ausgabe|Fortschritt|Ergebnis|Textvorschau|Warteschlange)\b")
    for name, kind, t in sorted(found):
        plain = re.sub(r"<[^>]+>", " ", t or "").strip()
        if not plain or "⟦" in plain or ALLOWED.match(plain):
            continue
        if not pseudo and not german.search(plain):
            continue  # echte Sprache: nur deutsch gebliebene Texte melden
        bad.append(f"{name:9s} {kind:11s} {plain[:100]!r}")
    print("\n".join(bad))
    print(f"{len(bad)} nicht markierte Texte")
    w.client.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
