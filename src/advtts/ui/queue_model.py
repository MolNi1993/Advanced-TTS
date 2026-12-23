"""Tabellenmodell der Warteschlange mit Fortschrittsbalken-Delegate."""
from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QStyleOptionProgressBar

from .. import langs
from ..i18n import N_, bidi_safe, tr
from ..jobs import model as M
from ..jobs.model import JobItem

# Spaltenköpfe und Sprachbezeichnungen: angezeigt wird tr(…)
COLUMNS = [N_("Datei"), N_("Format"), N_("Status"), N_("Sprache"), N_("Fortschritt"), N_("Audiodauer"), N_("Ergebnis")]
COL_PROGRESS = 4


def fmt_duration(seconds: float) -> str:
    if seconds <= 0:
        return ""
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class QueueModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items: list[JobItem] = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return tr(COLUMNS[section])
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        it = self.items[index.row()]
        c = index.column()
        if role == Qt.DisplayRole:
            if c == 0:
                return it.display_name
            if c == 1:
                return it.fmt.upper()
            if c == 2:
                return tr(it.status)
            if c == 3:
                return langs.label(it.lang)
            if c == 4:
                if it.chunks_total:
                    return bidi_safe(f"{it.chunks_done} / {it.chunks_total}")
                return ""
            if c == 5:
                if it.audio_seconds:
                    return fmt_duration(it.audio_seconds)
                if it.est_audio_seconds:
                    return "≈ " + fmt_duration(it.est_audio_seconds)
                return ""
            if c == 6:
                if it.status == M.ERROR:
                    return it.error
                if it.outputs:
                    return ", ".join(p.name for p in it.outputs)
                if it.warnings:
                    return it.warnings[0]
                return ""
        if role == Qt.UserRole:
            return it
        if role == Qt.ToolTipRole:
            tip = [str(it.source) if it.source else tr("Direkte Texteingabe")]
            if it.error:
                tip.append(tr("Fehler: {error}", error=it.error))
            tip += [tr("Hinweis: {text}", text=w) for w in it.warnings]
            tip += [tr("Ausgabe: {path}", path=str(p)) for p in it.outputs]
            return "\n".join(tip)
        if role == Qt.ForegroundRole and c in (2, 6):
            if it.status == M.ERROR:
                return QColor("#d13438")
            if it.status == M.DONE:
                return QColor("#107c10") if not _dark() else QColor("#6ccb5f")
        return None

    # ------------------------------------------------------------ Änderungen
    def add(self, items: list[JobItem]) -> None:
        if not items:
            return
        self.beginInsertRows(QModelIndex(), len(self.items), len(self.items) + len(items) - 1)
        self.items.extend(items)
        self.endInsertRows()

    def remove_rows(self, rows: list[int]) -> None:
        for r in sorted(set(rows), reverse=True):
            self.beginRemoveRows(QModelIndex(), r, r)
            del self.items[r]
            self.endRemoveRows()

    def clear(self) -> None:
        self.beginResetModel()
        self.items.clear()
        self.endResetModel()

    def refresh(self, item: JobItem) -> None:
        try:
            r = self.items.index(item)
        except ValueError:
            return
        self.dataChanged.emit(self.index(r, 0), self.index(r, len(COLUMNS) - 1))

    def row_of(self, item: JobItem) -> int:
        try:
            return self.items.index(item)
        except ValueError:
            return -1


def _dark() -> bool:
    app = QApplication.instance()
    return bool(app and app.palette().window().color().lightness() < 128)


class ProgressDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        it: JobItem = index.data(Qt.UserRole)
        if it is None or (it.chunks_total == 0 and it.status not in M.FINAL_STATES):
            return super().paint(painter, option, index)
        opt = QStyleOptionProgressBar()
        opt.rect = option.rect.adjusted(4, 4, -4, -4)
        opt.minimum = 0
        opt.maximum = 1000
        opt.progress = int(it.fraction * 1000) if it.status != M.ERROR else 0
        opt.text = index.data(Qt.DisplayRole) or (tr("100 %") if it.status == M.DONE else "")
        opt.textVisible = True
        opt.state = option.state | QStyle.State_Horizontal  # ohne diese Angabe füllt sich der Balken von unten nach oben
        opt.direction = option.direction
        QApplication.style().drawControl(QStyle.CE_ProgressBar, opt, painter)
