"""Erzeugt die Bildschirmfotos für README/GitHub (docs/images) direkt aus der Oberfläche.

Es werden nur Beispieldaten verwendet (eigener, leerer Datenordner, erfundene Dateinamen,
Beispielfortschritt). Aufruf:
    python scripts/screenshots.py <name> <sprache> <design> [breite höhe]
    z. B. python scripts/screenshots.py hauptfenster-hell de light 1400 900
Namen: hauptfenster, texteingabe, einstellungen, modellverwaltung, aussprache, fernzugriff, sprachwahl
Dialoge stehen mittig über dem abgedunkelten Hauptfenster, damit alle Bilder gleich groß sind.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
HOME = Path(tempfile.mkdtemp(prefix="advtts-shots-"))
os.environ["ADVTTS_HOME"] = str(HOME)

kind, lang, theme = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (1400, 900)
OUT = Path(os.environ.get("SHOT_DIR", ROOT / "docs" / "images"))
OUT.mkdir(parents=True, exist_ok=True)
name = os.environ.get("SHOT_NAME", f"{kind}-{lang}-{theme}")

from advtts import i18n  # noqa: E402

i18n.set_language(lang)

# Beispiel-Installation: Laufzeit und Modelle als „installiert“ markieren (nur Markierungsdateien)
from advtts.tts import catalog  # noqa: E402

for m in catalog.MODELS:
    if m.id in ("qwen3-base-1.7b", "qwen3-custom-1.7b", "piper-de-thorsten-high", "piper-en-lessac-high"):
        d = m.local_dir
        d.mkdir(parents=True, exist_ok=True)
        for f in (m.files or ("model.safetensors",)):
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            (d / f).write_bytes(b"0")
        (d / catalog.MARKER).write_text(json.dumps({"model": m.id}), encoding="utf-8")
rt = HOME / "runtime"
(rt / "venv" / "Scripts").mkdir(parents=True, exist_ok=True)
(rt / "venv" / "bin").mkdir(parents=True, exist_ok=True)
(rt / "venv" / "Scripts" / "python.exe").write_bytes(b"0")
(rt / "venv" / "bin" / "python").write_bytes(b"0")
(rt / "runtime.json").write_text(json.dumps({"spec": 1, "variant": "cu128", "torch": "2.8.0", "python": "3.12"}), encoding="utf-8")

# Anzeige mit neutralen Beispielpfaden statt der echten Pfade dieses Rechners
DEMO_HOME = r"C:\Users\Beispiel\AppData\Local\Advanced TTS"
DEMO_APP = r"C:\Users\Beispiel\AppData\Local\Programs\Advanced TTS"
import advtts.text.doc_tools as _dt  # noqa: E402
import advtts.text.extract_doc as _ed  # noqa: E402

_ed.find_soffice = lambda *a, **k: Path(DEMO_HOME + r"\tools\libreoffice\program\soffice.exe")


def _demo_tool_status(_s=None):
    return [
        "LibreOffice: " + DEMO_HOME + r"\tools\libreoffice\program\soffice.exe",
        i18n.tr("Tesseract: {path} (Sprachen: {langs})", path=DEMO_APP + r"\tools\tesseract\tesseract.exe", langs="deu, eng"),
        i18n.tr("RapidOCR (Handschrift): verfügbar"),
        i18n.tr("sdocx-cli (Samsung-Notes-Rendering): {path}", path=DEMO_APP + r"\tools\sdocx\sdocx-cli.exe"),
        i18n.tr("FFmpeg (MP3): {path}", path=DEMO_APP + r"\tools\ffmpeg\ffmpeg.exe"),
    ]


_dt.tool_status = _demo_tool_status
# Belegten Speicher der Beispielmodelle wie nach einem echten Download anzeigen
catalog.installed_size_mb = lambda m: float(m.size_mb)


def neutralize_paths(widget):
    """Echte Pfade (Datenordner) in allen sichtbaren Texten durch Beispielpfade ersetzen."""
    from PySide6.QtWidgets import QLabel, QLineEdit, QTableWidget

    real = [str(HOME), str(HOME).replace("\\", "/")]

    def fix(t):
        for r in real:
            t = t.replace(r, DEMO_HOME)
        return t.replace("/", "\\") if DEMO_HOME in t and "/" in t and "://" not in t else t

    for lab in widget.findChildren(QLabel):
        if any(r in lab.text() for r in real):
            lab.setText(fix(lab.text()))
    for ed in widget.findChildren(QLineEdit):
        if any(r in ed.text() for r in real):
            ed.setText(fix(ed.text()))
    for tw in widget.findChildren(QTableWidget):
        for r in range(tw.rowCount()):
            for c in range(tw.columnCount()):
                it = tw.item(r, c)
                if it and any(x in it.text() for x in real):
                    it.setText(fix(it.text()))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from advtts.jobs import model as M  # noqa: E402
from advtts.jobs.model import JobItem  # noqa: E402
from advtts.settings import Settings  # noqa: E402

app = QApplication(sys.argv[:1])
i18n.apply_language_to_app(app)
from advtts.ui.main_window import MainWindow, app_icon  # noqa: E402
from advtts.ui.theme import apply_theme  # noqa: E402

s = Settings.load()
s.ui_language = lang
s.theme = theme
s.output_dir = r"D:\Hörbücher" if lang == "de" else r"D:\Audiobooks"
s.voice_de, s.voice_en = "preset:de_jonas", "preset:en_daniel"
apply_theme(app, theme)
app.setWindowIcon(app_icon())
w = MainWindow(s, app)
w.resize(W, H)
w.show()

DE_TEXT = ("# Kapitel 1 – Einleitung\n\nAm 3. Oktober 2026 um 14:30 Uhr begann das Projekt. Die Kosten lagen bei "
           "12,50 € pro Stunde, also rund 87,5 % unter dem Budget.\n\nDie ADV-Arbeitsgruppe stellte die "
           "Ergebnisse vor. Ein zweiter Absatz folgt mit weiteren Details zu Zeitplan, Stimmen und Ausgabe.")
EN_TEXT = ("# Chapter 1 – Introduction\n\nThe project started on October 3, 2026 at 2:30 PM. The ticket cost "
           "$42.50, about 12% less than last year.\n\nIn the 1990s, very few people imagined that computers "
           "could read texts aloud in such a natural voice.")


def demo_queue():
    # Sprachausgabe gibt es nur auf Deutsch und Englisch: deutsche Oberfläche = deutsche Beispieldokumente,
    # alle anderen Oberflächensprachen = englische Beispieldokumente.
    if lang == "de":
        items = [
            ("Jahresbericht 2025.pdf", "pdf", M.DONE, "de", 112, 112, 1384.0),
            ("Kapitel 1 – Einleitung.docx", "docx", M.SYNTH, "de", 112, 37, 851.0),
            ("Vortrag Notizen.sdocx", "sdocx", M.WAITING, "", 0, 0, 0.0),
            ("Alte Briefe.doc", "doc", M.WAITING, "", 0, 0, 0.0),
            ("Zusammenfassung.txt", "txt", M.WAITING, "", 0, 0, 0.0),
        ]
    else:
        items = [
            ("Annual Report 2025.pdf", "pdf", M.DONE, "en", 112, 112, 1384.0),
            ("Chapter 1 - Introduction.docx", "docx", M.SYNTH, "en", 112, 37, 851.0),
            ("Lecture Notes.sdocx", "sdocx", M.WAITING, "", 0, 0, 0.0),
            ("Old Letters.doc", "doc", M.WAITING, "", 0, 0, 0.0),
            ("Summary.txt", "txt", M.WAITING, "", 0, 0, 0.0),
        ]
    out = []
    for disp, fmt, st, lg, tot, done, aud in items:
        it = JobItem(Path(f"C:/Users/Beispiel/Documents/{disp}"), disp, fmt)
        it.status, it.lang, it.chunks_total, it.chunks_done = st, lg, tot, done
        it.est_audio_seconds = aud
        it.audio_seconds = aud if st == M.DONE else 0.0
        it.extracted_text = DE_TEXT if lang == "de" else EN_TEXT
        if st == M.DONE:
            it.outputs = [Path(rf"{s.output_dir}\{Path(disp).stem}.mp3")]
        out.append(it)
    w.queue.add(out)
    w._batch_items = list(out)
    return out


def running_look(items):
    w.progress.setValue(int(sum(i.fraction for i in items) / len(items) * 1000))
    cur = items[1]
    w.lbl_progress.setText(
        i18n.tr("Datei {n} / {total}", n=2, total=len(items)) + f" · {cur.display_name} · {i18n.tr(cur.status)} · "
        + i18n.tr("{done} / {total} Textabschnitte verarbeitet", done=37, total=112))
    w.lbl_times.setText(i18n.tr("Verstrichen: {elapsed} · Restzeit (aktuelle Datei): ~{eta}", elapsed="4:12", eta="6:05"))
    w.btn_start.setEnabled(False)
    w.btn_pause.setEnabled(True)
    w.btn_cancel_item.setEnabled(True)
    w.btn_cancel_all.setEnabled(True)


def _save(pm, fname):
    pm.save(str(OUT / f"{fname}.png"))
    print("gespeichert:", OUT / f"{fname}.png", pm.width(), "x", pm.height(), flush=True)


def grab(widget, fname):
    neutralize_paths(widget)
    QApplication.processEvents()
    _save(widget.grab(), fname)


def grab_dialog(dlg, fname):
    """Dialog mittig über dem abgedunkelten Hauptfenster: alle Bilder sind genau gleich groß."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

    for x in (w, dlg):
        neutralize_paths(x)
    QApplication.processEvents()
    base, pm = w.grab(), dlg.grab()
    bar = 34.0
    k = min(1.0, (W - 60) / dlg.width(), (H - 40 - bar) / dlg.height())
    dw, dh = dlg.width() * k, dlg.height() * k
    x, y = (W - dw) / 2, (H - dh - bar) / 2
    dark = theme == "dark"
    p = QPainter(base)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    p.fillRect(QRectF(0, 0, W, H), QColor(0, 0, 0, 120))
    for i in range(12, 0, -2):  # weicher Schatten
        sh = QPainterPath()
        sh.addRoundedRect(QRectF(x - i, y - i + 4, dw + 2 * i, dh + bar + 2 * i), 10 + i, 10 + i)
        p.fillPath(sh, QColor(0, 0, 0, 12))
    frame = QPainterPath()
    frame.addRoundedRect(QRectF(x, y, dw, dh + bar), 9, 9)
    p.setClipPath(frame)
    p.fillRect(QRectF(x, y, dw, bar), QColor("#202225" if dark else "#eef1f5"))
    p.setPen(QColor("#e8eaed" if dark else "#1f2328"))
    p.setFont(app.font())
    rtl = app.layoutDirection() == Qt.RightToLeft
    p.drawText(QRectF(x + 14, y, dw - 28, bar), (Qt.AlignRight if rtl else Qt.AlignLeft) | Qt.AlignVCenter, dlg.windowTitle())
    p.drawPixmap(QRectF(x, y + bar, dw, dh), pm, QRectF(pm.rect()))
    p.setClipping(False)
    p.setPen(QPen(QColor("#4b5058" if dark else "#b9c0ca"), 1))
    p.drawPath(frame)
    p.end()
    _save(base, fname)


