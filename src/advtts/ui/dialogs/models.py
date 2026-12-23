"""Modellverwaltung: TTS-Laufzeit und Modelle anzeigen, herunterladen, installieren, löschen, wechseln."""
from __future__ import annotations

import json
import logging
import shutil
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..flow import fit_wrapped_labels, flow_widget
from ... import APP_NAME, langs, paths
from ...i18n import fmt_num, tr
from ...tts import catalog, download, runtime
from ..controllers import TaskRunner
from ..theme import apply_titlebar

log = logging.getLogger(__name__)

def _langs(m: catalog.ModelDef) -> str:
    if set(langs.CODES) <= set(m.languages):
        return tr("Alle elf Sprachen")
    own = [lg for lg in m.languages if lg in langs.CODES]
    # viele Sprachen als Kürzel, sonst verdrängt die Spalte den Status; die Namen stehen in der Beschreibung der Engine
    return ", ".join(lg.upper() if len(own) > 3 else langs.name(lg) for lg in own)


class ModelManagerDialog(QDialog):
    def __init__(self, parent, settings, client, ctrl, first_run: bool = False):
        super().__init__(parent)
        self.s = settings
        self.client = client
        self.ctrl = ctrl
        self._task: TaskRunner | None = None
        self._cancel = threading.Event()
        self.setWindowTitle(tr("Modellverwaltung"))
        self.resize(1180, 760)
        v = QVBoxLayout(self)

        intro = QLabel(tr(
            "Die Sprachsynthese läuft vollständig lokal. Das Internet wird nur zum Herunterladen von Laufzeit und Modellen "
            "verwendet – danach funktioniert die Anwendung komplett offline. Texte und Dokumente verlassen nie diesen Computer."
        ))
        intro.setWordWrap(True)
        v.addWidget(intro)
        if first_run:
            fr = QLabel(tr(
                "<b>Willkommen!</b> Das TTS-Modell ist noch nicht installiert. Mit „Empfohlene Komponenten installieren“ "
                "werden die GPU-Laufzeit (Python + PyTorch CUDA), Qwen3-TTS, Libra-TTS und die Piper-Ausweichstimmen eingerichtet."
            ))
            fr.setWordWrap(True)
            v.addWidget(fr)

        g_rt = QGroupBox(tr("TTS-Laufzeit (Python + PyTorch mit CUDA)"))
        rl = QVBoxLayout(g_rt)
        self.lbl_rt = QLabel()
        self.lbl_rt.setWordWrap(True)
        rl.addWidget(self.lbl_rt, 1)
        self.btn_rt = QPushButton(tr("Installieren"))
        self.btn_rt_dir = QPushButton(tr("Ordner öffnen"))
        rl.addWidget(flow_widget(self.btn_rt, self.btn_rt_dir))
        v.addWidget(g_rt)

        g_x = QGroupBox(tr("Zusatzkomponenten"))
        xl = QVBoxLayout(g_x)
        self.lbl_lo = QLabel()
        self.lbl_lo.setWordWrap(True)
        xl.addWidget(self.lbl_lo, 1)
        self.btn_lo = QPushButton(tr("LibreOffice bereitstellen"))
        self.btn_lo.setToolTip(tr("Lädt LibreOffice herunter und entpackt es ohne Systeminstallation (keine Administratorrechte nötig)"))
        xl.addWidget(flow_widget(self.btn_lo))
        v.addWidget(g_x)

        g_m = QGroupBox(tr("Modelle"))
        ml = QVBoxLayout(g_m)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([tr("Modell"), tr("Version"), tr("Sprachen"), tr("Status"), tr("Speicherplatz"),
                                              tr("Lizenz"), tr("Speicherort")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setStretchLastSection(True)
        self.table.setMinimumHeight(190)
        self.table.setWordWrap(False)
        ml.addWidget(self.table, 1)
        self.lbl_desc = QLabel("")
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setObjectName("hint")
        ml.addWidget(self.lbl_desc)
        self.btn_recommended = QPushButton(tr("Empfohlene Komponenten installieren"))
        self.btn_recommended.setObjectName("primary")
        self.btn_download = QPushButton(tr("Herunterladen && installieren"))
        self.btn_import = QPushButton(tr("Aus Ordner installieren …"))
        self.btn_import.setToolTip(tr("Bereits heruntergeladenes Modell (z. B. von einem anderen PC) offline installieren"))
        self.btn_delete = QPushButton(tr("Löschen"))
        self.btn_use = QPushButton(tr("Modell verwenden"))
        self.btn_open = QPushButton(tr("Modellordner öffnen"))
        self.btn_rescan = QPushButton(tr("Installierte erkennen"))
        ml.addWidget(flow_widget(self.btn_recommended, self.btn_download, self.btn_import, self.btn_delete,
                                 self.btn_use, self.btn_open, self.btn_rescan))
        v.addWidget(g_m, 1)

        g_p = QGroupBox(tr("Fortschritt"))
        pl = QVBoxLayout(g_p)
        ph = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.btn_cancel = QPushButton(tr("Abbrechen"))
        self.btn_cancel.setEnabled(False)
        ph.addWidget(self.progress, 1)
        ph.addWidget(self.btn_cancel)
        pl.addLayout(ph)
        self.lbl_prog = QLabel("")
        pl.addWidget(self.lbl_prog)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(400)
        self.log.setFixedHeight(80)
        pl.addWidget(self.log)
        v.addWidget(g_p)

        bb = QHBoxLayout()
        self.lbl_target = QLabel(tr("Zielverzeichnis der Modelle: {path}", path=paths.models_dir()))
        self.lbl_target.setObjectName("hint")
        self.lbl_target.setWordWrap(True)
        self.lbl_target.setMinimumWidth(10)
        bb.addWidget(self.lbl_target, 1)
        self.btn_close = QPushButton(tr("Schließen"))
        bb.addWidget(self.btn_close)
        v.addLayout(bb)

        self.btn_close.clicked.connect(self.close)
        self.btn_rt.clicked.connect(self.install_runtime)
        self.btn_rt_dir.clicked.connect(lambda: self._open(runtime.status().location or paths.runtime_dir()))
        self.btn_download.clicked.connect(self.download_selected)
        self.btn_import.clicked.connect(self.import_selected)
        self.btn_delete.clicked.connect(self.delete_selected)
        self.btn_use.clicked.connect(self.use_selected)
        self.btn_open.clicked.connect(self.open_selected)
        self.btn_rescan.clicked.connect(self.refresh)
        self.btn_recommended.clicked.connect(self.install_recommended)
        self.btn_cancel.clicked.connect(self._do_cancel)
        self.btn_lo.clicked.connect(self.install_lo)
        self.table.itemSelectionChanged.connect(self._sel)
        self.refresh()
        apply_titlebar(self)

    # ------------------------------------------------------------ Anzeige
    def showEvent(self, ev) -> None:  # noqa: N802
        super().showEvent(ev)
        QTimer.singleShot(0, lambda: fit_wrapped_labels(self))

    def refresh(self) -> None:
        st = runtime.status()
        if st.installed:
            info = st.info
            self.lbl_rt.setText(tr(
                "✔ Installiert: Python {python}, PyTorch {torch} ({variant}) · {location}",
                python=info.get("python", "?"), torch=info.get("torch", "?"), variant=info.get("variant", "?"),
                location=st.location,
            ))
            self.btn_rt.setText(tr("Neu installieren"))
        else:
            variant, _ = runtime.cuda_index_for_driver()
            self.lbl_rt.setText(tr(
                "✖ Nicht installiert. Benötigt ca. {gb:.1f} GB Download "
                "(Variante {variant}) und ca. 7 GB Speicherplatz unter {path}.",
                gb=runtime.estimated_download_mb(variant) / 1024, variant=variant, path=paths.runtime_dir(),
            ))
            self.btn_rt.setText(tr("Installieren"))
        from ...text.doc_tools import tool_status
        from ...text.extract_doc import find_soffice

        so = find_soffice(self.s.libreoffice_path)
        others = [l for l in tool_status(self.s) if not l.startswith("LibreOffice")]
        self.lbl_lo.setText(
            (tr("✔ LibreOffice (für .doc): {path}", path=so) if so else tr("✖ LibreOffice (für alte .doc-Dateien) nicht gefunden – kann hier ohne Administratorrechte bereitgestellt werden (ca. 350 MB)."))
            + "\n" + "\n".join(others)
        )
        self.btn_lo.setVisible(so is None or str(paths.tools_dir()) in str(so))
        self.btn_lo.setText(tr("LibreOffice aktualisieren") if so else tr("LibreOffice bereitstellen"))
        sel = self._selected()
        self.table.setRowCount(0)
        for m in catalog.MODELS:
            r = self.table.rowCount()
            self.table.insertRow(r)
            inst = catalog.is_installed(m)
            eng = catalog.ENGINES[m.engine]
            name = tr("{name}  ★ Standard", name=m.name) if eng.default and m.required else m.name
            status = tr("✔ Installiert") if inst else (tr("◌ Unvollständig") if m.local_dir.exists() else tr("Nicht installiert"))
            size = tr("{mb} MB belegt", mb=fmt_num(catalog.installed_size_mb(m))) if inst else tr("{mb} MB Download", mb=fmt_num(m.size_mb))
            vals = [name, m.version, _langs(m), status, size, m.license, str(m.local_dir)]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                it.setData(Qt.UserRole, m.id)
                it.setToolTip(m.description)
                self.table.setItem(r, c, it)
            if self.s.engine == m.engine:
                f = self.table.item(r, 0).font()
                f.setBold(True)
                self.table.item(r, 0).setFont(f)
        self.table.resizeColumnsToContents()
        if self.table.columnWidth(5) > 200:
            self.table.setColumnWidth(5, 200)
        # Letzte Spalte füllt den Rest, ist aber mindestens so breit wie ihre (übersetzte) Überschrift
        hdr = self.table.horizontalHeaderItem(6)
        need = self.table.fontMetrics().horizontalAdvance(hdr.text() if hdr else "") + 40
        self.table.setColumnWidth(6, max(need, 180))
        self.table.horizontalHeader().setStretchLastSection(True)
        QTimer.singleShot(0, lambda: fit_wrapped_labels(self))
        if sel:
            for r in range(self.table.rowCount()):
                if self.table.item(r, 0).data(Qt.UserRole) == sel.id:
                    self.table.selectRow(r)
        self._sel()

    def _selected(self) -> catalog.ModelDef | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        return catalog.model_by_id(self.table.item(rows[0].row(), 0).data(Qt.UserRole))

    def _sel(self) -> None:
        m = self._selected()
        busy = self._task is not None
        self.btn_download.setEnabled(m is not None and not busy)
        self.btn_import.setEnabled(m is not None and not busy)
        self.btn_delete.setEnabled(m is not None and catalog.is_installed(m) and not busy and not self.ctrl.running)
        self.btn_use.setEnabled(m is not None and catalog.is_installed(m) and not self.ctrl.running)
        self.btn_open.setEnabled(m is not None)
        self.btn_rt.setEnabled(not busy and not self.ctrl.running)
        self.btn_lo.setEnabled(not busy)
        self.btn_recommended.setEnabled(not busy and not self.ctrl.running)
        self.btn_cancel.setEnabled(busy)
        if m:
            self.lbl_desc.setText(tr("{description}  ·  Lizenz: {license}  ·  Quelle: {source}",
                                     description=m.description, license=m.license, source=f"huggingface.co/{m.hf_repo}"))
            self.btn_download.setText(tr("Erneut herunterladen") if catalog.is_installed(m) else tr("Herunterladen && installieren"))
        else:
            self.lbl_desc.setText("")

    def _open(self, p: Path) -> None:
        p.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    def _append(self, line: str) -> None:
        self.log.appendPlainText(line)

    # ------------------------------------------------------------ Aktionen
    def _run(self, fn, title: str) -> None:
        self._cancel.clear()
        self._task = TaskRunner(fn, parent=self)
        self._task.progress.connect(self._on_progress)
        self._task.done.connect(lambda _r: self._finished(True, title))
        self._task.failed.connect(lambda msg, detail: self._finished(False, title, msg, detail))
        self.lbl_prog.setText(title)
        self.progress.setValue(0)
        self._task.start()
        self._sel()

    def _on_progress(self, data) -> None:
        kind = data[0]
        if kind == "bytes":
            _, done, total, name, speed, title = data
            if total:
                self.progress.setValue(int(done / total * 1000))
            self.lbl_prog.setText(tr("{title}: {done} / {total} MB · {speed} MB/s · {name}",
                                     title=title, done=fmt_num(done / 2**20), total=fmt_num(total / 2**20),
                                     speed=fmt_num(speed, 1), name=name))
        elif kind == "line":
            self._append(data[1])
            self.progress.setRange(0, 0)
        elif kind == "text":
            self.lbl_prog.setText(data[1])

    def _finished(self, ok: bool, title: str, msg: str = "", detail: str = "") -> None:
        self._task = None
        self.progress.setRange(0, 1000)
        self.progress.setValue(1000 if ok else 0)
        if ok:
            self.lbl_prog.setText(tr("{title}: abgeschlossen.", title=title))
        else:
            self.lbl_prog.setText(tr("{title}: fehlgeschlagen – {msg}", title=title, msg=msg))
            if not self._cancel.is_set():  # Abbruch durch den Benutzer: keine Fehlermeldung
                QMessageBox.warning(self, APP_NAME, tr("{title} fehlgeschlagen:\n{msg}\n\nDetails stehen im Debug-Protokoll.",
                                                       title=title, msg=msg))
            log.error("%s fehlgeschlagen: %s\n%s", title, msg, detail)
        self.refresh()

    def _do_cancel(self) -> None:
        self._cancel.set()
        self.lbl_prog.setText(tr("Wird abgebrochen …"))

    def _download_fn(self, models: list[catalog.ModelDef]):
        def fn():
            for m in models:
                need_mb = m.size_mb * 1.05
                if download.free_space_mb(paths.models_dir()) < need_mb:
                    raise RuntimeError(tr("Nicht genug freier Speicherplatz für {name} ({mb:.0f} MB benötigt).", name=m.name, mb=need_mb))
                state = {"t": time.monotonic(), "b": 0, "speed": 0.0}

                def prog(done, total, name, _m=m):
                    now = time.monotonic()
                    if now - state["t"] >= 1.0:
                        state["speed"] = (done - state["b"]) / 2**20 / (now - state["t"])
                        state["t"], state["b"] = now, done
                    self._task.progress.emit(("bytes", done, total, name, state["speed"], _m.name))

                try:
                    download.download_model(m, prog, cancelled=self._cancel.is_set)
                except download.DownloadCancelled:
                    raise RuntimeError(tr("Download abgebrochen (bereits geladene Teile werden beim nächsten Mal fortgesetzt)."))
                self._task.progress.emit(("line", tr("✔ {name} installiert", name=m.name)))
            return True

        return fn

    def download_selected(self) -> None:
        m = self._selected()
        if m is not None:
            self.download_model(m)

    def download_model(self, m: catalog.ModelDef) -> None:
        if catalog.is_installed(m):
            (m.local_dir / catalog.MARKER).unlink(missing_ok=True)
        self._run(self._download_fn([m]), tr("Download {name}", name=m.name))

    def _runtime_fn(self):
        def fn():
            if self.client.is_alive():
                self.client.stop()
            runtime.install_runtime(lambda line: self._task.progress.emit(("line", line)), cancelled=self._cancel.is_set)
            return True

        return fn

    def install_runtime(self) -> None:
        if self.ctrl.running:
            return
        variant, _ = runtime.cuda_index_for_driver()
        r = QMessageBox.question(
            self,
            APP_NAME,
            tr(
                "Die TTS-Laufzeit (Python {python}, PyTorch {torch} {variant}) wird jetzt "
                "heruntergeladen und unter\n{path}\ninstalliert (ca. {gb:.1f} GB).\n\nFortfahren?",
                python=runtime.PYTHON_VERSION, torch=runtime.TORCH_VERSION, variant=variant, path=paths.runtime_dir(),
                gb=runtime.estimated_download_mb(variant) / 1024,
            ),
        )
        if r == QMessageBox.Yes:
            self._run(self._runtime_fn(), tr("Installation der TTS-Laufzeit"))

    def install_recommended(self) -> None:
        if self.ctrl.running:
            return
        need = [m for m in catalog.MODELS if m.id in catalog.RECOMMENDED and not catalog.is_installed(m)]
        rt_needed = not runtime.status().installed
        variant, _ = runtime.cuda_index_for_driver()
        total_mb = sum(m.size_mb for m in need) + (runtime.estimated_download_mb(variant) if rt_needed else 0)
        if total_mb == 0:
            QMessageBox.information(self, APP_NAME, tr("Alle empfohlenen Komponenten sind bereits installiert."))
            return
        items = ([tr("TTS-Laufzeit ({variant})", variant=variant)] if rt_needed else []) + [m.name for m in need]
        r = QMessageBox.question(
            self,
            APP_NAME,
            tr(
                "Folgende Komponenten werden heruntergeladen und installiert:\n\n• {items}"
                "\n\nDownloadgröße: ca. {gb:.1f} GB\nZielverzeichnis: {path}\n\nFortfahren?",
                items="\n• ".join(items), gb=total_mb / 1024, path=paths.data_dir(),
            ),
        )
        if r != QMessageBox.Yes:
            return
        dl = self._download_fn(need)
        rt = self._runtime_fn()

        def fn():
            if rt_needed:
                self._task.progress.emit(("text", tr("TTS-Laufzeit wird installiert …")))
                rt()
            dl()
            return True

        self._run(fn, tr("Installation der empfohlenen Komponenten"))

    def install_lo(self) -> None:
        from ... import tools_manager

        def fn():
            def prog(d, t, name):
                if t:
                    self._task.progress.emit(("bytes", d, t, name, 0.0, "LibreOffice"))
                else:
                    self._task.progress.emit(("text", name))

            p = tools_manager.install_libreoffice(prog, cancelled=self._cancel.is_set)
            self._task.progress.emit(("line", tr("✔ LibreOffice bereit: {path}", path=p)))
            return True

        self._run(fn, tr("Bereitstellung von LibreOffice"))

    def import_selected(self) -> None:
        m = self._selected()
        if m is None:
            return
        d = QFileDialog.getExistingDirectory(self, tr("Ordner mit den Dateien von {name} wählen", name=m.name))
        if not d:
            return
        src = Path(d)
        if m.files:
            ok = all((src / f).exists() or (src / Path(f).name).exists() for f in m.files)
        else:
            ok = any(src.rglob("*.safetensors")) and (src / "config.json").exists()
        if not ok:
            QMessageBox.warning(self, APP_NAME, tr("Der Ordner enthält nicht die erwarteten Modelldateien."))
            return

        def fn():
            dest = m.local_dir
            dest.mkdir(parents=True, exist_ok=True)
            if m.files:
                for f in m.files:
                    s = src / f if (src / f).exists() else src / Path(f).name
                    (dest / f).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(s, dest / f)
            else:
                shutil.copytree(src, dest, dirs_exist_ok=True)
            (dest / catalog.MARKER).write_text(json.dumps({"model": m.id, "imported_from": str(src), "installed": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
            return True

        self._run(fn, tr("Installation {name} aus Ordner", name=m.name))

    def delete_selected(self) -> None:
        m = self._selected()
        if m is None:
            return
        r = QMessageBox.question(self, APP_NAME, tr("{name} wirklich löschen?\n{path}", name=m.name, path=m.local_dir))
        if r != QMessageBox.Yes:
            return
        if self.client.is_alive():
            self.client.stop()
        try:
            catalog.delete_model(m)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, tr("Löschen fehlgeschlagen: {error}", error=e))
        self.refresh()

    def use_selected(self) -> None:
        m = self._selected()
        if m is None:
            return
        self.s.engine = m.engine
        if m.engine == "piper" and m.voice_lang:
            self.s.voices[m.voice_lang] = f"piper/{m.id}"
        self.s.save()
        self.refresh()
        QMessageBox.information(self, APP_NAME, tr("Ab sofort wird „{name}“ verwendet.", name=catalog.ENGINES[m.engine].name))

    def open_selected(self) -> None:
        m = self._selected()
        if m:
            self._open(m.local_dir)

    def closeEvent(self, e) -> None:
        if self._task is not None:
            r = QMessageBox.question(self, APP_NAME, tr("Es läuft noch ein Download bzw. eine Installation. Abbrechen und schließen?"))
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self._cancel.set()
        super().closeEvent(e)
