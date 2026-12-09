"""GUI-Ablauftest: Dateien hinzufügen, Start klicken, Pause/Fortsetzen, Ende abwarten, Screenshots."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from advtts.logsetup import setup_logging  # noqa: E402

setup_logging()
from advtts.settings import Settings  # noqa: E402
from advtts.ui.main_window import MainWindow  # noqa: E402
from advtts.ui.theme import apply_theme  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
files = [Path(p) for p in sys.argv[2:]]
app = QApplication(sys.argv[:1])
s = Settings.load()
s.engine = os.environ.get("ENGINE", "piper")
s.output_dir = str(out / "mp3")
s.on_existing = "overwrite"
apply_theme(app, os.environ.get("THEME", "dark"))
w = MainWindow(s, app)
w.resize(1400, 900)
w.show()
w.refresh_engine_and_voices()
w.add_paths(files)
w.tabs.setCurrentIndex(1)
w.direct_text.setPlainText("Das ist ein direkt eingegebener Text für den GUI-Test.")
w.direct_name.setText("GUI Direkttext")
w.queue_direct_text(start=False)
state = {"paused": False, "t0": time.monotonic(), "shots": 0}


def tick():
    if not w.ctrl.running and state.get("started"):
        w.grab().save(str(out / "gui_done.png"))
        for it in w.queue.items:
            print("RESULT", it.display_name, it.status, it.outputs, it.error, flush=True)
        app.quit()
        return
    if w.ctrl.running:
        state["started"] = True
        p = w.ctrl.processor
        if p and p.current and p.current.chunks_done >= 2 and not state["paused"]:
            w.toggle_pause()
            state["paused"] = True
            state["pause_t"] = time.monotonic()
            w.grab().save(str(out / "gui_paused.png"))
            print("PAUSED at", p.current.display_name, p.current.chunks_done, flush=True)
        elif state["paused"] and state.get("pause_t") and time.monotonic() - state["pause_t"] > 4:
            w.toggle_pause()
            state["pause_t"] = None
            print("RESUMED", flush=True)
            w.grab().save(str(out / "gui_running.png"))
    if time.monotonic() - state["t0"] > 900:
        print("TIMEOUT", flush=True)
        app.quit()


def start():
    w.start_processing()
    timer = QTimer(w)
    timer.timeout.connect(tick)
    timer.start(300)


QTimer.singleShot(1000, start)
app.exec()
w.client.stop()
