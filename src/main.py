"""Startpunkt der Anwendung (wird zur EXE gebaut)."""
from __future__ import annotations

import os
import sys


def _prepare_environment() -> None:
    # Keine Telemetrie in irgendeiner Bibliothek
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    if sys.platform == "win32":
        try:
            import ctypes

            from advtts import APP_ID

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass
    # Bei Start ohne Konsole (PyInstaller --windowed) existieren stdout/stderr nicht
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def main() -> int:
    _prepare_environment()
    from advtts import APP_NAME, APP_VERSION
    from advtts.logsetup import log_system_info, setup_logging, shutdown_logging

    log_path = setup_logging()
    import logging

    log = logging.getLogger("advtts.main")
    if "--selftest-worker" in sys.argv:
        # Diagnose ohne Oberfläche: TTS-Prozess starten, Bereitschaft prüfen, beenden
        from advtts.tts.client import WorkerClient

        c = WorkerClient()
        try:
            hello = c.start()
            log.info("Selbsttest TTS-Prozess: OK (%s, CUDA %s)", hello.get("gpu_name"), hello.get("cuda_available"))
            return 0
        except Exception as e:  # noqa: BLE001
            log.error("Selbsttest TTS-Prozess: FEHLER %s", e)
            return 1
        finally:
            c.stop()
            shutdown_logging()
    try:
        from PySide6.QtCore import QLockFile, Qt, QTimer
        from PySide6.QtWidgets import QApplication, QMessageBox

        from advtts import EDITION, i18n, paths
        from advtts.i18n import tr
        from advtts.settings import Settings

        # Oberflächensprache festlegen, BEVOR Oberflächenmodule importiert werden
        first_start = not paths.settings_file().exists()
        settings = Settings.load()
        lang_override = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--lang=")), None)
        ui_lang = i18n.set_language(lang_override or settings.ui_language)
        log.info("Oberflächensprache: %s%s", ui_lang, f" (Datenordner: {paths.migration_note})" if paths.migration_note else "")
        from advtts.ui.theme import apply_theme, apply_titlebar

        QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        app = QApplication(sys.argv)
        app.setApplicationName(APP_NAME)
        app.setApplicationVersion(APP_VERSION)
        app.setOrganizationName(APP_NAME)
        app.setQuitOnLastWindowClosed(False)
        app.setProperty("advtts_restart", False)
        i18n.apply_language_to_app(app)  # Schreibrichtung, Schriftart, Qt-Standardtexte

        lock = QLockFile(str(paths.data_dir() / "instance.lock"))
        lock.setStaleLockTime(0)
        activate_file = paths.data_dir() / "activate.request.json"
        if not lock.tryLock(100) and "--allow-multiple" not in sys.argv:
            # Laufende Instanz in den Vordergrund holen und übergebene Dateien dort einreihen
            import json
            import time
            from pathlib import Path

            files = [str(Path(a).resolve()) for a in sys.argv[1:] if not a.startswith("--")]
            if "--tray" in sys.argv and not files:
                return 0  # Autostart: läuft bereits
            try:
                activate_file.write_text(json.dumps({"files": files}), encoding="utf-8")
                for _ in range(30):
                    time.sleep(0.1)
                    if not activate_file.exists():
                        log.info("Laufende Instanz aktiviert")
                        return 0
            except OSError:
                pass
            QMessageBox.information(None, APP_NAME, tr("{app} läuft bereits (ggf. im Infobereich der Taskleiste).", app=APP_NAME))
            return 0
        try:
            activate_file.unlink(missing_ok=True)
        except OSError:
            pass

        apply_theme(app, settings.theme)
        if first_start and EDITION["ask_language"] and "--tray" not in sys.argv and not lang_override:
            from advtts.ui.first_start import LanguageDialog

            dlg = LanguageDialog(settings.ui_language)
            apply_titlebar(dlg)
            if dlg.exec():
                settings.ui_language = i18n.set_language(dlg.code())
                settings.save()
                i18n.apply_language_to_app(app)
                apply_theme(app, settings.theme)
                log.info("Sprache gewählt: %s", settings.ui_language)
        log_system_info()

        from advtts.ui.main_window import MainWindow, app_icon

        app.setWindowIcon(app_icon())
        if "--allow-multiple" not in sys.argv:
            from advtts.remote import inbox

            inbox.clear()
        win = MainWindow(settings, app)
        # Autostart („--tray“): nur im Infobereich erscheinen, sofern dort ein Symbol sichtbar ist
        if "--tray" in sys.argv and win.tray.isVisible():
            log.info("Start im Infobereich")
        else:
            win.show()
        apply_titlebar(win)
        win.remote.apply_settings()

        # Auf Änderungen des Windows-Designs reagieren
        try:
            app.styleHints().colorSchemeChanged.connect(lambda *_: settings.theme == "system" and win.set_theme("system"))
        except Exception:
            pass

        def after_start():
            from advtts import sysinfo
            from advtts.text.doc_tools import tool_status
            from advtts.tts import catalog, runtime

            gpus = sysinfo.query_nvidia_gpus()
            win.show_gpu_info(gpus)
            for line in tool_status(settings):
                log.info("Werkzeug: %s", line)
            st = runtime.status()
            log.info("TTS-Laufzeit: %s %s", "installiert" if st.installed else "nicht installiert", st.info or "")
            for m in catalog.MODELS:
                log.info("Modell %s: %s", m.id, "installiert" if catalog.is_installed(m) else "nicht installiert")
            win.check_stale_temp()
            needs_setup = not st.installed or not any(catalog.is_installed(m) for m in catalog.models_for_engine(settings.engine))
            if needs_setup and "--no-setup" not in sys.argv:
                from advtts.ui.dialogs.models import ModelManagerDialog

                QMessageBox.information(
                    win,
                    APP_NAME,
                    tr(
                        "TTS-Modell noch nicht installiert.\n\nIm nächsten Schritt können Laufzeit und Modell geführt heruntergeladen werden. "
                        "Danach arbeitet die Anwendung vollständig offline."
                    ),
                )
                ModelManagerDialog(win, settings, win.client, win.ctrl, first_run=True).exec()
                win.refresh_engine_and_voices()
            elif "--no-setup" not in sys.argv and "--tray" not in sys.argv:
                win.offer_language_model()
            args = [a for a in sys.argv[1:] if not a.startswith("--")]
            if args:
                from pathlib import Path

                win.add_paths([Path(a) for a in args])

        QTimer.singleShot(300, after_start)

        def poll_activation():
            if not activate_file.exists():
                return
            import json
            from pathlib import Path

            try:
                data = json.loads(activate_file.read_text(encoding="utf-8") or "{}")
            except (OSError, ValueError):
                data = {}
            try:
                activate_file.unlink(missing_ok=True)
            except OSError:
                return
            win.show_normal()
            files = [Path(f) for f in data.get("files", [])]
            if files:
                win.add_paths(files)

        act_timer = QTimer(app)
        act_timer.timeout.connect(poll_activation)
        act_timer.start(500)
        code = app.exec()
        lock.unlock()
        log.info("%s beendet (Code %s)", APP_NAME, code)
        if app.property("advtts_restart"):
            _restart_self()
        return code
    except Exception:
        log.critical("Fataler Fehler beim Start", exc_info=True)
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox

            from advtts.i18n import tr

            if QApplication.instance() is None:
                QApplication(sys.argv)
            QMessageBox.critical(None, APP_NAME, tr("Unerwarteter Fehler beim Start.\nDetails im Debug-Protokoll:\n{path}", path=log_path))
        except Exception:
            pass
        return 1
    finally:
        shutdown_logging()


def _restart_self() -> None:
    """Startet die Anwendung neu (z. B. nach einem Wechsel der Oberflächensprache)."""
    import logging
    import subprocess

    if getattr(sys, "frozen", False):
        cmd = [sys.executable]
        cwd = os.path.dirname(sys.executable)
    else:
        cmd = [sys.executable, os.path.abspath(__file__)]
        cwd = os.path.dirname(os.path.abspath(__file__))
    cmd += [a for a in sys.argv[1:] if a.startswith("--") and a != "--tray" and not a.startswith("--lang=")]
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(cmd, close_fds=True, creationflags=flags, cwd=cwd)
        logging.getLogger("advtts.main").info("Neustart ausgelöst")
    except OSError:
        logging.getLogger("advtts.main").exception("Neustart fehlgeschlagen")


if __name__ == "__main__":
    sys.exit(main())
