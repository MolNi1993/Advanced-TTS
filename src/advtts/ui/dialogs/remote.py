"""Dialog „Fernzugriff“: Zugriffswege, Kopplung per QR-Code, Geräte, Einstellungen des Betriebssystems."""
from __future__ import annotations

import sys
from datetime import datetime

from PySide6.QtCore import QLocale, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ... import APP_NAME, EDITION
from ...i18n import LOCALE, language, tr
from ...remote import netinfo, osconf
from ..flow import fit_wrapped_labels, flow_widget
from ..opener import open_url
from ..theme import apply_titlebar

IS_WIN = sys.platform == "win32"
TAILSCALE_URL = "https://tailscale.com/download/" + ("windows" if IS_WIN else "linux")
QR_SIZE = 280


def qr_pixmap(text: str, size: int = QR_SIZE, ratio: float = 1.0) -> QPixmap:
    """QR-Code immer dunkel auf weiß (auch im dunklen Design), sonst lesen ihn manche Kameras nicht."""
    import segno

    rows = [list(r) for r in segno.make(text, error="l", micro=False).matrix]
    n = len(rows)
    quiet = 4
    total = n + 2 * quiet
    scale = max(1, int(size * ratio) // total)
    side = total * scale
    img = QImage(side, side, QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    for y, row in enumerate(rows):
        for x, dark in enumerate(row):
            if dark:
                p.fillRect((x + quiet) * scale, (y + quiet) * scale, scale, scale, QColor("black"))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(ratio)
    return pm


class RemoteDialog(QDialog):
    def __init__(self, parent, settings, bridge):
        super().__init__(parent)
        self.s = settings
        self.bridge = bridge
        self._link = ""
        self.setWindowTitle(tr("Fernzugriff"))
        self.resize(940, 800)
        v = QVBoxLayout(self)

        info = QLabel(tr(
            "Mit der Android-App „{remote}“ senden Sie Dateien und Texte an diesen PC, steuern die Umwandlung und "
            "hören die fertigen MP3-Dateien. Die Verbindung ist verschlüsselt, Zugriff haben nur gekoppelte Geräte.",
            remote=EDITION["remote_app"]))
        info.setWordWrap(True)
        v.addWidget(info)
        self.chk_on = QCheckBox(tr("Fernzugriff einschalten"))
        self.chk_on.setChecked(settings.remote_enabled)
        v.addWidget(self.chk_on)
        self.lbl_state = QLabel()
        self.lbl_state.setWordWrap(True)
        self.lbl_state.setObjectName("hint")
        v.addWidget(self.lbl_state)

        # verschiebbar, damit auf niedrigen Bildschirmen nichts zusammengedrückt wird
        body = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(body)
        cols = QHBoxLayout(body)
        cols.setContentsMargins(0, 0, 4, 0)
        v.addWidget(scroll, 1)
        left, right = QVBoxLayout(), QVBoxLayout()
        cols.addLayout(left, 3)
        cols.addLayout(right, 2)

        # --- Wege
        g = QGroupBox(tr("Zugriff erlauben"))
        gl = QGridLayout(g)
        self.chk_lan = QCheckBox(tr("Zu Hause: direkt über WLAN/Heimnetz"))
        self.chk_lan.setChecked(settings.remote_lan)
        self.lbl_lan = self._hint()
        self.chk_ts = QCheckBox(tr("Unterwegs: über Tailscale (privates VPN)"))
        self.chk_ts.setChecked(settings.remote_tailscale)
        self.lbl_ts = self._hint()
        self.btn_ts = QPushButton(tr("Tailscale herunterladen …"))
        self.spn_port = QSpinBox()
        self.spn_port.setLocale(QLocale.c())  # Portnummer in jeder Sprache gleich schreiben
        self.spn_port.setRange(1024, 65535)
        self.spn_port.setValue(settings.remote_port)
        self.spn_port.setKeyboardTracking(False)
        gl.addWidget(self.chk_lan, 0, 0, 1, 2)
        gl.addWidget(self.lbl_lan, 1, 0, 1, 2)
        gl.addWidget(self.chk_ts, 2, 0, 1, 2)
        gl.addWidget(self.lbl_ts, 3, 0, 1, 2)
        gl.addWidget(self.btn_ts, 4, 0, 1, 2, Qt.AlignLeading)
        gl.addWidget(QLabel(tr("Port:")), 5, 0)
        gl.addWidget(self.spn_port, 5, 1, Qt.AlignLeading)
        gl.setColumnStretch(1, 1)
        left.addWidget(g)

        # --- Betriebssystem
        g = QGroupBox("Windows" if IS_WIN else "Linux")
        wl = QVBoxLayout(g)
        self.lbl_fw = self._hint()
        self.btn_fw = QPushButton(tr("Windows-Firewall freigeben …") if IS_WIN else tr("Firewall freigeben …"))
        wl.addWidget(self.lbl_fw)
        wl.addWidget(self.btn_fw, 0, Qt.AlignLeading)
        self.chk_auto = QCheckBox(tr("Mit Windows starten (im Infobereich)") if IS_WIN else tr("Beim Anmelden starten (im Infobereich)"))
        self.chk_auto.setChecked(osconf.autostart_enabled())
        self.chk_auto.setEnabled(osconf.AUTOSTART_SUPPORTED)
        self.chk_close = QCheckBox(tr("Beim Schließen in den Infobereich minimieren"))
        self.chk_close.setChecked(settings.tray_on_close)
        self.chk_awake = QCheckBox(tr("Energiesparmodus verhindern, solange der Fernzugriff aktiv ist"))
        self.chk_awake.setChecked(settings.remote_keep_awake)
        for c in (self.chk_auto, self.chk_close, self.chk_awake):
            wl.addWidget(c)
        left.addWidget(g)

        # --- Geräte
        g = QGroupBox(tr("Gekoppelte Geräte"))
        dl = QVBoxLayout(g)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr("Gerät"), tr("Zuletzt verbunden"), tr("Verbindung")])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setMinimumHeight(110)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        dl.addWidget(self.table)
        self.btn_remove = QPushButton(tr("Gerät entfernen"))
        dl.addWidget(self.btn_remove, 0, Qt.AlignLeading)
        left.addWidget(g, 1)

        # --- Kopplung
        g = QGroupBox(tr("Neues Gerät koppeln"))
        pl = QVBoxLayout(g)
        self.lbl_qr = QLabel()
        self.lbl_qr.setAlignment(Qt.AlignCenter)
        self.lbl_qr.setMinimumSize(QSize(QR_SIZE, QR_SIZE))
        self.lbl_pair = QLabel()
        self.lbl_pair.setWordWrap(True)
        self.lbl_pair.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.btn_pair = QPushButton(tr("QR-Code anzeigen"))
        self.btn_pair.setObjectName("primary")
        self.btn_copy = QPushButton(tr("Code kopieren"))
        self.btn_copy.setToolTip(tr("Falls das Scannen nicht möglich ist: Code auf dem Handy in der App einfügen."))
        pl.addWidget(self.lbl_qr)
        pl.addWidget(self.lbl_pair)
        self.btn_app = QPushButton(tr("Android-App herunterladen …"))
        self.btn_app.setVisible(bool(EDITION["remote_app_url"]))
        pl.addWidget(flow_widget(self.btn_pair, self.btn_copy, self.btn_app))
        pl.addStretch(1)
        right.addWidget(g, 1)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.button(QDialogButtonBox.Close).setText(tr("Schließen"))
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

        self.chk_on.toggled.connect(self._apply)
        self.chk_lan.toggled.connect(self._apply)
        self.chk_ts.toggled.connect(self._apply)
        self.spn_port.valueChanged.connect(self._apply)
        self.chk_awake.toggled.connect(self._apply)
        self.chk_close.toggled.connect(self._apply)
        self.chk_auto.toggled.connect(self._autostart)
        self.btn_ts.clicked.connect(lambda: open_url(TAILSCALE_URL))
        self.btn_app.clicked.connect(lambda: open_url(EDITION["remote_app_url"]))
        self.btn_fw.clicked.connect(self._firewall)
        self.btn_pair.clicked.connect(self._start_pairing)
        self.btn_copy.clicked.connect(self._copy)
        self.btn_remove.clicked.connect(self._remove)
        self.table.itemSelectionChanged.connect(lambda: self.btn_remove.setEnabled(bool(self.table.selectedItems())))
        bridge.paired.connect(self._paired)

        self._message = ""
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self._ticks = 0
        self._refresh_all()
        apply_titlebar(self)

    @staticmethod
    def _hint() -> QLabel:
        lab = QLabel()
        lab.setObjectName("hint")
        lab.setWordWrap(True)
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lab.setContentsMargins(24, 0, 0, 4)
        return lab

    # ------------------------------------------------------------ Anzeige
    def showEvent(self, e) -> None:
        super().showEvent(e)
        QTimer.singleShot(0, self, lambda: fit_wrapped_labels(self))

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        QTimer.singleShot(0, self, lambda: fit_wrapped_labels(self))

    def _refresh_all(self) -> None:
        self._refresh_state()
        self._refresh_firewall()
        self._refresh_devices()
        self._refresh_pairing()

    def _refresh_state(self) -> None:
        r = self.bridge.runner
        if r.running:
            txt = tr("Aktiv auf Port {port}.", port=str(r.port))
        elif self.bridge.error == "port":
            txt = tr("Der Port {port} wird bereits von einem anderen Programm verwendet. Bitte einen anderen Port wählen.",
                     port=str(self.s.remote_port))
        elif self.bridge.error:
            txt = tr("Der Fernzugriff konnte nicht gestartet werden. Details im Debug-Protokoll.")
        elif self.s.remote_enabled:
            txt = tr("Bitte mindestens einen Zugriffsweg auswählen.")
        else:
            txt = tr("Ausgeschaltet. Ihr PC ist über das Netzwerk nicht erreichbar.")
        self.lbl_state.setText(txt)
        a = netinfo.addresses()
        self.lbl_lan.setText(tr("Adresse dieses PCs: {address}", address=", ".join(a["lan"])) if a["lan"]
                             else tr("Kein Heimnetz gefunden."))
        if a["tailscale"]:
            self.lbl_ts.setText(tr("Tailscale ist verbunden: {address}", address=", ".join(a["tailscale"])))
        else:
            self.lbl_ts.setText(tr("Tailscale ist auf diesem PC nicht verbunden. Installieren Sie es auf dem PC und auf dem Handy "
                                   "und melden Sie sich auf beiden mit demselben Konto an."))
        self.btn_ts.setVisible(not a["tailscale"])
        for w in (self.chk_lan, self.chk_ts, self.spn_port):
            w.setEnabled(self.s.remote_enabled)

    def _refresh_firewall(self) -> None:
        ok = osconf.firewall_rule_present(self.s.remote_port)
        if not IS_WIN:
            name = osconf.firewall_name()
            if not name:
                self.lbl_fw.setText(tr("Keine aktive Firewall gefunden (ufw, firewalld), es muss nichts freigegeben werden."))
            elif ok:
                self.lbl_fw.setText(tr("Die Firewall ({name}) lässt private Netze und Tailscale zu.", name=name))
            else:
                self.lbl_fw.setText(tr("Falls sich das Handy nicht verbinden kann: Firewall ({name}) für private Netze und Tailscale "
                                       "freigeben. Das System fragt nach dem Administratorkennwort.", name=name))
        elif ok:
            self.lbl_fw.setText(tr("Die Windows-Firewall lässt Ihr eigenes Netz und Tailscale zu."))
        else:
            self.lbl_fw.setText(tr("Falls sich das Handy nicht verbinden kann: Firewall für das eigene Netz und Tailscale freigeben. "
                                   "Windows fragt nach Administratorrechten."))
        self.btn_fw.setVisible(not ok)
        self.btn_fw.setEnabled(IS_WIN or bool(osconf.firewall_name()))

    def _refresh_devices(self) -> None:
        devs = self.bridge.store.devices()
        rows = [(d.id, d.name, self._when(d.last_seen), {"lan": tr("WLAN"), "tailscale": "Tailscale"}.get(d.last_route, "–")) for d in devs]
        if rows == getattr(self, "_rows", None):
            return
        self._rows = rows
        sel = self._selected_id()
        self.table.setRowCount(len(rows))
        for r, (did, *cells) in enumerate(rows):
            for c, txt in enumerate(cells):
                it = QTableWidgetItem(txt)
                it.setData(Qt.UserRole, did)
                self.table.setItem(r, c, it)
            if did == sel:
                self.table.selectRow(r)
        self.btn_remove.setEnabled(bool(self.table.selectedItems()))

    @staticmethod
    def _when(ts: float) -> str:
        if not ts:
            return "–"
        dt = datetime.fromtimestamp(ts)
        return QLocale(LOCALE.get(language(), "de_DE")).toString(dt, QLocale.ShortFormat)

    def _refresh_pairing(self) -> None:
        running = self.bridge.runner.running
        left = self.bridge.store.pairing_seconds_left() if self._link else 0
        if self._link and left <= 0:
            self._link = ""
            self._message = self._message or tr("Der Code ist abgelaufen.")
        self.btn_pair.setEnabled(running)
        self.btn_pair.setText(tr("Neuen QR-Code anzeigen") if self._link else tr("QR-Code anzeigen"))
        self.btn_copy.setVisible(bool(self._link))
        self.btn_app.setVisible(not self._link and bool(EDITION["remote_app_url"]))
        if self._link:
            self.lbl_pair.setText(tr("In der Android-App „QR-Code scannen“ wählen. Der Code gilt einmal und noch {time} Minuten.",
                                     time=f"{left // 60}:{left % 60:02d}"))
        else:
            self.lbl_qr.clear()
            self.lbl_pair.setText(self._message or (
                tr("Installieren Sie die Android-App und lassen Sie sich hier den QR-Code zum Koppeln anzeigen.") if running
                else tr("Zum Koppeln zuerst den Fernzugriff einschalten.")))

    def _tick(self) -> None:
        self._refresh_pairing()
        self._ticks += 1
        if self._ticks % 3 == 0:
            self._refresh_devices()
        if self._ticks % 5 == 0:
            self._refresh_state()

    # ------------------------------------------------------------ Aktionen
    def _apply(self, *_a) -> None:
        s = self.s
        before = (s.remote_enabled, s.remote_lan, s.remote_tailscale, s.remote_port)
        s.remote_enabled = self.chk_on.isChecked()
        s.remote_lan = self.chk_lan.isChecked()
        s.remote_tailscale = self.chk_ts.isChecked()
        s.remote_port = self.spn_port.value()
        s.remote_keep_awake = self.chk_awake.isChecked()
        s.tray_on_close = self.chk_close.isChecked()
        s.save()
        self.bridge.apply_settings()
        if before != (s.remote_enabled, s.remote_lan, s.remote_tailscale, s.remote_port):
            self._end_pairing()  # Adressen im QR-Code stimmen nicht mehr
        self._message = ""
        self._refresh_all()
        fit_wrapped_labels(self)

    def _autostart(self, on: bool) -> None:
        try:
            osconf.set_autostart(on)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, tr("Der Autostart konnte nicht geändert werden: {error}", error=e.strerror or e))

    def _firewall(self) -> None:
        if osconf.open_firewall(self.s.remote_port):
            for ms in (2000, 5000, 9000, 15000, 30000):
                QTimer.singleShot(ms, self, self._refresh_firewall)
            return
        manual = osconf.firewall_manual_commands(self.s.remote_port)
        if manual:
            QGuiApplication.clipboard().setText(manual)
            QMessageBox.information(self, APP_NAME, tr("Bitte diese Befehle im Terminal ausführen (sie liegen in der Zwischenablage):") + "\n\n" + manual)

    def _start_pairing(self) -> None:
        self._message = ""
        self._link = self.bridge.pairing_link()
        self.lbl_qr.setPixmap(qr_pixmap(self._link, ratio=self.devicePixelRatioF()))
        self._refresh_pairing()
        fit_wrapped_labels(self)

    def _end_pairing(self) -> None:
        self._link = ""
        self.bridge.store.close_pairing()

    def _copy(self) -> None:
        if self._link:
            QGuiApplication.clipboard().setText(self._link)
            self.btn_copy.setText(tr("Kopiert"))
            QTimer.singleShot(2000, self, lambda: self.btn_copy.setText(tr("Code kopieren")))

    def _paired(self, name: str) -> None:
        self._link = ""
        self._message = tr("„{name}“ ist jetzt gekoppelt.", name=name)
        self._refresh_pairing()
        self._refresh_devices()

    def _selected_id(self) -> str:
        items = self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else ""

    def _remove(self) -> None:
        did = self._selected_id()
        if did:
            self.bridge.store.remove(did)
            self._refresh_devices()

    def done(self, code: int) -> None:
        self._end_pairing()
        self.timer.stop()
        try:
            self.bridge.paired.disconnect(self._paired)
        except (RuntimeError, TypeError):
            pass
        super().done(code)
