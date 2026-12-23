"""Eigene Stimme aus einer lokalen Referenzaufnahme anlegen (Voice Cloning, optional)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ... import APP_NAME, langs, paths
from ...audio.encode import find_ffmpeg
from ...i18n import tr
from ...proc import hidden_popen_kwargs
from ...tts import catalog
from ..theme import apply_titlebar


class VoiceCloneDialog(QDialog):
    def __init__(self, parent, main_window):
        super().__init__(parent)
        self.mw = main_window
        self.setWindowTitle(tr("Eigene Stimme hinzufügen"))
        self.resize(620, 420)
        v = QVBoxLayout(self)
        info = QLabel(tr(
            "Qwen3-TTS kann eine Stimme aus einer kurzen, sauberen Referenzaufnahme (5–15 Sekunden, eine Person, "
            "ohne Musik/Hall) nachbilden. Die Aufnahme bleibt lokal auf diesem Computer.\n"
            "Für beste Qualität den exakt gesprochenen Text der Aufnahme eintragen. "
            "Bitte nur Aufnahmen verwenden, für die Sie die Erlaubnis der sprechenden Person haben."
        ))
        info.setWordWrap(True)
        v.addWidget(info)
        f = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr("z. B. Meine Stimme"))
        f.addRow(tr("Name:"), self.name)
        self.lang = QComboBox()
        for code in langs.sorted_codes():
            if code in catalog.engine_languages("qwen3"):
                self.lang.addItem(langs.name(code), code)
        f.addRow(tr("Sprache:"), self.lang)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        self.file = QLineEdit()
        self.btn_file = QPushButton(tr("Durchsuchen …"))
        h.addWidget(self.file, 1)
        h.addWidget(self.btn_file)
        f.addRow(tr("Aufnahme (WAV/MP3/FLAC):"), w)
        self.transcript = QPlainTextEdit()
        self.transcript.setPlaceholderText(tr("Genau der Text, der in der Aufnahme gesprochen wird (optional, aber empfohlen)"))
        self.transcript.setFixedHeight(90)
        f.addRow(tr("Transkript:"), self.transcript)
        self.desc = QLineEdit()
        self.desc.setPlaceholderText(tr("Kurze Beschreibung (optional)"))
        f.addRow(tr("Beschreibung:"), self.desc)
        v.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Stimme anlegen"))
        bb.button(QDialogButtonBox.Cancel).setText(tr("Abbrechen"))
        v.addWidget(bb)
        bb.accepted.connect(self.create)
        bb.rejected.connect(self.reject)
        self.btn_file.clicked.connect(self.browse)
        apply_titlebar(self)

    def browse(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, tr("Referenzaufnahme wählen"), str(Path.home()), tr("Audio (*.wav *.mp3 *.flac *.ogg *.m4a)"))
        if f:
            self.file.setText(f)
            if not self.name.text():
                self.name.setText(Path(f).stem)

    def create(self) -> None:
        import soundfile as sf

        name = self.name.text().strip()
        src = Path(self.file.text().strip())
        if not name or not src.is_file():
            QMessageBox.warning(self, APP_NAME, tr("Bitte Namen und eine vorhandene Audiodatei angeben."))
            return
        vid = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_").lower() or "stimme"
        dest = paths.voices_dir() / vid
        n = 2
        while dest.exists():
            dest = paths.voices_dir() / f"{vid}_{n}"
            n += 1
        dest.mkdir(parents=True)
        ref = dest / "ref.wav"
        try:
            ff = find_ffmpeg()
            if ff:
                res = subprocess.run(
                    [str(ff), "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", "24000", "-t", "30", str(ref)],
                    capture_output=True, timeout=120, **hidden_popen_kwargs(),
                )
                if res.returncode != 0:
                    raise RuntimeError(res.stderr.decode("utf-8", "replace")[-500:])
            else:
                data, sr = sf.read(str(src), dtype="float32", always_2d=True)
                sf.write(str(ref), data.mean(axis=1)[: sr * 30], sr)
            info = sf.info(str(ref))
            dur = info.frames / info.samplerate
            if dur < 2.5:
                raise RuntimeError(tr("Die Aufnahme ist zu kurz ({dur:.1f} s). Bitte mindestens 5 Sekunden verwenden.", dur=dur))
        except Exception as e:  # noqa: BLE001
            shutil.rmtree(dest, ignore_errors=True)
            QMessageBox.warning(self, APP_NAME, tr("Die Aufnahme konnte nicht verarbeitet werden:\n{error}", error=e))
            return
        meta = {
            "name": name,
            "lang": self.lang.currentData(),
            "description": self.desc.text().strip() or tr("Eigene Stimme ({dur:.0f} s Referenz)", dur=dur),
            "ref_audio": "ref.wav",
            "ref_text": self.transcript.toPlainText().strip(),
        }
        (dest / "voice.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        QMessageBox.information(self, APP_NAME, tr("Die Stimme „{name}“ wurde angelegt und steht in der Stimmauswahl bereit.", name=name))
        self.accept()
