"""Hauptfenster."""
from __future__ import annotations

import logging
import os
import shutil
import sys
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QSystemTrayIcon,
    QTableView,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_VERSION, langs, paths
from ..i18n import N_, fmt_num, tr
from ..jobs import model as M
from ..jobs.model import JobItem
from ..jobs.processor import CPU_WARNING, default_output_dir
from ..remote import inbox
from ..settings import Settings
from ..text.cleanup import CleanupOptions, clean_text
from ..text.extract import SUPPORTED_EXTENSIONS, extract_document, is_supported
from ..text.lexicon import Lexicon
from ..tts import catalog, runtime
from ..tts.client import WorkerClient
from . import player, tray
from .flow import DialogFitter, flow_widget
from .controllers import ProcessingController, TaskRunner, synth_preview
from .opener import open_path
from .queue_model import COL_PROGRESS, ProgressDelegate, QueueModel, fmt_duration
from .theme import apply_theme, apply_titlebar, system_theme_label

log = logging.getLogger(__name__)

def icon_path() -> Path:
    return paths.assets_dir() / "icon" / "app.ico" if sys.platform == "win32" else paths.assets_dir() / "icon" / "app_256.png"


def app_icon() -> QIcon:
    ico = QIcon()
    d = paths.assets_dir() / "icon"
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        p = d / f"app_{size}.png"
        if p.exists():
            ico.addFile(str(p), QSize(size, size))
    if ico.isNull() and (d / "app.ico").exists():
        ico = QIcon(str(d / "app.ico"))
    return ico


class DropArea(QWidget):
    """Hinweisfläche für Drag & Drop (gesamtes Fenster akzeptiert Drops)."""


