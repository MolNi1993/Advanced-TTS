"""Prüft Namen der Ausgabe, Übernahme älterer Datenordner und die Sprachauswahl beim ersten Start.

Aufruf: python tests/edition_test.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("ADVTTS_HOME", None)
root = Path(tempfile.mkdtemp(prefix="advtts-edition-"))
os.environ["LOCALAPPDATA"] = os.environ["XDG_DATA_HOME"] = str(root)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import advtts  # noqa: E402
from advtts import paths  # noqa: E402
from advtts.settings import Settings  # noqa: E402

bad = 0


def check(name, ok):
    global bad
    bad += not ok
    print("ok  " if ok else "FEHLER", name)


def fresh():
    paths._data_dir_cache = None
    return paths.data_dir()


v2, v1 = (root / n for n in advtts.LEGACY_DATA_DIR_NAMES)
new = root / advtts.DATA_DIR_NAME
# Version 3 einer anderen Ausgabe: bleibt unberührt
v2.mkdir()
(v2 / "settings.json").write_text(json.dumps({"ui_language": "de", "remote_enabled": False}), encoding="utf-8")
check("Ordner einer anderen Ausgabe bleibt unberührt", fresh() == new and v2.exists() and not (new / "settings.json").exists())
check("Vorgabe der Oberflächensprache", Settings.load().ui_language == advtts.EDITION["default_language"])
new.rmdir()
# Version 2: wird übernommen, die Sprache bleibt
(v2 / "settings.json").write_text(json.dumps({"ui_language": "de"}), encoding="utf-8")
check("Daten von Version 2 übernommen", fresh() == new and not v2.exists() and Settings.load().ui_language == "de")
(new / "settings.json").unlink()
new.rmdir()
# Version 1
v1.mkdir()
(v1 / "settings.json").write_text(json.dumps({"soffice_path": str(v1 / "tools" / "soffice.exe")}), encoding="utf-8")
check("Daten von Version 1 übernommen, Pfade angepasst",
      fresh() == new and json.loads((new / "settings.json").read_text(encoding="utf-8"))["soffice_path"] == str(new / "tools" / "soffice.exe"))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from advtts.ui.first_start import HINT, NEXT, TITLE, LanguageDialog  # noqa: E402

d = LanguageDialog("en")
check("11 Sprachen, Vorgabe zuerst", d.list.count() == 11 and d.code() == "en")
seen = set()
for i in range(d.list.count()):
    d.list.setCurrentRow(i)
    seen.add((d.title.text(), d.hint.text(), d.btn.text()))
    if d.code() != "de":
        check(f"Texte übersetzt: {d.code()}", d.title.text() != TITLE and d.hint.text() != HINT and d.btn.text() != NEXT)
check("jede Sprache mit eigenen Texten", len(seen) == 11)
print("alles in Ordnung" if not bad else f"{bad} Fehler")
sys.exit(bool(bad))
