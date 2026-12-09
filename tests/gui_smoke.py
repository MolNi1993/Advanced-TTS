"""GUI-Smoke-Test (offscreen): startet Hauptfenster und Dialoge, speichert Screenshots."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from advtts.logsetup import setup_logging  # noqa: E402

setup_logging()
from advtts.settings import Settings  # noqa: E402
from advtts.ui.main_window import MainWindow  # noqa: E402
from advtts.ui.theme import apply_theme  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__import__("tempfile").gettempdir()) / "advtts-shots")
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv[:1])
s = Settings.load()
mode = os.environ.get("THEME", "light")
apply_theme(app, mode)
w = MainWindow(s, app)
w.resize(int(os.environ.get("W", 1400)), int(os.environ.get("H", 900)))
w.show()
files = [Path(p) for p in os.environ.get("ADD_FILES", "").split(";") if p]
if files:
    w.add_paths(files)
steps = []


def grab(name, widget=None):
    (widget or w).grab().save(str(out / f"{name}_{mode}.png"))
    print("saved", name, flush=True)


def run():
    grab("main")
    from advtts.ui.dialogs.models import ModelManagerDialog
    from advtts.ui.dialogs.settings import SettingsDialog
    from advtts.ui.dialogs.lexicon import LexiconDialog
    from advtts.ui.dialogs.logs import LogsDialog
    from advtts.ui.dialogs.voice import VoiceCloneDialog
    from advtts.ui.dialogs.about import LicensesDialog

    for name, dlg in (
        ("models", ModelManagerDialog(w, s, w.client, w.ctrl, first_run=True)),
        ("settings", SettingsDialog(w, s, {})),
        ("lexicon", LexiconDialog(w, w.lexicon)),
        ("logs", LogsDialog(w)),
        ("voice", VoiceCloneDialog(w, w)),
        ("licenses", LicensesDialog(w)),
    ):
        dlg.show()
        app.processEvents()
        grab(name, dlg)
        dlg.close()
    if files:
        w.table.selectRow(0)
        w.load_preview()
        QTimer.singleShot(3000, lambda: (grab("preview"), app.quit()))
    else:
        app.quit()


QTimer.singleShot(1500, run)
app.exec()
w.client.stop()
