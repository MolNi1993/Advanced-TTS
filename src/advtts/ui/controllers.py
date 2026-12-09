"""Brücke zwischen Hintergrund-Threads und der Qt-Oberfläche (Signale)."""
from __future__ import annotations

import logging
import tempfile
import threading
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .. import paths
from ..i18n import tr
from ..jobs.model import JobItem
from ..jobs.processor import BatchProcessor, Callbacks
from ..settings import Settings
from ..text.lexicon import Lexicon
from ..text.model import ExtractionError
from ..tts.client import WorkerClient, WorkerCrashed, WorkerRequestError, WorkerUnavailable

log = logging.getLogger(__name__)


class ProcessingController(QObject):
    itemChanged = Signal(object)
    statusMessage = Signal(str)
    warning = Signal(str)
    engineInfo = Signal(dict)
    started = Signal()
    finished = Signal()

    def __init__(self, client: WorkerClient, lexicon: Lexicon, parent=None):
        super().__init__(parent)
        self.client = client
        self.lexicon = lexicon
        self.processor: BatchProcessor | None = None
        self.thread: threading.Thread | None = None
        self.started_at = 0.0
        self.busy_lock = threading.Lock()  # verhindert parallele Worker-Nutzung (z. B. Stimmtest)

    @property
    def running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def start(self, items: list[JobItem], settings: Settings) -> None:
        if self.running:
            return
        cb = Callbacks(
            item_changed=lambda it: self.itemChanged.emit(it),
            status=lambda m: self.statusMessage.emit(m),
            engine_info=lambda i: self.engineInfo.emit(i),
            warning=lambda m: self.warning.emit(m),
        )
        self.processor = BatchProcessor(items, settings, self.client, self.lexicon, cb)
        self.started_at = time.monotonic()

        def run():
            with self.busy_lock:
                try:
                    self.processor.run()
                except Exception:  # noqa: BLE001
                    log.error("Batch-Thread-Fehler:\n%s", traceback.format_exc())
                finally:
                    self.finished.emit()

        self.thread = threading.Thread(target=run, name="batch", daemon=True)
        self.thread.start()
        self.started.emit()

    def pause(self):
        if self.processor:
            self.processor.pause()

    def resume(self):
        if self.processor:
            self.processor.resume()

    def cancel_current(self):
        if self.processor:
            self.processor.cancel_current()

    def cancel_all(self):
        if self.processor:
            self.processor.cancel_all()


class TaskRunner(QObject):
    """Führt eine Funktion in einem Hintergrund-Thread aus und meldet das Ergebnis."""

    done = Signal(object)
    failed = Signal(str, str)  # Nutzermeldung, Details
    progress = Signal(object)

    def __init__(self, fn, *args, parent=None, **kwargs):
        super().__init__(parent)
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.cancelled = threading.Event()

    def start(self):
        threading.Thread(target=self._run, name=f"task-{getattr(self.fn, '__name__', 'fn')}", daemon=True).start()
        return self

    def _run(self):
        try:
            res = self.fn(*self.args, **self.kwargs)
            self.done.emit(res)
        except ExtractionError as e:
            self.failed.emit(e.user_message, e.detail)
        except WorkerRequestError as e:
            self.failed.emit(e.message, e.detail)
        except (WorkerUnavailable, WorkerCrashed) as e:
            self.failed.emit(str(e), traceback.format_exc())
        except Exception as e:  # noqa: BLE001
            log.error("Hintergrundaufgabe fehlgeschlagen:\n%s", traceback.format_exc())
            self.failed.emit(str(e) or type(e).__name__, traceback.format_exc())


def synth_preview(client: WorkerClient, busy_lock: threading.Lock, engine: str, load_args: dict, voice_spec: dict, text: str, lang: str, speed: float) -> Path:
    """Erzeugt eine kurze Hörprobe (PCM-16-WAV) und liefert den Pfad."""
    import numpy as np
    import soundfile as sf

    from ..audio.assembler import prepare_chunk
    from ..text.normalize import normalize

    if not busy_lock.acquire(timeout=1):
        raise RuntimeError(tr("Während einer laufenden Umwandlung ist der Stimmtest nicht möglich."))
    try:
        if not client.is_alive():
            client.start()
        client.ensure_engine(engine, load_args)
        tmpdir = Path(tempfile.mkdtemp(prefix="preview_", dir=paths.temp_root()))
        raw = tmpdir / "raw.wav"
        client.request(
            "synth",
            {"engine": engine, "items": [{"id": 0, "text": normalize(text, lang), "lang": lang, "voice": voice_spec, "out": str(raw)}],
             "options": {"batch_size": 1, "retries": 1, "seed": 42}},
            timeout=600,
        )
        audio, sr = sf.read(str(raw), dtype="float32")
        audio = prepare_chunk(audio, sr)
        if abs(speed - 1.0) > 0.01:
            try:
                import subprocess

                from ..audio.encode import find_ffmpeg
                from ..proc import hidden_popen_kwargs

                ff = find_ffmpeg()
                if ff:
                    tmp_in = tmpdir / "in.wav"
                    sf.write(str(tmp_in), audio, sr, subtype="PCM_16")
                    out = tmpdir / "speed.wav"
                    subprocess.run([str(ff), "-y", "-loglevel", "error", "-i", str(tmp_in), "-af", f"atempo={speed:.3f}", str(out)],
                                   capture_output=True, timeout=60, **hidden_popen_kwargs())
                    if out.exists():
                        audio, sr = sf.read(str(out), dtype="float32")
            except Exception:  # noqa: BLE001
                log.debug("Tempoänderung für Vorschau fehlgeschlagen", exc_info=True)
        final = tmpdir / "preview.wav"
        sf.write(str(final), np.concatenate([np.zeros(int(sr * 0.05), np.float32), audio]), sr, subtype="PCM_16")
        return final
    finally:
        busy_lock.release()
