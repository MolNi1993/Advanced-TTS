"""Hilfe → Debug-Protokolle."""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QFont, QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
)

from ..flow import flow_widget
from ... import APP_NAME, paths
from ...i18n import tr
from ...logsetup import current_log_path, delete_old_logs, list_logs
from ..theme import apply_titlebar


class LogsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Debug-Protokolle"))
        self.resize(1000, 620)
        v = QVBoxLayout(self)
        sp = QSplitter()
        self.list = QListWidget()
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(9)
        self.view.setFont(f)
        sp.addWidget(self.list)
        sp.addWidget(self.view)
        sp.setSizes([300, 700])
        v.addWidget(sp, 1)
        self.b_open = QPushButton(tr("Log öffnen"))
        self.b_folder = QPushButton(tr("Log-Ordner öffnen"))
        self.b_export = QPushButton(tr("Speichern/Exportieren …"))
        self.b_delete = QPushButton(tr("Alte Logs löschen"))
        self.b_refresh = QPushButton(tr("Aktualisieren"))
        self.b_close = QPushButton(tr("Schließen"))
        v.addWidget(flow_widget(self.b_open, self.b_folder, self.b_export, self.b_delete, self.b_refresh, self.b_close))
        self.list.currentItemChanged.connect(self._show)
        self.b_open.clicked.connect(lambda: self._sel() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._sel()))))
        self.b_folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.logs_dir()))))
        self.b_export.clicked.connect(self._export)
        self.b_delete.clicked.connect(self._delete)
        self.b_refresh.clicked.connect(self._fill)
        self.b_close.clicked.connect(self.close)
        self._fill()
        apply_titlebar(self)

    def _fill(self) -> None:
        self.list.clear()
        cur = current_log_path()
        for p in list_logs():
            ts = datetime.fromtimestamp(p.stat().st_mtime).strftime("%d.%m.%Y %H:%M")
            kb = p.stat().st_size / 1024
            if cur and p == cur:
                label = tr("{name}  ({kb:.0f} KB, {time})  ← aktuell", name=p.name, kb=kb, time=ts)
            else:
                label = tr("{name}  ({kb:.0f} KB, {time})", name=p.name, kb=kb, time=ts)
            it = QListWidgetItem(label)
            it.setData(256, str(p))
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _sel(self) -> Path | None:
        it = self.list.currentItem()
        return Path(it.data(256)) if it else None

    def _show(self, *_):
        p = self._sel()
        if p and p.exists():
            try:
                data = p.read_text(encoding="utf-8", errors="replace")
                if len(data) > 2_000_000:
                    data = tr("… (gekürzt, nur die letzten 2 MB) …") + "\n" + data[-2_000_000:]
                self.view.setPlainText(data)
                self.view.moveCursor(QTextCursor.MoveOperation.End)
            except OSError as e:
                self.view.setPlainText(str(e))

    def _export(self) -> None:
        p = self._sel()
        if not p:
            return
        dest, _ = QFileDialog.getSaveFileName(self, tr("Log speichern"), str(Path.home() / "Desktop" / p.name), tr("Textdateien (*.txt)"))
        if dest:
            shutil.copy2(p, dest)

    def _delete(self) -> None:
        if QMessageBox.question(self, APP_NAME, tr("Alle Protokolle außer dem aktuellen löschen?")) == QMessageBox.Yes:
            n = delete_old_logs(0)
            QMessageBox.information(self, APP_NAME, tr("{n} Protokoll(e) gelöscht.", n=n))
            self._fill()