def run():
    if kind not in ("hauptfenster", "texteingabe"):
        demo_queue()
    w.show_gpu_info([type("G", (), {"name": "NVIDIA GeForce RTX 3090", "memory_total_mb": 24576, "driver": "616.92"})()])
    if kind == "hauptfenster":
        items = demo_queue()
        sel = 1
        w.table.selectRow(sel)
        app.processEvents()
        w._show_item_text(items[sel])
        running_look(items)
        app.processEvents()
        grab(w, name)
    elif kind == "fernzugriff":
        import time

        from advtts.remote import netinfo, winconf
        from advtts.remote.store import Device
        from advtts.ui.dialogs.remote import RemoteDialog

        # erfundener Rechner, erfundene Adressen; der gezeigte QR-Code führt nirgendwohin
        netinfo.host_name = lambda: "Beispiel-PC"
        netinfo.addresses = lambda: {"lan": ["192.168.178.20"], "tailscale": ["100.101.102.103"]}
        winconf.firewall_rule_present = lambda: True
        winconf.autostart_enabled = lambda: True
        os.environ["ADVTTS_REMOTE_LOCAL"] = "1"
        import socket

        from PySide6.QtWidgets import QLabel

        with socket.socket() as probe:  # freier Port; angezeigt wird der Standardport
            probe.bind(("127.0.0.1", 0))
            port, s.remote_port = s.remote_port, probe.getsockname()[1]
        s.remote_enabled, s.tray_on_close = True, True
        w.remote.apply_settings()
        w.remote.store._devices["demo"] = Device("demo", "Android", "", time.time() - 9e5, time.time() - 240, "tailscale")
        d = RemoteDialog(w, s, w.remote)
        d.show()
        app.processEvents()
        d._start_pairing()
        d._refresh_devices()
        app.processEvents()
        d.spn_port.blockSignals(True)
        d.spn_port.setValue(port)
        for lab in d.findChildren(QLabel):
            lab.setText(lab.text().replace(str(s.remote_port), str(port)))
        grab_dialog(d, name)
        w.remote.stop()
    elif kind == "sprachwahl":
        from advtts.ui.first_start import LanguageDialog

        d = LanguageDialog(lang, w)
        d.show()
        app.processEvents()
        grab_dialog(d, name)
    elif kind == "texteingabe":
        w.tabs.setCurrentIndex(1)
        w.direct_text.setPlainText(DE_TEXT.replace("# ", "") if lang == "de" else EN_TEXT.replace("# ", ""))
        w.direct_name.setText("Kapitel 1" if lang == "de" else "Chapter 1")
        app.processEvents()
        grab(w, name)
    elif kind == "einstellungen":
        from advtts.ui.dialogs.settings import SettingsDialog

        d = SettingsDialog(w, s, {"device": "cuda", "precision": "bf16", "gpu": "NVIDIA GeForce RTX 3090"})
        if os.environ.get("EXPANDED", "1") == "1":
            d.lang_picker.header.setChecked(True)
        d.resize(700, 640)
        d.show()
        app.processEvents()
        app.processEvents()
        grab_dialog(d, name)
    elif kind == "modellverwaltung":
        from advtts.ui.dialogs.models import ModelManagerDialog

        d = ModelManagerDialog(w, s, w.client, w.ctrl)
        d.resize(1280, 820)
        d.show()
        app.processEvents()
        grab_dialog(d, name)
    elif kind == "aussprache":
        from advtts.ui.dialogs.lexicon import LexiconDialog

        d = LexiconDialog(w, w.lexicon)
        d.resize(1000, 520)
        d.show()
        d.test_in.setText("Das ADV-Treffen ist am 3.10. um 14:30 Uhr.")
        app.processEvents()
        grab_dialog(d, name)
    w.client.stop()
    app.quit()


QTimer.singleShot(800, run)
app.exec()
