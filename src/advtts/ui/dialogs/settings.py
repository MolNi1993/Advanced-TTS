"""Einstellungsdialog."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ... import sysinfo
from ...i18n import tr
from ...settings import Settings
from ...text.doc_tools import tool_status
from ..language_picker import LanguagePicker
from ..theme import apply_titlebar, system_theme_label


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: Settings, engine_info: dict):
        super().__init__(parent)
        self.s = settings
        self.engine_settings_changed = False
        self.setWindowTitle(tr("Einstellungen"))
        self.resize(640, 560)
        v = QVBoxLayout(self)
        tabs = QTabWidget()
        v.addWidget(tabs, 1)

        # Allgemein
        w = QWidget()
        f = QFormLayout(w)
        # Sprache der Benutzeroberfläche – Liste standardmäßig eingeklappt
        self.lang_picker = LanguagePicker(settings.ui_language)
        f.addRow(self.lang_picker)
        self.theme = QComboBox()
        self.theme.addItem(system_theme_label(), "system")
        self.theme.addItem(tr("Hell"), "light")
        self.theme.addItem(tr("Dunkel"), "dark")
        self.theme.setCurrentIndex(self.theme.findData(settings.theme))
        f.addRow(tr("Design:"), self.theme)
        self.show_tray = QCheckBox(tr("Symbol im Infobereich (System-Tray) anzeigen"))
        self.show_tray.setChecked(settings.show_tray_icon)
        f.addRow("", self.show_tray)
        self.tray_close = QCheckBox(tr("Beim Schließen in den Infobereich minimieren"))
        self.tray_close.setChecked(settings.tray_on_close)
        f.addRow("", self.tray_close)
        self.tray_min = QCheckBox(tr("Beim Minimieren in den Infobereich verschieben"))
        self.tray_min.setChecked(bool(settings.extra.get("minimize_to_tray", False)))
        f.addRow("", self.tray_min)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            hint = QLabel(tr("Dieser Desktop hat keinen Infobereich. Unter GNOME stellt ihn die Erweiterung „AppIndicator“ bereit."))
            hint.setObjectName("hint")
            hint.setWordWrap(True)
            f.addRow("", hint)
            for c in (self.show_tray, self.tray_close, self.tray_min):
                c.setEnabled(False)
        self.notify = QCheckBox(tr("Benachrichtigung, wenn alle Dateien fertig sind"))
        self.notify.setChecked(settings.notify_when_done)
        f.addRow("", self.notify)
        tabs.addTab(w, tr("Allgemein"))

        # Import
        w = QWidget()
        f = QFormLayout(w)
        self.ocr = QCheckBox(tr("OCR für gescannte PDFs und handschriftliche Notizen verwenden"))
        self.ocr.setChecked(settings.ocr_enabled)
        f.addRow("", self.ocr)
        self.recursive = QCheckBox(tr("Beim Hinzufügen von Ordnern Unterordner durchsuchen"))
        self.recursive.setChecked(settings.recursive)
        f.addRow("", self.recursive)
        self.hf = QCheckBox(tr("Kopf- und Fußzeilen in PDFs mitlesen"))
        self.hf.setChecked(settings.read_headers_footers)
        f.addRow("", self.hf)
        self.cleanup = QCheckBox(tr("Text nach dem Import automatisch bereinigen"))
        self.cleanup.setChecked(settings.cleanup_enabled)
        f.addRow("", self.cleanup)
        self.c_ws = QCheckBox(tr("Überflüssige Leerzeichen entfernen"))
        self.c_bl = QCheckBox(tr("Wiederholte Leerzeilen reduzieren"))
        self.c_hy = QCheckBox(tr("Silbentrennungen aus PDFs reparieren"))
        self.c_jl = QCheckBox(tr("Zeilenumbrüche innerhalb eines Satzes zusammenführen"))
        self.c_uc = QCheckBox(tr("Unicode-Sonderzeichen normalisieren"))
        for cb, val in ((self.c_ws, settings.cleanup_whitespace), (self.c_bl, settings.cleanup_blank_lines), (self.c_hy, settings.cleanup_hyphenation),
                        (self.c_jl, settings.cleanup_join_lines), (self.c_uc, settings.cleanup_unicode)):
            cb.setChecked(val)
            f.addRow("    ", cb)
        self.lo_path = QLineEdit(settings.libreoffice_path)
        self.lo_path.setPlaceholderText(tr("automatisch"))
        f.addRow(tr("LibreOffice (für .doc):"), self._browse_row(self.lo_path))
        self.tess_path = QLineEdit(settings.tesseract_path)
        self.tess_path.setPlaceholderText(tr("automatisch"))
        f.addRow("Tesseract (OCR):", self._browse_row(self.tess_path))
        st = tool_status(settings)
        lbl = QLabel("\n".join(st))
        lbl.setObjectName("hint")
        lbl.setWordWrap(True)
        f.addRow(tr("Gefunden:"), lbl)
        tabs.addTab(w, tr("Import"))

        # Sprache/Pausen
        w = QWidget()
        f = QFormLayout(w)
        self.p_sent = self._spin(0, 3000, settings.pause_sentence_ms, " ms")
        self.p_par = self._spin(0, 5000, settings.pause_paragraph_ms, " ms")
        self.p_head = self._spin(0, 8000, settings.pause_heading_ms, " ms")
        f.addRow(tr("Pause zwischen Sätzen:"), self.p_sent)
        f.addRow(tr("Pause zwischen Absätzen:"), self.p_par)
        f.addRow(tr("Pause um Überschriften:"), self.p_head)
        self.lex = QCheckBox(tr("Aussprachewörterbuch anwenden"))
        self.lex.setChecked(settings.use_lexicon)
        f.addRow("", self.lex)
        tabs.addTab(w, tr("Sprache && Pausen"))

        # GPU / Technik
        w = QWidget()
        f = QFormLayout(w)
        gpus = sysinfo.query_nvidia_gpus()
        gpu_txt = "\n".join(tr("{name} – {gb:.0f} GB VRAM – Treiber {driver}", name=g.name, gb=g.memory_total_mb / 1024, driver=g.driver)
                            for g in gpus) or tr("Keine NVIDIA-GPU gefunden")
        f.addRow(tr("Erkannte GPU:"), QLabel(gpu_txt))
        ei = engine_info or {}
        f.addRow("CUDA:", QLabel(f"{tr('verfügbar') if ei.get('cuda_available') else (tr('nicht verfügbar') if ei else tr('noch nicht geprüft'))} {ei.get('cuda_version') or ''}"))
        f.addRow(tr("Verwendetes Device:"), QLabel(str(ei.get("device", tr("– (wird beim ersten Laden ermittelt)")))))
        f.addRow(tr("TTS-Engine:"), QLabel(str(ei.get("engine", "–"))))
        f.addRow(tr("Präzision:"), QLabel(str(ei.get("precision", "–"))))
        self.device = QComboBox()
        self.device.addItem(tr("Automatisch (GPU, falls verfügbar)"), "auto")
        self.device.addItem("GPU (CUDA)", "cuda")
        self.device.addItem(tr("CPU (sehr langsam)"), "cpu")
        self.device.setCurrentIndex(max(0, self.device.findData(settings.device)))
        f.addRow(tr("Device:"), self.device)
        self.precision = QComboBox()
        self.precision.addItem(tr("Automatisch (BF16 auf RTX 30xx/40xx)"), "auto")
        self.precision.addItem("BF16", "bf16")
        self.precision.addItem("FP16", "fp16")
        self.precision.addItem(tr("FP32 (mehr VRAM, langsamer)"), "fp32")
        self.precision.setCurrentIndex(max(0, self.precision.findData(settings.precision)))
        f.addRow(tr("Präzision:"), self.precision)
        self.batch = self._spin(1, 16, settings.batch_size, "")
        self.batch.setToolTip(tr("Anzahl Textabschnitte, die gleichzeitig auf der GPU erzeugt werden. Höher = schneller, braucht mehr VRAM."))
        f.addRow(tr("Stapelgröße (GPU):"), self.batch)
        self.chunk = self._spin(120, 600, settings.max_chunk_chars, tr(" Zeichen"))
        self.chunk.setToolTip(tr("Maximale Länge eines TTS-Abschnitts. Kürzer = stabiler, länger = flüssigere Satzmelodie."))
        f.addRow(tr("Max. Abschnittslänge:"), self.chunk)
        tabs.addTab(w, tr("GPU && Technik"))

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Übernehmen"))
        bb.button(QDialogButtonBox.Cancel).setText(tr("Abbrechen"))
        v.addWidget(bb)
        bb.accepted.connect(self.apply)
        bb.rejected.connect(self.reject)
        apply_titlebar(self)

    def _spin(self, lo, hi, val, suffix) -> QSpinBox:
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setValue(int(val))
        s.setSuffix(suffix)
        return s

    def _browse_row(self, edit: QLineEdit) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        b = QPushButton("…")
        b.setFixedWidth(32)
        b.clicked.connect(lambda: self._browse(edit))
        h.addWidget(edit, 1)
        h.addWidget(b)
        return w

    def _browse(self, edit: QLineEdit) -> None:
        f, _ = QFileDialog.getOpenFileName(self, tr("Programm wählen"), "", tr("Programme (*.exe);;Alle Dateien (*.*)") if sys.platform == "win32" else tr("Alle Dateien (*)"))
        if f:
            edit.setText(f)

    def apply(self) -> None:
        s = self.s
        old = (s.device, s.precision)
        s.ui_language = self.lang_picker.code()
        s.theme = self.theme.currentData()
        s.show_tray_icon = self.show_tray.isChecked()
        s.tray_on_close = self.tray_close.isChecked()
        s.extra["minimize_to_tray"] = self.tray_min.isChecked()
        s.notify_when_done = self.notify.isChecked()
        s.ocr_enabled = self.ocr.isChecked()
        s.recursive = self.recursive.isChecked()
        s.read_headers_footers = self.hf.isChecked()
        s.cleanup_enabled = self.cleanup.isChecked()
        s.cleanup_whitespace = self.c_ws.isChecked()
        s.cleanup_blank_lines = self.c_bl.isChecked()
        s.cleanup_hyphenation = self.c_hy.isChecked()
        s.cleanup_join_lines = self.c_jl.isChecked()
        s.cleanup_unicode = self.c_uc.isChecked()
        s.libreoffice_path = self.lo_path.text().strip()
        s.tesseract_path = self.tess_path.text().strip()
        s.pause_sentence_ms = self.p_sent.value()
        s.pause_paragraph_ms = self.p_par.value()
        s.pause_heading_ms = self.p_head.value()
        s.use_lexicon = self.lex.isChecked()
        s.device = self.device.currentData()
        s.precision = self.precision.currentData()
        s.batch_size = self.batch.value()
        s.max_chunk_chars = self.chunk.value()
        self.engine_settings_changed = old != (s.device, s.precision)
        s.save()
        self.accept()
