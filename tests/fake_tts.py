"""Testhilfe: Hauptfenster mit Sprach-Attrappe (Pieptöne statt Qwen3-TTS), ohne GPU und Modelle.

Muss vor dem Import von advtts.* aufgerufen werden: ``env(...)``, danach ``make_window(...)``.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def env(home: Path) -> None:
    os.environ["ADVTTS_HOME"] = str(home)
    os.environ["ADVTTS_REMOTE_LOCAL"] = "1"
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class FakeClient:
    """Verhält sich wie tts.client.WorkerClient."""

    def __init__(self, delay: float = 0.05):
        self.delay = delay
        self.hello: dict = {}
        self.loaded: dict = {}
        self.engines: dict = {}
        self.spoken: list[tuple[str, str, str, str]] = []  # (Engine, Sprache, Stimme, Text)
        self._alive = False
        self._cancel = threading.Event()

    def is_alive(self):
        return self._alive

    def start(self, timeout=0):
        self._alive = True
        self.hello = {"cuda_available": True, "cuda_version": "12.8", "gpu_name": "NVIDIA GeForce RTX 3090", "torch": "2.8.0"}
        return self.hello

    def stop(self, force=False):
        self._alive = False
        self.loaded, self.engines = {}, {}

    def send_cancel(self):
        self._cancel.set()

    def ensure_engine(self, engine, args):
        time.sleep(0.2)
        self.loaded = {"engine": engine, "device": "cuda:0", "precision": "bf16"}
        self.engines[engine] = self.loaded
        return self.loaded

    def request(self, cmd, args, timeout=None, on_event=None):
        import numpy as np
        import soundfile as sf

        if cmd != "synth":
            return {}
        self._cancel.clear()
        for it in args["items"]:
            if self._cancel.is_set():
                return {"cancelled": True}
            time.sleep(self.delay)
            v = it["voice"]
            self.spoken.append((args["engine"], it["lang"], v.get("voice") or v.get("key") or v.get("speaker") or "", it["text"]))
            n = int(24000 * min(4.0, max(0.4, len(it["text"]) / 15)))
            t = np.arange(n) / 24000
            sf.write(it["out"], (0.2 * np.sin(2 * np.pi * (220 + 20 * (it["id"] % 8)) * t)).astype("float32"), 24000)
            if on_event:
                on_event({"event": "item_done", "item_id": it["id"]})
        return {}


def make_window(out: Path, delay: float = 0.05, port: int = 0, engines=("qwen3", "libra"), **settings):
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(["test"])
    from advtts import EDITION, i18n
    from advtts.settings import Settings

    # wie in main.py: Sprache festlegen, bevor der Katalog mit seinen übersetzten Namen geladen wird
    i18n.set_language(settings.get("ui_language", EDITION["default_language"]))
    from advtts.tts import catalog, runtime
    from advtts.ui.theme import apply_theme

    catalog.is_installed = lambda m: m.engine in engines
    runtime.status = lambda: runtime.RuntimeStatus(True, Path(sys.executable), None, {})
    s = Settings()
    s.output_dir = str(out)
    s.show_tray_icon = False
    for k, v in settings.items():
        setattr(s, k, v)
    i18n.set_language(s.ui_language)
    i18n.apply_language_to_app(app)
    apply_theme(app, s.theme if s.theme != "system" else "light")
    from advtts.ui.main_window import MainWindow

    w = MainWindow(s, app)
    w.client = w.ctrl.client = FakeClient(delay)
    if port:
        s.remote_enabled, s.remote_port = True, port
        w.remote.apply_settings()
    return app, w
