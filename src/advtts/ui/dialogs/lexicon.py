"""Aussprachewörterbuch bearbeiten."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ...i18n import N_, tr
from ...text.lexicon import Lexicon, LexiconEntry
from ...text.normalize import normalize
from ..theme import apply_titlebar

LANGS = [(N_("Beide"), "both"), (N_("Deutsch"), "de"), (N_("Englisch"), "en")]


class LexiconDialog(QDialog):
    def __init__(self, parent, lexicon: Lexicon):
        super().__init__(parent)
        self.lexicon = lexicon
        self.setWindowTitle(tr("Aussprachewörterbuch"))
        self.resize(860, 520)
        v = QVBoxLayout(self)
        info = QLabel(tr(
            "Hier legen Sie fest, wie bestimmte Wörter, Namen oder Abkürzungen gesprochen werden sollen. "
            "Beispiel: „{original}“ → „{spoken}“. Regeln können nur für Deutsch, nur für Englisch oder für beide gelten.",
            original="ADV", spoken="A De Fau",
        ))
        info.setWordWrap(True)
        v.addWidget(info)
        h = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Suchen …"))
        h.addWidget(self.search, 1)
        v.addLayout(h)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr("Aktiv"), tr("Original"), tr("Aussprache"), tr("Sprache"), tr("Groß/Klein beachten"),
                                              tr("Nur ganzes Wort")])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        # Spalten mit Kontrollkästchen mindestens so breit wie ihre (fett gesetzte, übersetzte) Überschrift
        from PySide6.QtGui import QFontMetrics

        bold = self.table.horizontalHeader().font()
        bold.setBold(True)
        fm = QFontMetrics(bold)
        for c, floor in ((0, 60), (3, 130), (4, 60), (5, 60)):
            item = self.table.horizontalHeaderItem(c)
            hdr_w = fm.horizontalAdvance(item.text() if item else "") + 44
            hh.setSectionResizeMode(c, QHeaderView.Interactive)
            self.table.setColumnWidth(c, max(hdr_w, floor))
        v.addWidget(self.table, 1)
        bl = QHBoxLayout()
        self.btn_add = QPushButton(tr("Hinzufügen"))
        self.btn_del = QPushButton(tr("Löschen"))
        bl.addWidget(self.btn_add)
        bl.addWidget(self.btn_del)
        v.addLayout(bl)
        bl = QHBoxLayout()
        bl.addWidget(QLabel(tr("Test:")))
        self.test_in = QLineEdit()
        self.test_in.setPlaceholderText(tr("Beispielsatz eingeben …"))
        self.test_lang = QComboBox()
        self.test_lang.addItem(tr("Deutsch"), "de")
        self.test_lang.addItem(tr("Englisch"), "en")
        bl.addWidget(self.test_in, 2)
        bl.addWidget(self.test_lang)
        v.addLayout(bl)
        self.test_out = QLabel("")
        self.test_out.setWordWrap(True)
        self.test_out.setObjectName("hint")
        self.test_out.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.test_out)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText(tr("Speichern"))
        bb.button(QDialogButtonBox.Cancel).setText(tr("Abbrechen"))
        v.addWidget(bb)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        self.btn_add.clicked.connect(lambda: self._add_row(LexiconEntry("", "", "both"), edit=True))
        self.btn_del.clicked.connect(self._delete)
        self.search.textChanged.connect(self._filter)
        self.test_in.textChanged.connect(self._test)
        self.test_lang.currentIndexChanged.connect(self._test)
        self.table.itemChanged.connect(lambda *_: self._test())
        for e in lexicon.entries:
            self._add_row(e)
        apply_titlebar(self)

    def _add_row(self, e: LexiconEntry, edit: bool = False) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        chk = QTableWidgetItem()
        chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        chk.setCheckState(Qt.Checked if e.enabled else Qt.Unchecked)
        chk.setData(Qt.UserRole, e.id)
        self.table.setItem(r, 0, chk)
        self.table.setItem(r, 1, QTableWidgetItem(e.original))
        self.table.setItem(r, 2, QTableWidgetItem(e.replacement))
        cmb = QComboBox()
        for label, val in LANGS:
            cmb.addItem(tr(label), val)
        cmb.setCurrentIndex(max(0, cmb.findData(e.lang)))
        cmb.currentIndexChanged.connect(lambda *_: self._test())
        self.table.setCellWidget(r, 3, cmb)
        for c, val in ((4, e.case_sensitive), (5, e.whole_word)):
            it = QTableWidgetItem()
            it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            it.setCheckState(Qt.Checked if val else Qt.Unchecked)
            self.table.setItem(r, c, it)
        if edit:
            self.table.setCurrentCell(r, 1)
            self.table.editItem(self.table.item(r, 1))

    def _delete(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)
        self._test()

    def _entries(self) -> list[LexiconEntry]:
        out = []
        for r in range(self.table.rowCount()):
            orig = (self.table.item(r, 1).text() if self.table.item(r, 1) else "").strip()
            rep = (self.table.item(r, 2).text() if self.table.item(r, 2) else "").strip()
            if not orig:
                continue
            out.append(
                LexiconEntry(
                    original=orig,
                    replacement=rep,
                    lang=self.table.cellWidget(r, 3).currentData(),
                    case_sensitive=self.table.item(r, 4).checkState() == Qt.Checked,
                    whole_word=self.table.item(r, 5).checkState() == Qt.Checked,
                    enabled=self.table.item(r, 0).checkState() == Qt.Checked,
                    id=self.table.item(r, 0).data(Qt.UserRole) or LexiconEntry("", "").id,
                )
            )
        return out

    def _filter(self, text: str) -> None:
        t = text.lower()
        for r in range(self.table.rowCount()):
            o = (self.table.item(r, 1).text() if self.table.item(r, 1) else "").lower()
            p = (self.table.item(r, 2).text() if self.table.item(r, 2) else "").lower()
            self.table.setRowHidden(r, bool(t) and t not in o and t not in p)

    def _test(self) -> None:
        txt = self.test_in.text()
        if not txt:
            self.test_out.setText("")
            return
        lang = self.test_lang.currentData()
        tmp = Lexicon.__new__(Lexicon)
        tmp.entries = self._entries()
        tmp._compiled = {}
        import threading

        tmp._lock = threading.Lock()
        self.test_out.setText(tr("Wird gesprochen als: {spoken}", spoken=normalize(tmp.apply(txt, lang), lang)))

    def save(self) -> None:
        self.lexicon.set_entries(self._entries())
        self.accept()
