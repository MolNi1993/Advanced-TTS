"""Auswahl der Oberflächensprache als einklappbarer Bereich (standardmäßig eingeklappt)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from ..i18n import LANGUAGE_NAMES_DE, UI_LANGUAGES, N_, native_name, tr

# Texte für die Extraktion markieren (die Sprachnamen in der jeweils eingestellten Sprache)
_NAMES = LANGUAGE_NAMES_DE
N_("Deutsch")
N_("Englisch")
N_("Chinesisch (Mandarin)")
N_("Hindi")
N_("Spanisch")
N_("Französisch")
N_("Arabisch (Hocharabisch)")
N_("Bengalisch")
N_("Portugiesisch")
N_("Russisch")
N_("Urdu")


class LanguagePicker(QWidget):
    """Kopfzeile „▸ Sprache der Benutzeroberfläche: Deutsch“, darunter die Liste (eingeklappt)."""

    changed = Signal(str)

    def __init__(self, current: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._code = current
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.header = QToolButton()
        self.header.setCheckable(True)
        self.header.setChecked(False)
        self.header.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.header.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.header.setAutoRaise(True)
        self.header.setStyleSheet("QToolButton { text-align: left; font-weight: 600; padding: 4px 2px; }")
        self.header.toggled.connect(self._toggle)
        lay.addWidget(self.header)
        self.list = QListWidget()
        self.list.setVisible(False)
        self.list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        for code, native in UI_LANGUAGES:
            local = tr(_NAMES[code])
            label = native if local == native else f"{native}  –  {local}"
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, code)
            self.list.addItem(it)
            if code == current:
                self.list.setCurrentItem(it)
        rows = self.list.count()
        self.list.setFixedHeight(min(rows, 11) * (self.list.sizeHintForRow(0) + 2) + 6)
        self.list.currentItemChanged.connect(self._picked)
        lay.addWidget(self.list)
        self._update_header()

    def code(self) -> str:
        return self._code

    def _toggle(self, on: bool) -> None:
        self.list.setVisible(on)
        self._update_header()

    def _picked(self, it: QListWidgetItem | None, _prev=None) -> None:
        if it is None:
            return
        self._code = it.data(Qt.UserRole)
        self._update_header()
        self.changed.emit(self._code)

    def _update_header(self) -> None:
        self.header.setArrowType(Qt.DownArrow if self.header.isChecked() else (Qt.LeftArrow if self.layoutDirection() == Qt.RightToLeft else Qt.RightArrow))
        self.header.setText(tr("Sprache der Benutzeroberfläche: {name}", name=native_name(self._code)))