def follow_text_direction(edit: QPlainTextEdit) -> None:
    """Arabischen und Urdu-Text rechtsbündig zeigen, alles andere linksbündig – unabhängig von der Oberfläche."""
    from ..text.langdetect import script_counts

    def update():
        counts = script_counts(edit.toPlainText()[:2000])
        want = Qt.AlignRight if counts["arabic"] > sum(counts.values()) / 2 else Qt.AlignLeft
        opt = edit.document().defaultTextOption()
        if opt.alignment() != want:
            opt.setAlignment(want)
            edit.document().setDefaultTextOption(opt)

    edit.document().contentsChanged.connect(update)  # kommt auch, wenn die Signale des Feldes gesperrt sind


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings, app: QApplication):
        super().__init__()
        self.s = settings
        self.app = app
        self._dialog_fitter = DialogFitter(app)
        app.installEventFilter(self._dialog_fitter)
        self.lexicon = Lexicon()
        self.client = WorkerClient()
        self.ctrl = ProcessingController(self.client, self.lexicon, self)
        self.queue = QueueModel(self)
        self._really_quit = False
        self._preview_item: JobItem | None = None
        self._preview_dirty = False
        self._engine_info: dict = {}
        self._tasks: list[TaskRunner] = []
        self._batch_items: list[JobItem] = []
        self._auto_items: list[JobItem] = []  # nach der laufenden Umwandlung automatisch starten (Fernzugriff)

        self.setWindowTitle(f"{APP_NAME}")
        self.setWindowIcon(app_icon())
        self.setAcceptDrops(True)
        self.resize(1320, 860)
        self.setMinimumSize(560, 560)

        self._build_menu()
        self._build_ui()
        self._build_tray()
        self._connect()
        self._load_settings_into_ui()
        self.refresh_engine_and_voices()
        self._update_controls()

        from ..remote.bridge import RemoteBridge

        self.remote = RemoteBridge(self)
        self.remote.changed.connect(self._remote_changed)
        self._remote_changed()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(500)
        if self.s.window_geometry:
            try:
                self.restoreGeometry(bytes.fromhex(self.s.window_geometry))
            except Exception:
                pass

    # ================================================================ UI-Aufbau
    def _build_menu(self) -> None:
        mb = self.menuBar()
        m_file = mb.addMenu(tr("&Datei"))
        self.act_add_files = QAction(tr("Dateien hinzufügen …"), self, shortcut=QKeySequence.Open)
        self.act_add_folder = QAction(tr("Ordner hinzufügen …"), self, shortcut="Ctrl+Shift+O")
        self.act_open_out = QAction(tr("Ausgabeordner öffnen"), self)
        self.act_quit = QAction(tr("Beenden"), self, shortcut="Ctrl+Q")
        m_file.addActions([self.act_add_files, self.act_add_folder])
        m_file.addSeparator()
        m_file.addAction(self.act_open_out)
        m_file.addSeparator()
        m_file.addAction(self.act_quit)

        m_tools = mb.addMenu(tr("&Extras"))
        self.act_models = QAction(tr("Modellverwaltung …"), self, shortcut="Ctrl+M")
        self.act_lexicon = QAction(tr("Aussprachewörterbuch …"), self, shortcut="Ctrl+L")
        self.act_voice_clone = QAction(tr("Eigene Stimme hinzufügen …"), self)
        self.act_settings = QAction(tr("Einstellungen …"), self, shortcut="Ctrl+,")
        m_tools.addActions([self.act_models, self.act_lexicon, self.act_voice_clone])
        m_tools.addSeparator()
        self.act_remote = QAction(tr("Fernzugriff (Android) …"), self, shortcut="Ctrl+R")
        m_tools.addAction(self.act_remote)
        m_tools.addAction(self.act_settings)

        m_view = mb.addMenu(tr("&Ansicht"))
        self.theme_actions = {}
        for key, label in (("system", system_theme_label()), ("light", tr("Hell")), ("dark", tr("Dunkel"))):
            a = QAction(label, self, checkable=True)
            a.triggered.connect(lambda _=False, k=key: self.set_theme(k))
            m_view.addAction(a)
            self.theme_actions[key] = a

        m_help = mb.addMenu(tr("&Hilfe"))
        m_logs = m_help.addMenu(tr("Debug-Protokolle"))
        self.act_logs_show = QAction(tr("Logs anzeigen …"), self)
        self.act_log_open = QAction(tr("Aktuelles Log öffnen"), self)
        self.act_log_folder = QAction(tr("Log-Ordner öffnen"), self)
        self.act_log_export = QAction(tr("Log speichern/exportieren …"), self)
        self.act_log_delete = QAction(tr("Alte Logs löschen …"), self)
        m_logs.addActions([self.act_logs_show, self.act_log_open, self.act_log_folder, self.act_log_export, self.act_log_delete])
        self.act_temp_clean = QAction(tr("Temporäre Dateien aufräumen …"), self)
        m_help.addAction(self.act_temp_clean)
        m_help.addSeparator()
        self.act_licenses = QAction(tr("Modelle und Lizenzen …"), self)
        self.act_about = QAction(tr("Über {app}", app=APP_NAME), self)
        m_help.addActions([self.act_licenses, self.act_about])

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(8)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        root.addWidget(split, 1)

        # ---------------------------------------------------- linke Seite: Eingabe
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        lv.addWidget(self.tabs)

        # Tab Dateien
        files_tab = QWidget()
        fv = QVBoxLayout(files_tab)
        fv.setContentsMargins(10, 10, 10, 10)
        self.btn_add_files = QPushButton(tr("Dateien hinzufügen …"))
        self.btn_add_folder = QPushButton(tr("Ordner hinzufügen …"))
        self.chk_recursive = QCheckBox(tr("Unterordner einbeziehen"))
        self.btn_remove = QPushButton(tr("Entfernen"))
        self.btn_clear = QPushButton(tr("Liste leeren"))
        self.btn_retry = QPushButton(tr("Erneut einreihen"))
        self.btn_retry.setToolTip(tr("Fertige, fehlerhafte oder abgebrochene Einträge wieder auf „Wartend“ setzen"))
        fv.addWidget(flow_widget(self.btn_add_files, self.btn_add_folder, self.chk_recursive,
                                 self.btn_retry, self.btn_remove, self.btn_clear))

        vsplit = QSplitter(Qt.Vertical)
        vsplit.setChildrenCollapsible(False)
        self.table = QTableView()
        self.table.setModel(self.queue)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setItemDelegateForColumn(COL_PROGRESS, ProgressDelegate(self.table))
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        fm = hh.fontMetrics()
        # Linux-Schriften laufen meist breiter als Segoe UI: dort schmalere Spalten, damit für den Dateinamen Platz bleibt
        widths = (60, 150, 80, 140, 90, 200) if sys.platform == "win32" else (50, 118, 70, 110, 80, 130)
        for c, w in enumerate(widths, start=1):
            hh.setSectionResizeMode(c, QHeaderView.Interactive)
            # Spaltenkopf in jeder Oberflächensprache vollständig lesbar halten
            head = str(self.queue.headerData(c, Qt.Horizontal) or "")
            self.table.setColumnWidth(c, max(w, fm.horizontalAdvance(head) + 28))
        self.drop_hint = QLabel(tr("Dateien oder Ordner hierher ziehen  ·  unterstützt: {formats}",
                                   formats=", ".join(SUPPORTED_EXTENSIONS)))
        self.drop_hint.setObjectName("hint")
        self.drop_hint.setAlignment(Qt.AlignCenter)
        tbox = QWidget()
        tl = QVBoxLayout(tbox)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(self.table, 1)
        tl.addWidget(self.drop_hint)
        vsplit.addWidget(tbox)

        prev_box = QWidget()
        pv = QVBoxLayout(prev_box)
        pv.setContentsMargins(0, 6, 0, 0)
        self.lbl_preview = QLabel(tr("Textvorschau"))
        self.lbl_preview.setObjectName("title")
        self.lbl_preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        pv.addWidget(self.lbl_preview)
        self.btn_load_preview = QPushButton(tr("Text anzeigen"))
        self.btn_load_preview.setToolTip(tr("Text der ausgewählten Datei extrahieren und anzeigen"))
        self.btn_apply_cleanup = QPushButton(tr("Bereinigung anwenden"))
        self.btn_discard_edit = QPushButton(tr("Änderungen verwerfen"))
        pv.addWidget(flow_widget(self.btn_load_preview, self.btn_apply_cleanup, self.btn_discard_edit))
        self.preview = QPlainTextEdit()
        self.preview.setPlaceholderText(tr(
            "Datei in der Liste auswählen, um den erkannten Text anzuzeigen und vor der Umwandlung zu bearbeiten.\n"
            "Zeilen mit „# “ am Anfang werden als Überschrift behandelt (längere Pause, Aufteilung nach Überschriften)."
        ))
        self.preview.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        pv.addWidget(self.preview, 1)
        self.lbl_preview_info = QLabel("")
        self.lbl_preview_info.setObjectName("hint")
        pv.addWidget(self.lbl_preview_info)
        vsplit.addWidget(prev_box)
        vsplit.setSizes([380, 300])
        fv.addWidget(vsplit, 1)
        self.tabs.addTab(files_tab, tr("Dateien && Warteschlange"))

        # Tab direkte Texteingabe
        text_tab = QWidget()
        tv = QVBoxLayout(text_tab)
        tv.setContentsMargins(10, 10, 10, 10)
        self.direct_text = QPlainTextEdit()
        self.direct_text.setPlaceholderText(tr("Text hier eingeben oder einfügen (auch sehr lange Texte) …"))
        tv.addWidget(self.direct_text, 1)
        trow = QHBoxLayout()
        trow.addWidget(QLabel(tr("Dateiname:")))
        self.direct_name = QLineEdit()
        self.direct_name.setPlaceholderText(tr("z. B. Mein Text"))
        trow.addWidget(self.direct_name, 1)
        trow.addWidget(QLabel(".mp3"))
        self.lbl_direct_count = QLabel(tr("{n} Zeichen", n=0))
        self.lbl_direct_count.setObjectName("hint")
        trow.addWidget(self.lbl_direct_count)
        self.btn_direct_queue = QPushButton(tr("Zur Warteschlange hinzufügen"))
        self.btn_direct_convert = QPushButton(tr("Jetzt umwandeln"))
        self.btn_direct_convert.setObjectName("primary")
        tv.addLayout(trow)
        tv.addWidget(flow_widget(self.btn_direct_queue, self.btn_direct_convert))
        self.tabs.addTab(text_tab, tr("Text eingeben"))
        split.addWidget(left)

        # ---------------------------------------------------- rechte Seite: Einstellungen
        right_inner = QWidget()
        rv = QVBoxLayout(right_inner)
        rv.setContentsMargins(0, 0, 4, 0)

        g_voice = QGroupBox(tr("Sprache und Stimme"))
        gl = QFormLayout(g_voice)
        gl.setLabelAlignment(Qt.AlignLeft)
        self.cmb_lang = QComboBox()
        self.cmb_lang.addItem(tr("Automatisch erkennen"), "auto")
        for code in langs.sorted_codes():
            self.cmb_lang.addItem(langs.name(code), code)
        gl.addRow(tr("Sprache:"), self.cmb_lang)
        self.cmb_engine = QComboBox()
        gl.addRow(tr("TTS-Modell:"), self.cmb_engine)
        # Je Sprache eine eigene Stimme: links die Sprache wählen, darunter ihre Stimme
        self.cmb_voice_lang = QComboBox()
        self.cmb_voice_lang.setToolTip(tr("Für jede Sprache kann eine eigene Stimme gewählt werden."))
        for code in langs.sorted_codes():
            self.cmb_voice_lang.addItem(langs.name(code), code)
        self.lbl_voice_lang = QLabel(tr("Stimme für:"))
        gl.addRow(self.lbl_voice_lang, self.cmb_voice_lang)
        self.cmb_voice = QComboBox()
        self.btn_test_voice = QToolButton(text="▶")
        self.btn_test_voice.setToolTip(tr("Stimme testen"))
        gl.addRow(tr("Stimme:"), self._hbox(self.cmb_voice, self.btn_test_voice))
        self.lbl_voice_desc = QLabel("")
        self.lbl_voice_desc.setWordWrap(True)
        self.lbl_voice_desc.setObjectName("hint")
        gl.addRow("", self.lbl_voice_desc)
        self.sld_speed = QSlider(Qt.Horizontal)
        self.sld_speed.setRange(70, 150)
        self.sld_speed.setSingleStep(5)
        self.sld_speed.setPageStep(10)
        self.lbl_speed = QLabel("1.00×")
        self.lbl_speed.setMinimumWidth(44)
        gl.addRow(tr("Geschwindigkeit:"), self._hbox(self.sld_speed, self.lbl_speed))
        self.cmb_express = QComboBox()
        self.cmb_express.addItem(tr("Ruhig / sachlich"), 0.7)
        self.cmb_express.addItem(tr("Natürlich (Standard)"), 0.9)
        self.cmb_express.addItem(tr("Lebhaft"), 1.0)
        self.lbl_express = QLabel(tr("Ausdruck:"))
        gl.addRow(self.lbl_express, self.cmb_express)
        self.btn_add_voice = QPushButton(tr("Eigene Stimme hinzufügen …"))
        gl.addRow("", self.btn_add_voice)
        rv.addWidget(g_voice)

        g_out = QGroupBox(tr("Ausgabe"))
        ol = QFormLayout(g_out)
        self.ed_outdir = QLineEdit()
        self.ed_outdir.setPlaceholderText(str(default_output_dir()))
        self.btn_outdir = QToolButton(text="…")
        self.btn_outdir.setToolTip(tr("Ausgabeordner wählen"))
        self.btn_open_outdir = QToolButton(text="📂")
        self.btn_open_outdir.setToolTip(tr("Ausgabeordner öffnen"))
        ol.addRow(tr("Ordner:"), self._hbox(self.ed_outdir, self.btn_outdir, self.btn_open_outdir))
        self.chk_next_to_source = QCheckBox(tr("Neben der Quelldatei speichern"))
        ol.addRow("", self.chk_next_to_source)
        self.cmb_bitrate = QComboBox()
        for b in (128, 192, 256, 320):
            self.cmb_bitrate.addItem(tr("{n} kbit/s", n=b), b)
        ol.addRow(tr("Bitrate:"), self.cmb_bitrate)
        self.cmb_quality = QComboBox()
        self.cmb_quality.addItem(tr("Standard (schneller)"), "standard")
        self.cmb_quality.addItem(tr("Hoch"), "high")
        self.cmb_quality.addItem(tr("Beste (langsamer)"), "best")
        ol.addRow(tr("MP3-Qualität:"), self.cmb_quality)
        self.cmb_existing = QComboBox()
        self.cmb_existing.addItem(tr("Nummer anhängen – „Name (2).mp3“"), "number")
        self.cmb_existing.addItem(tr("Überschreiben"), "overwrite")
        self.cmb_existing.addItem(tr("Datei überspringen"), "skip")
        ol.addRow(tr("Datei existiert:"), self.cmb_existing)
        self.cmb_split = QComboBox()
        self.cmb_split.addItem(tr("Eine MP3 pro Dokument"), "none")
        self.cmb_split.addItem(tr("Nach Überschriften aufteilen"), "headings")
        self.cmb_split.addItem(tr("Alle X Minuten aufteilen"), "minutes")
        self.cmb_split.addItem(tr("Alle X Zeichen aufteilen"), "chars")
        self.spn_split = QSpinBox()
        self.spn_split.setRange(1, 10_000_000)
        ol.addRow(tr("Aufteilung:"), self._hbox(self.cmb_split, self.spn_split))
        self.chk_loudnorm = QCheckBox(tr("Leichte Lautheits-Normalisierung"))
        ol.addRow("", self.chk_loudnorm)
        rv.addWidget(g_out)

        g_sys = QGroupBox(tr("System"))
        sl = QVBoxLayout(g_sys)
        self.lbl_gpu = QLabel(tr("GPU: wird ermittelt …"))
        self.lbl_gpu.setWordWrap(True)
        self.lbl_engine_state = QLabel(tr("TTS-Engine: noch nicht geladen"))
        self.lbl_engine_state.setWordWrap(True)
        self.lbl_engine_state.setObjectName("hint")
        sl.addWidget(self.lbl_gpu)
        sl.addWidget(self.lbl_engine_state)
        self.btn_models = QPushButton(tr("Modellverwaltung …"))
        sl.addWidget(self.btn_models)
        rv.addWidget(g_sys)
        rv.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(right_inner)
        scroll.setMinimumWidth(360)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for cmb in right_inner.findChildren(QComboBox):
            cmb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cmb.setMinimumContentsLength(12)
        split.addWidget(scroll)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([820, 440])
        self.main_split = split

        # ---------------------------------------------------- unten: Verarbeitung
        g_proc = QGroupBox(tr("Verarbeitung"))
        pl = QVBoxLayout(g_proc)
        self.btn_start = QPushButton("▶  " + tr("Start"))
        self.btn_start.setObjectName("primary")
        self.btn_start.setMinimumWidth(110)
        self.btn_pause = QPushButton("⏸  " + tr("Pause"))
        self.btn_cancel_item = QPushButton(tr("Aktuelle Datei abbrechen"))
        self.btn_cancel_all = QPushButton(tr("Alles abbrechen"))
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setFormat("%p %")
        self.progress.setMinimumHeight(24)
        self.progress.setMinimumWidth(120)
        pl.addWidget(flow_widget(self.btn_start, self.btn_pause, self.btn_cancel_item, self.btn_cancel_all,
                                 self.progress, stretch_last=True))
        info = QHBoxLayout()
        self.lbl_progress = QLabel(tr("Bereit."))
        self.lbl_progress.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_times = QLabel("")
        self.lbl_times.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        info.addWidget(self.lbl_progress, 1)
        info.addWidget(self.lbl_times, 0)
        pl.addLayout(info)
        root.addWidget(g_proc)

        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())
        self.btn_remote = QToolButton()
        self.btn_remote.setAutoRaise(True)
        self.btn_remote.setCursor(Qt.PointingHandCursor)
        self.statusBar().addPermanentWidget(self.btn_remote)

    @staticmethod
    def _hbox(*widgets) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        for i, x in enumerate(widgets):
            h.addWidget(x, 1 if i == 0 else 0)
        return w

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        self.tray_show = menu.addAction(tr("Fenster anzeigen"))
        self.tray_pause = menu.addAction(tr("Pause"))
        menu.addSeparator()
        self.tray_quit = menu.addAction(tr("Beenden"))
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda r: self.show_normal() if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.tray_show.triggered.connect(self.show_normal)
        self.tray_pause.triggered.connect(self.toggle_pause)
        self.tray_quit.triggered.connect(self.quit_app)
        if self.s.show_tray_icon and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    # ================================================================ Signale
    def _connect(self) -> None:
        self.act_add_files.triggered.connect(self.add_files_dialog)
        self.act_add_folder.triggered.connect(self.add_folder_dialog)
        self.act_open_out.triggered.connect(self.open_output_dir)
        self.act_quit.triggered.connect(self.quit_app)
        self.act_models.triggered.connect(self.open_models)
        self.act_lexicon.triggered.connect(self.open_lexicon)
        self.act_voice_clone.triggered.connect(self.add_voice)
        self.act_settings.triggered.connect(self.open_settings)
        self.act_remote.triggered.connect(self.open_remote)
        self.btn_remote.clicked.connect(self.open_remote)
        self.act_logs_show.triggered.connect(self.open_logs)
        self.act_log_open.triggered.connect(self.open_current_log)
        self.act_log_folder.triggered.connect(lambda: self._open_path(paths.logs_dir()))
        self.act_log_export.triggered.connect(self.export_log)
        self.act_log_delete.triggered.connect(self.delete_old_logs)
        self.act_temp_clean.triggered.connect(lambda: self.check_stale_temp(always_ask=True))
        self.act_licenses.triggered.connect(self.show_licenses)
        self.act_about.triggered.connect(self.show_about)

        self.btn_add_files.clicked.connect(self.add_files_dialog)
        self.btn_add_folder.clicked.connect(self.add_folder_dialog)
        self.btn_remove.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.clear_queue)
        self.btn_retry.clicked.connect(self.requeue_selected)
        self.table.selectionModel().selectionChanged.connect(self._selection_changed)
        self.table.doubleClicked.connect(self._open_result)
        self.table.customContextMenuRequested.connect(self._table_menu)
        self.btn_load_preview.clicked.connect(self.load_preview)
        self.btn_apply_cleanup.clicked.connect(self.apply_cleanup)
        self.btn_discard_edit.clicked.connect(self.discard_edit)
        self.preview.textChanged.connect(self._preview_changed)
        follow_text_direction(self.preview)
        follow_text_direction(self.direct_text)
        self.direct_text.textChanged.connect(lambda: self.lbl_direct_count.setText(
            tr("{n} Zeichen", n=fmt_num(len(self.direct_text.toPlainText())))))
        self.btn_direct_queue.clicked.connect(lambda: self.queue_direct_text(start=False))
        self.btn_direct_convert.clicked.connect(lambda: self.queue_direct_text(start=True))

        self.cmb_lang.currentIndexChanged.connect(self._ui_changed)
        self.cmb_engine.currentIndexChanged.connect(self._engine_changed)
        self.cmb_voice_lang.currentIndexChanged.connect(self._fill_voices)
        self.cmb_voice.currentIndexChanged.connect(self._voice_changed)
        self.sld_speed.valueChanged.connect(self._speed_changed)
        self.cmb_express.currentIndexChanged.connect(self._ui_changed)
        self.btn_test_voice.clicked.connect(self.test_voice)
        self.btn_add_voice.clicked.connect(self.add_voice)
        self.btn_outdir.clicked.connect(self.choose_outdir)
        self.btn_open_outdir.clicked.connect(self.open_output_dir)
        self.ed_outdir.editingFinished.connect(self._ui_changed)
        self.chk_next_to_source.toggled.connect(self._ui_changed)
        self.cmb_bitrate.currentIndexChanged.connect(self._ui_changed)
        self.cmb_quality.currentIndexChanged.connect(self._ui_changed)
        self.cmb_existing.currentIndexChanged.connect(self._ui_changed)
        self.cmb_split.currentIndexChanged.connect(self._split_changed)
        self.spn_split.valueChanged.connect(self._ui_changed)
        self.chk_loudnorm.toggled.connect(self._ui_changed)
        self.chk_recursive.toggled.connect(self._ui_changed)
        self.btn_models.clicked.connect(self.open_models)

        self.btn_start.clicked.connect(lambda: self.start_processing())
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_cancel_item.clicked.connect(self.cancel_current)
        self.btn_cancel_all.clicked.connect(self.cancel_all)

        self.ctrl.itemChanged.connect(self._item_changed)
        self.ctrl.statusMessage.connect(lambda m: self.statusBar().showMessage(m, 8000) if m else None)
        self.ctrl.warning.connect(self._warn)
        self.ctrl.engineInfo.connect(self._engine_info_changed)
        self.ctrl.finished.connect(self._batch_finished)

    # ================================================================ Einstellungen <-> UI
    def _set_combo(self, cmb: QComboBox, value) -> None:
        i = cmb.findData(value)
        if i >= 0:
            cmb.setCurrentIndex(i)

    def _load_settings_into_ui(self) -> None:
        widgets = [self.cmb_lang, self.cmb_bitrate, self.cmb_quality, self.cmb_existing, self.cmb_split, self.spn_split,
                   self.chk_loudnorm, self.chk_recursive, self.chk_next_to_source, self.sld_speed, self.cmb_express, self.ed_outdir]
        for w in widgets:
            w.blockSignals(True)
        self._set_combo(self.cmb_lang, self.s.language)
        self._set_combo(self.cmb_bitrate, self.s.bitrate_kbps)
        self._set_combo(self.cmb_quality, self.s.mp3_quality)
        self._set_combo(self.cmb_existing, self.s.on_existing)
        self._set_combo(self.cmb_split, self.s.split_mode)
        self._split_changed(update_value=True)
        self.chk_loudnorm.setChecked(self.s.loudness_normalize)
        self.chk_recursive.setChecked(self.s.recursive)
        self.chk_next_to_source.setChecked(self.s.output_next_to_source)
        self.sld_speed.setValue(int(round(self.s.speed * 100)))
        self.lbl_speed.setText(f"{self.s.speed:.2f}×")
        temp = float(self.s.extra.get("temperature", 0.9))
        idx = min(range(self.cmb_express.count()), key=lambda i: abs(self.cmb_express.itemData(i) - temp))
        self.cmb_express.setCurrentIndex(idx)
        self.ed_outdir.setText(self.s.output_dir)
        for w in widgets:
            w.blockSignals(False)
        for k, a in self.theme_actions.items():
            a.setChecked(k == self.s.theme)

    def _ui_changed(self, *_):
        s = self.s
        if s.language != self.cmb_lang.currentData():
            s.language = self.cmb_lang.currentData()
            self._language_changed()
        if self.cmb_engine.currentData():
            s.engine = self.cmb_engine.currentData()
        s.speed = self.sld_speed.value() / 100
        s.extra["temperature"] = float(self.cmb_express.currentData())
        s.output_dir = self.ed_outdir.text().strip()
        s.output_next_to_source = self.chk_next_to_source.isChecked()
        s.bitrate_kbps = int(self.cmb_bitrate.currentData())
        s.mp3_quality = self.cmb_quality.currentData()
        s.on_existing = self.cmb_existing.currentData()
        s.split_mode = self.cmb_split.currentData()
        if s.split_mode == "minutes":
            s.split_minutes = self.spn_split.value()
        elif s.split_mode == "chars":
            s.split_chars = self.spn_split.value()
        s.loudness_normalize = self.chk_loudnorm.isChecked()
        s.recursive = self.chk_recursive.isChecked()
        self.ed_outdir.setEnabled(not s.output_next_to_source)
        s.save()

    def _speed_changed(self, v: int):
        self.lbl_speed.setText(f"{v / 100:.2f}×")
        self._ui_changed()

    def _split_changed(self, *_args, update_value: bool = False):
        mode = self.cmb_split.currentData()
        self.spn_split.blockSignals(True)
        if mode == "minutes":
            self.spn_split.setEnabled(True)
            self.spn_split.setRange(1, 600)
            self.spn_split.setSuffix(tr(" min"))
            self.spn_split.setValue(self.s.split_minutes)
        elif mode == "chars":
            self.spn_split.setEnabled(True)
            self.spn_split.setRange(1000, 10_000_000)
            self.spn_split.setSingleStep(5000)
            self.spn_split.setSuffix(tr(" Zeichen"))
            self.spn_split.setValue(self.s.split_chars)
        else:
            self.spn_split.setEnabled(False)
            self.spn_split.setSuffix("")
        self.spn_split.blockSignals(False)
        if not update_value:
            self._ui_changed()

    # ================================================================ Engine/Stimmen
    def refresh_engine_and_voices(self) -> None:
        self.cmb_engine.blockSignals(True)
        self.cmb_engine.clear()
        for e in catalog.ENGINES.values():
            installed = any(catalog.is_installed(m) for m in catalog.models_for_engine(e.id))
            label = e.name if installed else tr("{name}  – nicht installiert", name=e.name)
            self.cmb_engine.addItem(label, e.id)
            self.cmb_engine.setItemData(self.cmb_engine.count() - 1, e.description, Qt.ToolTipRole)
        self._set_combo(self.cmb_engine, self.s.engine)
        self.cmb_engine.blockSignals(False)
        self._language_changed()

    def _engine_changed(self, *_):
        self.s.engine = self.cmb_engine.currentData()
        self._fill_voices()
        self._ui_changed()

    def voice_for(self, lang: str) -> catalog.Voice | None:
        """Stimme, mit der diese Sprache vorgelesen wird."""
        return catalog.voice_for(self.s.engine, lang, self.s.voices.get(lang, ""))

    def set_voice(self, lang: str, voice_id: str) -> None:
        self.s.voices[lang] = voice_id
        self.s.save()
        if lang == self.cmb_voice_lang.currentData():
            self._fill_voices()

    def _language_changed(self) -> None:
        """Bei fester Sprache wird nur ihre Stimme angeboten, bei automatischer Erkennung die jeder Sprache."""
        lang = self.cmb_lang.currentData()
        fixed = lang != "auto"
        self.cmb_voice_lang.blockSignals(True)
        if fixed:
            self._set_combo(self.cmb_voice_lang, lang)
        self.cmb_voice_lang.blockSignals(False)
        self.cmb_voice_lang.setEnabled(not fixed)
        self._fill_voices()

    def _voice_changed(self, *_) -> None:
        if self.cmb_voice.currentData():
            self.s.voices[self.cmb_voice_lang.currentData()] = self.cmb_voice.currentData()
            self.s.save()
        self._update_voice_desc()

    def _fill_voices(self, *_) -> None:
        engine = self.cmb_engine.currentData() or self.s.engine
        lang = self.cmb_voice_lang.currentData()
        cmb = self.cmb_voice
        cmb.blockSignals(True)
        cmb.clear()
        voices = catalog.voices_for(engine, lang)
        several = len({v.engine for v in voices}) > 1
        for v in voices:
            own = v.source == "user"
            if v.native(lang):
                label = tr("{name} · eigene", name=v.name) if own else v.name
                if several and v.engine == catalog.FALLBACK_ENGINE:
                    label += " · Libra-TTS"
            elif own:
                label = tr("{name} – Muttersprache {language} · eigene", name=v.name, language=langs.name(v.lang))
            else:
                label = tr("{name} – Muttersprache {language}", name=v.name, language=langs.name(v.lang))
            cmb.addItem(label, v.id)
            cmb.setItemData(cmb.count() - 1, v.description, Qt.ToolTipRole)
        if not voices:
            cmb.addItem(tr("(keine Stimme installiert)"), "")
        cur = catalog.voice_for(engine, lang, self.s.voices.get(lang, ""))
        cmb.setCurrentIndex(max(0, cmb.findData(cur.id) if cur else 0))
        cmb.blockSignals(False)
        edef = catalog.ENGINES.get(engine)
        cloning = bool(edef and edef.supports_cloning)
        self.btn_add_voice.setVisible(cloning)
        self.act_voice_clone.setEnabled(cloning)
        show_express = bool(edef and "expressiveness" in edef.tunables)
        self.cmb_express.setVisible(show_express)
        self.lbl_express.setVisible(show_express)
        self._update_voice_desc()

    def _update_voice_desc(self) -> None:
        lang = self.cmb_voice_lang.currentData()
        v = catalog.voice_by_id(self.cmb_voice.currentData() or "")
        if v:
            m = catalog.model_by_id(v.model)
            text = tr("{description} · Modell: {model}", description=v.description, model=m.name if m else v.model)
        elif catalog.engine_for(self.s.engine, lang) == catalog.FALLBACK_ENGINE:
            text = tr("Für {language} wird das Modell Libra-TTS benötigt (rund 1 GB). Bitte unter „Modelle“ herunterladen.",
                      language=langs.name(lang))
        else:
            text = ""
        self.lbl_voice_desc.setText(text)
        QTimer.singleShot(0, self._fit_wrapped_labels)

    def _fit_wrapped_labels(self) -> None:
        """Umbrechende Hinweistexte vollständig anzeigen (je nach Sprache unterschiedlich lang)."""
        for lab in (self.lbl_voice_desc, self.lbl_gpu):
            w = lab.width()
            h = lab.heightForWidth(w) if w > 50 else -1
            if h > 0:
                lab.setMinimumHeight(h)

    def test_voice(self, *_) -> None:
        if self.ctrl.running:
            QMessageBox.information(self, APP_NAME, tr("Der Stimmtest ist während einer laufenden Umwandlung nicht möglich."))
            return
        lang = self.cmb_voice_lang.currentData()
        v = catalog.voice_by_id(self.cmb_voice.currentData() or "")
        if v is None:
            QMessageBox.warning(self, APP_NAME, tr("Keine Stimme ausgewählt bzw. installiert. Bitte zuerst in der Modellverwaltung ein Modell installieren."))
            return
        if not runtime.status().installed:
            QMessageBox.warning(self, APP_NAME, tr("Die TTS-Laufzeit ist noch nicht installiert. Bitte die Modellverwaltung öffnen."))
            return
        btn = self.btn_test_voice
        btn.setEnabled(False)
        btn.setText("…")
        self.statusBar().showMessage(tr("Hörprobe wird erzeugt … (beim ersten Mal wird das Modell geladen)"))
        role = catalog.model_by_id(v.model).role
        task = TaskRunner(
            synth_preview, self.client, self.ctrl.busy_lock, v.engine, catalog.load_args(v.engine, self.s, [role]), v.spec,
            langs.PREVIEW[lang], lang, self.s.speed, parent=self,
        )

        def done(path):
            btn.setEnabled(True)
            btn.setText("▶")
            self.statusBar().showMessage(tr("Hörprobe wird abgespielt."), 5000)
            self._engine_info_changed({**self.client.hello, **self.client.loaded})
            player.play_wav(path)

        def failed(msg, detail):
            btn.setEnabled(True)
            btn.setText("▶")
            log.error("Stimmtest fehlgeschlagen: %s\n%s", msg, detail)
            QMessageBox.warning(self, APP_NAME, tr("Die Hörprobe konnte nicht erzeugt werden:\n{msg}", msg=msg))

        task.done.connect(done)
        task.failed.connect(failed)
        self._tasks.append(task)
        task.start()

    def _engine_info_changed(self, info: dict) -> None:
        self._engine_info.update(info)
        i = self._engine_info
        dev = i.get("device", "?")
        if str(dev).startswith("cuda"):
            dev_txt = f"GPU (CUDA {i.get('cuda_version', '')})"
        else:
            dev_txt = tr("CPU – deutlich langsamer!") if i.get("engine") in ("qwen3", "libra") else "CPU"
        eng = catalog.ENGINES.get(i.get("engine", ""), None)
        self.lbl_engine_state.setText(tr(
            "TTS-Engine: {engine}\n"
            "Device: {device} · Präzision: {precision} · PyTorch {torch}",
            engine=eng.name if eng else i.get("engine", "?"), device=dev_txt,
            precision=i.get("precision", "?"), torch=i.get("torch", "?"),
        ))
        if i.get("gpu_name"):
            self.lbl_gpu.setText(tr("GPU: {name} · {vram:.0f} GB VRAM", name=i["gpu_name"],
                                    vram=i.get("vram_total_mb", 0) / 1024))

    def show_gpu_info(self, gpus) -> None:
        if gpus:
            g = gpus[0]
            self.lbl_gpu.setText(tr("GPU: {name} · {vram:.0f} GB VRAM · Treiber {driver}", name=g.name,
                                    vram=g.memory_total_mb / 1024, driver=g.driver))
        else:
            self.lbl_gpu.setText(tr("GPU: keine NVIDIA-GPU erkannt – Sprachsynthese auf der CPU (langsam)"))
        QTimer.singleShot(0, self._fit_wrapped_labels)

    # ================================================================ Warteschlange
    def add_paths(self, paths_in: list[Path]) -> None:
        files: list[Path] = []
        skipped = 0
        for p in paths_in:
            if p.is_dir():
                it = p.rglob("*") if self.s.recursive else p.glob("*")
                for f in sorted(it, key=lambda x: str(x).lower()):
                    if f.is_file() and is_supported(f) and not f.name.startswith("~$"):
                        files.append(f)
            elif p.is_file():
                if is_supported(p):
                    files.append(p)
                else:
                    skipped += 1
        existing = {it.source.resolve() for it in self.queue.items if it.source and it.status not in M.FINAL_STATES}
        new = []
        for f in files:
            try:
                key = f.resolve()
            except OSError:
                key = f
            if key in existing:
                continue
            existing.add(key)
            new.append(JobItem(f, f.name, f.suffix.lower().lstrip(".")))
        self.queue.add(new)
        if new:
            self.statusBar().showMessage(tr("{n} Datei(en) hinzugefügt.", n=len(new)), 5000)
            log.info("%d Dateien zur Warteschlange hinzugefügt", len(new))
            self.tabs.setCurrentIndex(0)
            if len(self.queue.items) == len(new):
                self.table.selectRow(0)
        if skipped:
            self.statusBar().showMessage(tr("{n} hinzugefügt, {skipped} nicht unterstützte Datei(en) ignoriert.",
                                            n=len(new), skipped=skipped), 8000)
        if not new and not skipped and files:
            self.statusBar().showMessage(tr("Die Dateien sind bereits in der Warteschlange."), 5000)
        self._update_controls()

    def add_files_dialog(self) -> None:
        start = self.s.last_input_dir or str(Path.home())
        flt = tr("Dokumente") + " (*.txt *.pdf *.doc *.docx *.sdocx);;" + tr("Alle Dateien") + " (*.*)"
        files, _ = QFileDialog.getOpenFileNames(self, tr("Dateien auswählen"), start, flt)
        if files:
            self.s.last_input_dir = str(Path(files[0]).parent)
            self.s.save()
            self.add_paths([Path(f) for f in files])

    def add_folder_dialog(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("Ordner auswählen"), self.s.last_input_dir or str(Path.home()))
        if d:
            self.s.last_input_dir = d
            self.s.save()
            self.add_paths([Path(d)])

    def selected_items(self) -> list[JobItem]:
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        return [self.queue.items[r] for r in rows if r < len(self.queue.items)]

    def remove_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        active = set(id(x) for x in self._batch_items) if self.ctrl.running else set()
        rows = [r for r in rows if id(self.queue.items[r]) not in active or self.queue.items[r].status in M.FINAL_STATES]
        self.remove_items([self.queue.items[r] for r in rows])

    def remove_items(self, items: list[JobItem]) -> None:
        if self._preview_item is not None and self._preview_item in items:
            self._set_preview(None)
        self.queue.remove_rows([r for r in map(self.queue.row_of, items) if r >= 0])
        self._auto_items = [it for it in self._auto_items if it not in items]
        for it in items:
            if it.remote:
                inbox.discard(it.source)
        self._update_controls()

    def clear_queue(self) -> None:
        # während einer Umwandlung nur abgeschlossene Einträge entfernen
        self.remove_items([it for it in self.queue.items if not self.ctrl.running or it.status in M.FINAL_STATES])

    def requeue_selected(self) -> None:
        items = self.selected_items() or [it for it in self.queue.items if it.status in M.FINAL_STATES]
        for it in items:
            if it.status in M.FINAL_STATES:
                it.reset()
                self.queue.refresh(it)
        self._update_controls()

    def _table_menu(self, pos) -> None:
        items = self.selected_items()
        if not items:
            return
        menu = QMenu(self)
        a_prev = menu.addAction(tr("Text anzeigen/bearbeiten"))
        a_res = menu.addAction(tr("Ergebnis öffnen"))
        a_folder = menu.addAction(tr("Ausgabeordner öffnen"))
        a_src = menu.addAction(tr("Quelldatei-Ordner öffnen"))
        menu.addSeparator()
        a_retry = menu.addAction(tr("Erneut einreihen"))
        a_rm = menu.addAction(tr("Entfernen"))
        a_res.setEnabled(bool(items[0].outputs))
        a_src.setEnabled(items[0].source is not None)
        act = menu.exec(self.table.viewport().mapToGlobal(pos))
        if act == a_prev:
            self.load_preview()
        elif act == a_res and items[0].outputs:
            open_path(items[0].outputs[0])
        elif act == a_folder:
            self.open_output_dir(items[0].outputs[0].parent if items[0].outputs else None)
        elif act == a_src and items[0].source:
            self._open_path(items[0].source.parent)
        elif act == a_retry:
            self.requeue_selected()
        elif act == a_rm:
            self.remove_selected()

    def _open_result(self, index) -> None:
        it = self.queue.items[index.row()]
        if it.outputs:
            open_path(it.outputs[0])
        else:
            self.load_preview()

    # ================================================================ Vorschau
    def _selection_changed(self, *_):
        items = self.selected_items()
        it = items[0] if len(items) == 1 else None
        if it is self._preview_item:
            return
        self._commit_preview()
        self._set_preview(it, load=False)
        if it is not None and (it.text_override is not None or it.extracted_text is not None):
            self._show_item_text(it)

    def _set_preview(self, it: JobItem | None, load: bool = False) -> None:
        self._preview_item = it
        self.preview.blockSignals(True)
        self.preview.clear()
        self.preview.blockSignals(False)
        self._preview_dirty = False
        if it is None:
            self.lbl_preview.setText(tr("Textvorschau"))
            self.lbl_preview_info.setText("")
        else:
            self.lbl_preview.setText(tr("Textvorschau – {name}", name=it.display_name))
            self.lbl_preview_info.setText(tr("„Text anzeigen“ klicken, um den erkannten Text zu laden und zu bearbeiten."))
        self._update_controls()

    def _show_item_text(self, it: JobItem) -> None:
        text = it.text_override if it.text_override is not None else (it.extracted_text or "")
        self.preview.blockSignals(True)
        self.preview.setPlainText(text)
        self.preview.blockSignals(False)
        self._preview_dirty = False
        n = fmt_num(len(text))
        if it.text_override is not None:
            info = tr("{n} Zeichen · bearbeitet – dieser Text wird umgewandelt", n=n)
        else:
            info = tr("{n} Zeichen · automatisch erkannt", n=n)
        self.lbl_preview_info.setText(info)
        self._update_controls()

    def load_preview(self) -> None:
        items = self.selected_items()
        if len(items) != 1:
            return
        it = items[0]
        self._set_preview(it)
        if it.text_override is not None or it.extracted_text is not None:
            self._show_item_text(it)
            return
        if it.source is None:
            return
        self.lbl_preview_info.setText(tr("Text wird extrahiert …"))
        self.btn_load_preview.setEnabled(False)
        s = self.s

        def work():
            doc = extract_document(it.source, s)
            text = doc.to_text()
            if s.cleanup_enabled:
                text = clean_text(text, CleanupOptions.from_settings(s))
            return text, doc.warnings, doc.ocr_pages

        task = TaskRunner(work, parent=self)

        def done(res):
            text, warnings, ocr_pages = res
            it.extracted_text = text
            it.warnings = list(warnings)
            self.btn_load_preview.setEnabled(True)
            if self._preview_item is it:
                self._show_item_text(it)
                extra = []
                if ocr_pages:
                    extra.append(tr("{n} Seite(n) per OCR erkannt", n=ocr_pages))
                extra += warnings[:3]
                if extra:
                    self.lbl_preview_info.setText(self.lbl_preview_info.text() + " · " + " · ".join(extra))
            self.queue.refresh(it)

        def failed(msg, detail):
            self.btn_load_preview.setEnabled(True)
            it.status = M.ERROR
            it.error = msg
            self.queue.refresh(it)
            if self._preview_item is it:
                self.lbl_preview_info.setText(tr("Fehler: {msg}", msg=msg))

        task.done.connect(done)
        task.failed.connect(failed)
        self._tasks.append(task)
        task.start()

    def _preview_changed(self) -> None:
        if self._preview_item is not None:
            self._preview_dirty = True
            self.lbl_preview_info.setText(tr("{n} Zeichen · bearbeitet (wird beim Start übernommen)",
                                             n=fmt_num(len(self.preview.toPlainText()))))

    def _commit_preview(self) -> None:
        it = self._preview_item
        if it is not None and self._preview_dirty:
            if it.status in (M.WAITING, M.ERROR, M.CANCELLED, M.DONE, M.SKIPPED) or it not in self._batch_items:
                it.text_override = self.preview.toPlainText()
                if it.status == M.ERROR and it.error:
                    it.reset()
                self.queue.refresh(it)
            self._preview_dirty = False

    def apply_cleanup(self) -> None:
        text = self.preview.toPlainText()
        if not text.strip():
            return
        opt = CleanupOptions(True, True, True, True, True)
        self.preview.setPlainText(clean_text(text, opt))

    def discard_edit(self) -> None:
        it = self._preview_item
        if it is None:
            return
        it.text_override = None
        self._preview_dirty = False
        if it.extracted_text is not None:
            self._show_item_text(it)
        else:
            self._set_preview(it)

    # ================================================================ Direkte Eingabe
    def queue_direct_text(self, start: bool) -> None:
        text = self.direct_text.toPlainText()
        if not text.strip():
            QMessageBox.information(self, APP_NAME, tr("Bitte zuerst Text eingeben."))
            return
        name = self.direct_name.text().strip()
        if not name:
            first = " ".join(text.strip().split()[:6])
            name, ok = self._ask_text(tr("Dateiname"), tr("Name der MP3-Datei (ohne .mp3):"), first[:60] or "Text")
            if not ok or not name.strip():
                return
            self.direct_name.setText(name)
        from ..jobs.output import sanitize_filename

        clean = sanitize_filename(name)
        if clean != name:
            self.statusBar().showMessage(tr("Ungültige Zeichen im Dateinamen ersetzt: „{name}.mp3“", name=clean), 8000)
        it = self.add_text_item(clean, text)
        self.tabs.setCurrentIndex(0)
        self.table.selectRow(len(self.queue.items) - 1)
        if start:
            # „Jetzt umwandeln“: nur diesen Text umwandeln, andere wartende Einträge bleiben in der Liste
            self.start_processing(only=[it])

    def add_text_item(self, name: str, text: str) -> JobItem:
        from ..jobs.output import sanitize_filename

        clean = sanitize_filename(name)
        it = JobItem(None, tr("{name}.mp3 (Texteingabe)", name=clean), "text", text_override=text, output_name=clean)
        self.queue.add([it])
        return it

    def _ask_text(self, title: str, label: str, default: str) -> tuple[str, bool]:
        from PySide6.QtWidgets import QInputDialog

        return QInputDialog.getText(self, title, label, QLineEdit.Normal, default)

    # ================================================================ Verarbeitung
    def start_processing(self, only: list[JobItem] | None = None, interactive: bool = True) -> str:
        """Startet die Umwandlung. Liefert "" oder den Grund, warum nicht gestartet wurde.

        ``interactive=False`` (Fernzugriff): keine Rückfragen und Hinweise am PC öffnen.
        """
        if self.ctrl.running:
            return "busy"
        self._commit_preview()
        todo = list(only) if only else [it for it in self.queue.items if it.status not in (M.DONE, M.SKIPPED)]
        if not todo:
            if self.queue.items:
                if not interactive:
                    return "all_done"
                r = QMessageBox.question(self, APP_NAME, tr("Alle Einträge sind bereits fertig. Erneut umwandeln?"))
                if r != QMessageBox.Yes:
                    return "all_done"
                todo = list(self.queue.items)
            else:
                if interactive:
                    QMessageBox.information(self, APP_NAME, tr("Die Warteschlange ist leer. Bitte Dateien hinzufügen oder Text eingeben."))
                return "empty"
        if not runtime.status().installed or not catalog.engine_ready(self.s.engine, self.s.language):
            if not interactive:
                return "not_ready"
            r = QMessageBox.question(
                self,
                APP_NAME,
                tr("Für die gewählte TTS-Engine sind die Laufzeit oder das Modell noch nicht installiert.\n\nJetzt die Modellverwaltung öffnen?"),
            )
            if r == QMessageBox.Yes:
                self.open_models()
            return "not_ready"
        out = Path(self.s.output_dir) if self.s.output_dir else default_output_dir()
        if not self.s.output_next_to_source or any(it.remote for it in todo):
            try:
                out.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                if interactive:
                    QMessageBox.warning(self, APP_NAME, tr("Der Ausgabeordner kann nicht verwendet werden:\n{path}\n{error}",
                                                           path=out, error=e.strerror))
                return "output_dir"
        if self.ctrl.running:  # während einer der Rückfragen per Fernzugriff gestartet
            return "busy"
        todo = [it for it in todo if it in self.queue.items]
        if not todo:
            return "empty"
        for it in todo:
            it.reset()
            self.queue.refresh(it)
        self._ui_changed()
        self._batch_items = todo
        self._auto_items = [it for it in self._auto_items if it not in todo]
        self.ctrl.start(todo, self.s)
        log.info("Start: %d Einträge", len(todo))
        self._update_controls()
        return ""

    def start_or_enqueue(self, items: list[JobItem]) -> str:
        """Sofort umwandeln oder, wenn gerade eine Umwandlung läuft, direkt danach."""
        if not self.ctrl.running:
            return self.start_processing(only=items, interactive=False)
        self._auto_items += [it for it in items if it not in self._auto_items]
        return ""

    def _start_auto(self) -> None:
        if self.ctrl.running:  # Thread der letzten Umwandlung läuft noch aus oder am PC wurde neu gestartet
            return
        items = [it for it in self._auto_items if it in self.queue.items and it.status not in M.FINAL_STATES]
        self._auto_items = []
        if items:
            code = self.start_processing(only=items, interactive=False)
            if code:
                log.warning("Eingereihte Einträge konnten nicht gestartet werden: %s", code)

    def toggle_pause(self) -> None:
        if not self.ctrl.running or not self.ctrl.processor:
            return
        if self.ctrl.processor.paused:
            self.ctrl.resume()
        else:
            self.ctrl.pause()
        self._update_controls()

    def cancel_current(self) -> None:
        if self.ctrl.running:
            self.ctrl.cancel_current()
            self.statusBar().showMessage(tr("Aktuelle Datei wird abgebrochen …"), 5000)

    def cancel_all(self) -> None:
        if self.ctrl.running:
            self._auto_items = []
            self.ctrl.cancel_all()
            self.statusBar().showMessage(tr("Batch wird abgebrochen … bereits fertige Dateien bleiben erhalten."), 8000)

    def _item_changed(self, it: JobItem) -> None:
        self.queue.refresh(it)
        if it is self._preview_item and it.extracted_text and not self.preview.toPlainText() and it.text_override is None:
            self._show_item_text(it)

    def _batch_finished(self) -> None:
        items = self._batch_items
        ok = sum(1 for i in items if i.status == M.DONE)
        err = sum(1 for i in items if i.status == M.ERROR)
        canc = sum(1 for i in items if i.status == M.CANCELLED)
        if err and canc:
            tmpl = N_("Fertig: {ok} erfolgreich, {err} mit Fehler, {canc} abgebrochen.")
        elif err:
            tmpl = N_("Fertig: {ok} erfolgreich, {err} mit Fehler.")
        elif canc:
            tmpl = N_("Fertig: {ok} erfolgreich, {canc} abgebrochen.")
        else:
            tmpl = N_("Fertig: {ok} erfolgreich.")
        msg = tr(tmpl, ok=ok, err=err, canc=canc)
        self.lbl_progress.setText(msg)
        self.statusBar().showMessage(msg, 15000)
        log.info(tmpl.format(ok=ok, err=err, canc=canc))  # Protokoll bleibt deutsch
        if self.s.notify_when_done and (self.isMinimized() or not self.isVisible() or not self.isActiveWindow()):
            if self.tray.isVisible():
                self.tray.showMessage(APP_NAME, msg, QSystemTrayIcon.Information, 8000)
            else:
                tray.notify_without_tray(APP_NAME, msg)
        self._update_controls()
        self._tick()
        QTimer.singleShot(250, lambda t=self.ctrl.thread: self._after_batch(t))

    def _after_batch(self, finished_thread) -> None:
        if finished_thread is not None:
            finished_thread.join(timeout=2)  # „fertig“ wird kurz vor dem Ende des Threads gemeldet
        self._start_auto()
        self._update_controls()

    def _tick(self) -> None:
        running = self.ctrl.running
        items = self._batch_items if self._batch_items else []
        if items:
            frac = sum(i.fraction for i in items) / len(items)
            self.progress.setValue(int(frac * 1000))
        if running and self.ctrl.processor:
            p = self.ctrl.processor
            cur = p.current
            done_files = sum(1 for i in items if i.status in M.FINAL_STATES)
            el = time.monotonic() - self.ctrl.started_at
            txt = tr("Datei {n} / {total}", n=min(done_files + 1, len(items)), total=len(items))
            if cur is not None:
                txt += f" · {cur.display_name} · {tr(cur.status)}"
                if cur.chunks_total:
                    txt += " · " + tr("{done} / {total} Textabschnitte verarbeitet", done=cur.chunks_done,
                                      total=cur.chunks_total)
            if p.paused:
                txt = f"⏸ {tr(M.PAUSED)} · {txt}"
            self.lbl_progress.setText(txt)
            eta = p.eta_seconds()
            elapsed = fmt_duration(el) or "0:00"
            if eta is not None and cur is not None and cur.chunks_done >= 3:
                t = tr("Verstrichen: {elapsed} · Restzeit (aktuelle Datei): ~{eta}", elapsed=elapsed,
                       eta=fmt_duration(eta) or "0:00")
            else:
                t = tr("Verstrichen: {elapsed}", elapsed=elapsed)
            self.lbl_times.setText(t)
            self.tray.setToolTip(f"{APP_NAME} – {int(self.progress.value() / 10)} %")
        elif not running:
            self.tray.setToolTip(APP_NAME)

    def _update_controls(self) -> None:
        running = self.ctrl.running
        paused = bool(self.ctrl.processor and self.ctrl.processor.paused)
        self.btn_start.setEnabled(not running and bool(self.queue.items))
        self.btn_direct_convert.setEnabled(not running)
        self.btn_pause.setEnabled(running)
        self.btn_pause.setText("▶  " + tr("Fortsetzen") if paused else "⏸  " + tr("Pause"))
        self.tray_pause.setText(tr("Fortsetzen") if paused else tr("Pause"))
        self.tray_pause.setEnabled(running)
        self.btn_cancel_item.setEnabled(running)
        self.btn_cancel_all.setEnabled(running)
        has_sel = len(self.selected_items()) == 1
        self.btn_load_preview.setEnabled(has_sel)
        self.btn_apply_cleanup.setEnabled(self._preview_item is not None)
        self.btn_discard_edit.setEnabled(self._preview_item is not None and self._preview_item.text_override is not None)
        self.btn_test_voice.setEnabled(not running)
        self.cmb_engine.setEnabled(not running)
        self.drop_hint.setVisible(not self.queue.items)

    def _warn(self, msg: str) -> None:
        self.statusBar().showMessage(msg, 15000)
        if msg == tr(CPU_WARNING):
            QMessageBox.warning(self, APP_NAME, msg)

    # ================================================================ Ausgabe
    def choose_outdir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("Ausgabeordner wählen"), self.s.output_dir or str(default_output_dir()))
        if d:
            self.ed_outdir.setText(d)
            self._ui_changed()

    def open_output_dir(self, path: Path | None = None) -> None:
        p = path or (Path(self.s.output_dir) if self.s.output_dir else default_output_dir())
        p.mkdir(parents=True, exist_ok=True)
        self._open_path(p)

    def _open_path(self, p: Path) -> None:
        open_path(p)

    # ================================================================ Dialoge
    def offer_language_model(self) -> None:
        """Nach dem Update von Version 3: einmalig das Modell für die neuen Sprachen anbieten."""
        m = catalog.model_by_id("libra-tts")
        if catalog.is_installed(m) or self.s.extra.get("libra_offered"):
            return
        self.s.extra["libra_offered"] = True
        self.s.save()
        r = QMessageBox.question(
            self,
            APP_NAME,
            tr(
                "Neu: Texte können jetzt in allen elf Sprachen der Oberfläche vorgelesen werden.\n\nFür Hindi, Arabisch, Bengalisch und Urdu "
                "wird einmalig das Modell Libra-TTS heruntergeladen (rund 1 GB). Jetzt herunterladen?"
            ),
        )
        if r == QMessageBox.Yes:
            self.open_models(download=m)

    def open_models(self, *_, download: catalog.ModelDef | None = None) -> None:
        from .dialogs.models import ModelManagerDialog

        dlg = ModelManagerDialog(self, self.s, self.client, self.ctrl)
        if download is not None:
            QTimer.singleShot(0, lambda: dlg.download_model(download))
        dlg.exec()
        self.refresh_engine_and_voices()
        self._ui_changed()

    def open_lexicon(self) -> None:
        from .dialogs.lexicon import LexiconDialog

        LexiconDialog(self, self.lexicon).exec()

    def add_voice(self) -> None:
        from .dialogs.voice import VoiceCloneDialog

        dlg = VoiceCloneDialog(self, self)
        if dlg.exec():
            self.refresh_engine_and_voices()

    def open_settings(self) -> None:
        from .dialogs.settings import SettingsDialog

        old_lang = self.s.ui_language
        dlg = SettingsDialog(self, self.s, self._engine_info)
        if dlg.exec():
            self.s.save()
            if self.s.ui_language != old_lang:
                QTimer.singleShot(0, lambda: self._ask_restart_for_language(self.s.ui_language))
            self.set_theme(self.s.theme)
            if self.s.show_tray_icon and QSystemTrayIcon.isSystemTrayAvailable():
                self.tray.show()
            elif not self.s.show_tray_icon:
                self.tray.hide()
            if dlg.engine_settings_changed and not self.ctrl.running:
                self.client.stop()

    def open_remote(self) -> None:
        from .dialogs.remote import RemoteDialog

        RemoteDialog(self, self.s, self.remote).exec()

    def _remote_changed(self) -> None:
        on = self.remote.runner.running
        self.btn_remote.setVisible(on or bool(self.remote.error))
        self.btn_remote.setText(tr("Fernzugriff aktiv") if on else tr("Fernzugriff: Fehler"))

    def _ask_restart_for_language(self, code: str) -> None:
        """Nach einem Sprachwechsel: Hinweis in der NEU gewählten Sprache, optional sofort neu starten."""
        from ..i18n import tr_for

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle(APP_NAME)
        if code in ("ar", "ur"):
            box.setLayoutDirection(Qt.RightToLeft)
        box.setText(tr_for(code, "Die neue Sprache der Benutzeroberfläche wird nach einem Neustart verwendet."))
        if self.ctrl.running:
            box.setInformativeText(tr_for(code, "Es läuft noch eine Umwandlung. Bitte starten Sie die Anwendung danach neu."))
            box.addButton(tr_for(code, "OK"), QMessageBox.AcceptRole)
            box.exec()
            return
        if self.queue.items:
            box.setInformativeText(tr_for(code, "Die Einträge der Warteschlange werden dabei entfernt."))
        b_now = box.addButton(tr_for(code, "Jetzt neu starten"), QMessageBox.AcceptRole)
        box.addButton(tr_for(code, "Später"), QMessageBox.RejectRole)
        box.setDefaultButton(b_now)
        box.exec()
        if box.clickedButton() is b_now:
            self.restart_app()

    def restart_app(self) -> None:
        """Anwendung beenden und neu starten (der Neustart erfolgt in main() nach dem Freigeben der Sperre)."""
        if self.ctrl.running:
            return
        log.info("Neustart angefordert (Oberflächensprache %s)", self.s.ui_language)
        QApplication.instance().setProperty("advtts_restart", True)
        self._really_quit = True
        self.close()

    def open_logs(self) -> None:
        from .dialogs.logs import LogsDialog

        LogsDialog(self).exec()

    def open_current_log(self) -> None:
        from ..logsetup import current_log_path

        p = current_log_path()
        if p:
            open_path(p)

    def export_log(self) -> None:
        from ..logsetup import current_log_path

        p = current_log_path()
        if not p:
            return
        dest, _ = QFileDialog.getSaveFileName(self, tr("Log speichern"), str(paths.user_folder("DESKTOP", "Desktop") / p.name),
                                              tr("Textdateien") + " (*.txt)")
        if dest:
            for h in logging.getLogger().handlers:
                try:
                    h.flush()
                except Exception:
                    pass
            shutil.copy2(p, dest)
            self.statusBar().showMessage(tr("Log gespeichert: {path}", path=dest), 6000)

    def delete_old_logs(self) -> None:
        from ..logsetup import delete_old_logs

        r = QMessageBox.question(self, APP_NAME, tr("Alle Debug-Protokolle außer dem aktuellen löschen?"))
        if r == QMessageBox.Yes:
            n = delete_old_logs(0)
            self.statusBar().showMessage(tr("{n} Protokoll(e) gelöscht.", n=n), 5000)

    def check_stale_temp(self, always_ask: bool = False) -> None:
        from ..jobs.processor import stale_temp_dirs, temp_size_mb

        dirs = stale_temp_dirs()
        if not dirs:
            if always_ask:
                QMessageBox.information(self, APP_NAME, tr("Es sind keine alten temporären Dateien vorhanden."))
            return
        size = temp_size_mb(dirs)
        r = QMessageBox.question(
            self,
            APP_NAME,
            tr("Es wurden temporäre Dateien einer früheren, nicht ordnungsgemäß beendeten Sitzung gefunden "
               "({n} Ordner, {size:.0f} MB).\n\nJetzt entfernen?", n=len(dirs), size=size),
        )
        if r == QMessageBox.Yes:
            for d in dirs:
                shutil.rmtree(d, ignore_errors=True)
            log.info("Alte temporäre Dateien entfernt: %d Ordner, %.0f MB", len(dirs), size)

    def show_licenses(self) -> None:
        from .dialogs.about import LicensesDialog

        LicensesDialog(self).exec()

    def show_about(self) -> None:
        from .dialogs.about import show_about

        show_about(self, self._engine_info)

    def set_theme(self, mode: str) -> None:
        self.s.theme = mode
        self.s.save()
        apply_theme(self.app, mode)
        apply_titlebar(self)
        for k, a in self.theme_actions.items():
            a.setChecked(k == mode)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        QTimer.singleShot(0, self._fit_wrapped_labels)
        split = getattr(self, "main_split", None)
        if split is not None:
            want = Qt.Vertical if self.width() < 1180 else Qt.Horizontal
            if split.orientation() != want:
                split.setOrientation(want)
                if want == Qt.Vertical:
                    split.setSizes([max(300, self.height() * 3 // 5), max(250, self.height() * 2 // 5)])
                else:
                    split.setSizes([self.width() * 3 // 5, self.width() * 2 // 5])

    # ================================================================ Drag & Drop
    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        urls = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.add_paths(urls)
            e.acceptProposedAction()

    # ================================================================ Fenster/Tray
    def show_normal(self) -> None:
        self.show()
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.raise_()
        self.activateWindow()

    def changeEvent(self, e) -> None:
        if e.type() == QEvent.WindowStateChange and self.isMinimized() and self.s.extra.get("minimize_to_tray", False) and self.tray.isVisible():
            QTimer.singleShot(0, self.hide)
        super().changeEvent(e)

    def closeEvent(self, e: QCloseEvent) -> None:
        if not self._really_quit and self.s.tray_on_close and self.tray.isVisible():
            e.ignore()
            self.hide()
            self.tray.showMessage(APP_NAME, tr("Läuft im Infobereich weiter."), QSystemTrayIcon.Information, 3000)
            return
        if self.ctrl.running and not self._really_quit:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle(APP_NAME)
            box.setText(tr("Es läuft noch eine Umwandlung."))
            box.setInformativeText(tr("Bereits fertige MP3-Dateien bleiben erhalten. Was möchten Sie tun?"))
            b_tray = box.addButton(tr("In den Infobereich minimieren"), QMessageBox.AcceptRole) if self.tray.isVisible() else None
            b_quit = box.addButton(tr("Abbrechen und beenden"), QMessageBox.DestructiveRole)
            b_back = box.addButton(tr("Weiterarbeiten"), QMessageBox.RejectRole)
            box.setDefaultButton(b_back)
            box.exec()
            clicked = box.clickedButton()
            if clicked is b_tray:
                e.ignore()
                self.hide()
                return
            if clicked is not b_quit:
                e.ignore()
                return
            self.ctrl.cancel_all()
            if self.ctrl.thread:
                self.ctrl.thread.join(timeout=20)
        self._shutdown()
        e.accept()

    def quit_app(self) -> None:
        self._really_quit = False if self.ctrl.running else True
        if self.ctrl.running:
            self.show_normal()
            self.s.tray_on_close, saved = False, self.s.tray_on_close
            self.close()
            self.s.tray_on_close = saved
            return
        self._really_quit = True
        self.close()

    def _shutdown(self) -> None:
        self._commit_preview()
        self.s.window_geometry = bytes(self.saveGeometry()).hex()
        self.s.save()
        player.stop()
        self.remote.stop()
        try:
            self.client.stop()
        except Exception:
            log.exception("Worker konnte nicht beendet werden")
        self.tray.hide()
        QApplication.instance().quit()
