"""Sprachauswahl beim ersten Start. Die Texte wechseln sofort in die markierte Sprache."""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from .. import APP_NAME
from ..i18n import RTL, UI_LANGUAGES, N_, font_families, tr_for

TITLE = N_("Sprache wählen")
HINT = N_("Sie können die Sprache später unter „Extras → Einstellungen → Allgemein“ ändern.")
NEXT = N_("Weiter")


class LanguageDialog(QDialog):
    def __init__(self, current: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(APP_NAME)
        self.resize(420, 560)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 22, 24, 20)
        v.setSpacing(12)
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 15pt; font-weight: 600;")
        v.addWidget(self.title)
        self.list = QListWidget()
        self.list.setStyleSheet("QListWidget::item { padding: 6px 8px; }")
        for code, native in sorted(UI_LANGUAGES, key=lambda x: (x[0] != current)):
            it = QListWidgetItem(native)
            it.setData(Qt.UserRole, code)
            self.list.addItem(it)
        v.addWidget(self.list, 1)
        self.hint = QLabel()
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.hint.setMinimumHeight(40)
        v.addWidget(self.hint)
        row = QHBoxLayout()
        row.addStretch(1)
        self.btn = QPushButton()
        self.btn.setObjectName("primary")
        self.btn.setDefault(True)
        self.btn.clicked.connect(self.accept)
        row.addWidget(self.btn)
        v.addLayout(row)
        self.list.currentItemChanged.connect(lambda *_: self._retranslate())
        self.list.itemDoubleClicked.connect(lambda *_: self.accept())
        self.list.setCurrentRow(0)

    def code(self) -> str:
        return self.list.currentItem().data(Qt.UserRole)

    def _retranslate(self) -> None:
        code = self.code()
        self.setLayoutDirection(Qt.RightToLeft if code in RTL else Qt.LeftToRight)
        if sys.platform == "win32":
            font = QFont(self.font())
            font.setFamilies(font_families(code))
            for w in (self.title, self.hint, self.btn):
                w.setFont(font)
        self.title.setText(tr_for(code, TITLE))
        self.hint.setText(tr_for(code, HINT))
        self.btn.setText(tr_for(code, NEXT))
