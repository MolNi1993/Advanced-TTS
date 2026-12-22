"""Über-Dialog und Lizenzübersicht."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QMessageBox, QPushButton, QTextBrowser, QVBoxLayout

from ... import APP_NAME, APP_VERSION, EDITION, paths
from ...i18n import tr
from ...tts import catalog
from ..theme import apply_titlebar


def show_about(parent, engine_info: dict) -> None:
    ei = engine_info or {}
    QMessageBox.about(
        parent,
        tr("Über {app}", app=APP_NAME),
        f"<h3>{APP_NAME} {APP_VERSION}</h3>"
        + tr("<p>Wandelt Texte und Dokumente (TXT, PDF, DOC, DOCX, Samsung Notes SDOCX) lokal in hochwertige MP3-Sprachausgabe um.</p>")
        + tr("<p>Alle Verarbeitungsschritte laufen offline auf diesem Computer. Keine Cloud-TTS, keine Telemetrie.</p>")
        + tr(
            "<p>TTS-Engine: {engine} · Device: {device} · Präzision: {precision}<br>"
            "PyTorch: {torch} · CUDA: {cuda}</p>",
            engine=ei.get("engine", "–"), device=ei.get("device", "–"), precision=ei.get("precision", "–"),
            torch=ei.get("torch", "–"), cuda=ei.get("cuda_version", "–"),
        )
        + tr("<p>Daten: {path}</p>", path=paths.data_dir())
        + (tr("<p>Freie Software unter der AGPL-3.0. Quellcode: <a href='{url}'>{url}</a></p>", url=EDITION["source_url"]) if EDITION["source_url"] else ""),
    )


class LicensesDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Modelle und Lizenzen"))
        self.resize(820, 620)
        v = QVBoxLayout(self)
        tb = QTextBrowser()
        tb.setOpenExternalLinks(True)
        source = tr("Quelle")
        rows = "".join(
            f"<tr><td>{m.name}</td><td>{m.version}</td><td>{m.license}</td><td><a href='{m.license_url}'>{source}</a></td></tr>"
            for m in catalog.MODELS
        )
        lic_file = paths.install_dir() / "THIRD_PARTY_LICENSES.md"
        extra = ""
        if lic_file.exists():
            import html

            extra = ("<h3>" + tr("Drittanbieter-Software") + "</h3><pre style='white-space:pre-wrap'>"
                     + html.escape(lic_file.read_text(encoding="utf-8")) + "</pre>")
        tb.setHtml(
            f"<h3>{tr('TTS-Modelle')}</h3><table cellpadding='4' border='0'>"
            f"<tr><th align='left'>{tr('Modell')}</th><th align='left'>{tr('Version')}</th><th align='left'>{tr('Lizenz')}</th><th></th></tr>"
            f"{rows}</table>"
            + tr("<p>Hinweis: Einige Stimmen/Modelle sind nur für nicht-kommerzielle Nutzung lizenziert (siehe Lizenzspalte).</p>")
            + extra
        )
        v.addWidget(tb)
        b = QPushButton(tr("Schließen"))
        b.clicked.connect(self.close)
        v.addWidget(b)
        apply_titlebar(self)
