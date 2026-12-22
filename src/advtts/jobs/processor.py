"""Batch-Verarbeitung: Extraktion → Vorbereitung → Synthese → Zusammensetzen → MP3.

Läuft in einem Hintergrund-Thread. Die GUI wird nur über Callbacks informiert.
Eine fehlerhafte Datei bricht nie den gesamten Batch ab.
"""
from __future__ import annotations

import copy
import logging
import os
import shutil
import threading
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

from .. import APP_SHORT, paths
from ..audio.assembler import StreamingAssembler
from ..audio.encode import EncodeError, encode_mp3, find_ffmpeg
from ..i18n import N_, tr
from ..settings import Settings
from ..text.cleanup import CleanupOptions, clean_text
from ..text.extract import extract_document
from ..text.lexicon import Lexicon
from ..text.model import ExtractionError, parse_structured_text
from ..text.segment import Chunk, build_chunks
from ..tts import catalog
from ..tts.client import WorkerClient, WorkerCrashed, WorkerRequestError, WorkerUnavailable
from . import model as M
from .output import resolve_output, sanitize_filename

log = logging.getLogger(__name__)

# Warnung, die zusätzlich als Meldungsfenster erscheint (siehe MainWindow._warn)
CPU_WARNING = N_("Keine CUDA-fähige GPU verfügbar – die Sprachsynthese läuft auf der CPU und ist deutlich langsamer.")

CHARS_PER_SECOND = {"de": 14.0, "en": 15.0}


class ItemCancelled(Exception):
    pass


class BatchCancelled(Exception):
    pass


class UserError(Exception):
    def __init__(self, message: str, detail: str = ""):
        super().__init__(message)
        self.message = message
        self.detail = detail


@dataclass
class Callbacks:
    item_changed: Callable[[M.JobItem], None] = lambda item: None
    status: Callable[[str], None] = lambda msg: None
    engine_info: Callable[[dict], None] = lambda info: None
    warning: Callable[[str], None] = lambda msg: None


def job_temp_dir(item_id: int) -> Path:
    d = paths.temp_root() / f"job_{os.getpid()}_{item_id}_{int(time.time())}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def stale_temp_dirs() -> list[Path]:
    """Temporäre Ordner früherer (abgestürzter) Programmläufe."""
    out = []
    for d in paths.temp_root().iterdir() if paths.temp_root().exists() else []:
        if not d.is_dir():
            continue
        parts = d.name.split("_")
        if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) == os.getpid():
            continue
        out.append(d)
    return out


def temp_size_mb(dirs: list[Path]) -> float:
    total = 0
    for d in dirs:
        for f in d.rglob("*"):
            try:
                if f.is_file():
                    total += f.stat().st_size
            except OSError:
                pass
    return total / 2**20


def default_output_dir() -> Path:
    docs = Path.home() / "Documents"
    if os.name == "nt":
        try:
            import ctypes.wintypes

            buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
            ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)  # CSIDL_PERSONAL
            if buf.value:
                docs = Path(buf.value)
        except Exception:
            pass
    return docs / APP_SHORT


class BatchProcessor:
    def __init__(self, items: list[M.JobItem], settings: Settings, client: WorkerClient, lexicon: Lexicon, cb: Callbacks):
        self.items = items
        self.s = copy.deepcopy(settings)
        self.client = client
        self.lexicon = lexicon
        self.cb = cb
        self._resume = threading.Event()
        self._resume.set()
        self._cancel_item = threading.Event()
        self._cancel_all = threading.Event()
        self.current: M.JobItem | None = None
        self.paused = False
        self.rate_chars_per_sec: float | None = None  # gemessene Synthesegeschwindigkeit
        self.started = 0.0

    # ------------------------------------------------------------ Steuerung
    def pause(self) -> None:
        self.paused = True
        self._resume.clear()
        self.cb.status(tr("Pausiert – der aktuelle Textabschnitt wird noch fertiggestellt."))

    def resume(self) -> None:
        self.paused = False
        self._resume.set()
        self.cb.status(tr("Verarbeitung wird fortgesetzt."))

    def cancel_current(self) -> None:
        self.paused = False
        self._cancel_item.set()
        self._resume.set()
        self.client.send_cancel()

    def cancel_all(self) -> None:
        self.paused = False
        self._cancel_all.set()
        self._cancel_item.set()
        self._resume.set()
        self.client.send_cancel()

    def _checkpoint(self) -> None:
        if not self._resume.is_set():
            prev = self.current.status if self.current else None
            if self.current:
                self.current.status = M.PAUSED
                self.cb.item_changed(self.current)
            while not self._resume.wait(0.2):
                pass
            if self.current and prev:
                self.current.status = prev
                self.cb.item_changed(self.current)
        if self._cancel_all.is_set():
            raise BatchCancelled()
        if self._cancel_item.is_set():
            raise ItemCancelled()

    # ------------------------------------------------------------ Ablauf
    def run(self) -> None:
        self.started = time.monotonic()
        log.info("Batch startet: %d Einträge, Engine %s, Sprache %s", len(self.items), self.s.engine, self.s.language)
        try:
            for item in self.items:
                if self._cancel_all.is_set():
                    if item.status not in M.FINAL_STATES:
                        item.status = M.CANCELLED
                        self.cb.item_changed(item)
                    continue
                if item.status in (M.DONE, M.SKIPPED):
                    continue
                self._cancel_item.clear()
                self.current = item
                self._process_safe(item)
        finally:
            self.current = None
            log.info("Batch beendet nach %.1fs", time.monotonic() - self.started)

    def _process_safe(self, item: M.JobItem) -> None:
        item.reset()
        item.started = time.monotonic()
        tmp: Path | None = None
        try:
            tmp = job_temp_dir(item.id)
            self._process(item, tmp)
        except ItemCancelled:
            item.status = M.CANCELLED
            log.info("Abgebrochen: %s", item.display_name)
        except BatchCancelled:
            item.status = M.CANCELLED
            log.info("Batch abgebrochen bei %s", item.display_name)
        except ExtractionError as e:
            item.status = M.ERROR
            item.error = e.user_message
            log.error("Fehler bei %s: %s\n%s", item.display_name, e.user_message, e.detail)
        except UserError as e:
            item.status = M.ERROR
            item.error = e.message
            log.error("Fehler bei %s: %s\n%s", item.display_name, e.message, e.detail)
        except EncodeError as e:
            item.status = M.ERROR
            item.error = e.user_message
            log.error("MP3-Fehler bei %s: %s\n%s", item.display_name, e.user_message, e.detail)
        except PermissionError as e:
            item.status = M.ERROR
            item.error = tr("Fehlende Berechtigung: {name}", name=e.filename or e)
            log.error("Berechtigungsfehler bei %s:\n%s", item.display_name, traceback.format_exc())
        except OSError as e:
            item.status = M.ERROR
            item.error = tr("Datei-/Schreibfehler: {error}", error=e.strerror or e)
            log.error("OS-Fehler bei %s:\n%s", item.display_name, traceback.format_exc())
        except Exception as e:  # noqa: BLE001
            item.status = M.ERROR
            item.error = tr("Unerwarteter Fehler: {error}", error=e)
            log.error("Unerwarteter Fehler bei %s:\n%s", item.display_name, traceback.format_exc())
        finally:
            item.finished = time.monotonic()
            if tmp is not None:
                shutil.rmtree(tmp, ignore_errors=True)
            self.cb.item_changed(item)

    def _set(self, item: M.JobItem, status: str) -> None:
        item.status = status
        self.cb.item_changed(item)

    def _process(self, item: M.JobItem, tmp: Path) -> None:
        log.info("=== Verarbeitung: %s (Format %s)", item.display_name, item.fmt)
        # 1) Text
        if item.text_override is not None:
            text = item.text_override
            log.info("Text aus Editor/direkter Eingabe: %d Zeichen", len(text))
        else:
            self._set(item, M.EXTRACTING)

            def prog(i, n, what):
                if what == "OCR" and item.status != M.OCR:
                    self._set(item, M.OCR)

            doc = extract_document(item.source, self.s, progress=prog, cancelled=lambda: self._cancel_item.is_set() or self._cancel_all.is_set())
            item.warnings.extend(doc.warnings)
            text = doc.to_text()
            if self.s.cleanup_enabled:
                text = clean_text(text, CleanupOptions.from_settings(self.s))
            item.extracted_text = text
        self._checkpoint()

        # 2) Vorbereitung
        self._set(item, M.PREPARING)
        blocks = parse_structured_text(text)
        if not blocks:
            raise UserError(tr("Der Text ist leer."))
        plan = build_chunks(
            blocks,
            language=self.s.language,
            max_chars=self.s.max_chunk_chars,
            pause_sentence_ms=self.s.pause_sentence_ms,
            pause_paragraph_ms=self.s.pause_paragraph_ms,
            pause_heading_ms=self.s.pause_heading_ms,
            lexicon=self.lexicon if self.s.use_lexicon else None,
            split_mode=self.s.split_mode,
            split_chars=self.s.split_chars,
        )
        if not plan.chunks:
            raise UserError(tr("Im Text wurde nichts Sprechbares gefunden."))
        langs = plan.languages()
        item.lang = "/".join(sorted(langs)) if len(langs) > 1 else plan.doc_lang if plan.doc_lang in langs else next(iter(langs))
        item.chunks_total = len(plan.chunks)
        item.chars_total = plan.total_chars
        item.est_audio_seconds = sum(len(c.text) / CHARS_PER_SECOND.get(c.lang, 14.0) for c in plan.chunks) / max(0.5, self.s.speed) + sum(
            c.pause_after_ms for c in plan.chunks
        ) / 1000
        log.info(
            "Vorbereitet: %d Zeichen (normalisiert), %d TTS-Chunks, Sprachen %s, geschätzte Dauer %.0fs",
            plan.total_chars,
            len(plan.chunks),
            sorted(langs),
            item.est_audio_seconds,
        )
        self.cb.item_changed(item)

        # 3) Stimmen
        voices = {lg: self._voice_for(lg) for lg in langs}
        for lg, v in voices.items():
            log.info("Stimme %s: %s (%s)", lg, v.id, v.model)

        # 4) Engine laden
        self._ensure_engine(item, voices)
        self._checkpoint()

        # 5) Synthese
        self._set(item, M.SYNTH)
        wav_paths = self._synthesize(item, plan.chunks, voices, tmp)

        # 6) Zusammensetzen
        self._set(item, M.ENCODING)
        out_dir = self._output_dir(item)
        base_name = sanitize_filename(item.output_name or (item.source.stem if item.source else "Text"))
        assembler = StreamingAssembler(tmp, 24000, split_minutes=self.s.split_minutes if self.s.split_mode == "minutes" else 0.0)
        current_section = None
        for ch, wp in zip(plan.chunks, wav_paths):
            if self._cancel_item.is_set() or self._cancel_all.is_set():
                assembler.abort()
                self._checkpoint()
            if self.s.split_mode in ("headings", "chars") and ch.section != current_section:
                assembler.new_section(ch.section_title)
                current_section = ch.section
            audio, sr = sf.read(str(wp), dtype="float32")
            assembler.add(audio, sr, ch.pause_after_ms, ch.section_title, paragraph_end=ch.pause_after_ms >= self.s.pause_paragraph_ms)
        segments = assembler.finish()
        if not segments:
            raise UserError(tr("Es wurde kein Audio erzeugt."))
        item.audio_seconds = assembler.total_seconds() / max(0.5, self.s.speed)
        log.info("Audio zusammengesetzt: %d Teil(e), %.1fs", len(segments), assembler.total_seconds())

        # 7) MP3
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except PermissionError as e:
            raise UserError(tr("Keine Berechtigung, den Ausgabeordner anzulegen: {path}", path=out_dir), repr(e)) from e
        except OSError as e:
            raise UserError(tr("Ausgabeordner kann nicht angelegt werden: {path} ({error})", path=out_dir, error=e.strerror), repr(e)) from e
        if not os.access(out_dir, os.W_OK):
            raise UserError(tr("Keine Schreibberechtigung im Ausgabeordner: {path}", path=out_dir))
        total = len(segments)
        for seg in segments:
            self._checkpoint()
            if total == 1:
                name = base_name
            else:
                suffix = f" - Teil {seg.index + 1:02d}"
                if seg.title:
                    suffix += " - " + sanitize_filename(seg.title)[:60]
                name = base_name + suffix
            target = resolve_output(out_dir / f"{name}.mp3", self.s.on_existing)
            if target is None:
                item.warnings.append(tr("„{name}.mp3“ existiert bereits und wurde übersprungen.", name=name))
                log.info("Übersprungen (existiert): %s", out_dir / f"{name}.mp3")
                continue
            tags = {"title": name if total > 1 else base_name, "artist": APP_SHORT, "album": base_name, "track": f"{seg.index + 1}/{total}", "language": item.lang}
            encode_mp3(seg.path, target, self.s.bitrate_kbps, self.s.mp3_quality, self.s.speed, self.s.loudness_normalize, tags)
            item.outputs.append(target)
            log.info("Ausgabe geschrieben: %s (%.1f MB)", target, target.stat().st_size / 2**20)
        if not item.outputs and item.warnings:
            item.status = M.SKIPPED
        else:
            item.status = M.DONE
        log.info("=== Fertig: %s in %.1fs", item.display_name, time.monotonic() - item.started)

    # ------------------------------------------------------------ Hilfen
    def _output_dir(self, item: M.JobItem) -> Path:
        if self.s.output_next_to_source and item.source is not None and not item.remote:
            return item.source.parent
        if self.s.output_dir:
            return Path(self.s.output_dir)
        return default_output_dir()

    def _voice_for(self, lang: str) -> catalog.Voice:
        vid = self.s.voice_de if lang == "de" else self.s.voice_en
        v = catalog.voice_by_id(vid) if vid else None
        if v is not None and v.engine != self.s.engine:
            v = None
        if v is not None:
            m = catalog.model_by_id(v.model)
            if m is None or not catalog.is_installed(m):
                log.warning("Gewählte Stimme %s benötigt nicht installiertes Modell %s", v.id, v.model)
                v = None
        if v is None:
            v = catalog.default_voice(self.s.engine, lang)
        if v is None:
            raise UserError(
                tr(
                    "Für die gewählte TTS-Engine ist kein Modell bzw. keine Stimme installiert. "
                    "Bitte unter „Modelle“ das Modell herunterladen."
                )
            )
        return v

    def _load_args(self, voices: dict[str, catalog.Voice]) -> dict:
        if self.s.engine == "qwen3":
            models = {}
            for mid in ("qwen3-base-1.7b", "qwen3-custom-1.7b"):
                m = catalog.model_by_id(mid)
                if m and catalog.is_installed(m):
                    models[m.role] = str(m.local_dir)
            needed = sorted({catalog.model_by_id(v.model).role for v in voices.values()})
            return {"models": models, "device": self.s.device, "precision": self.s.precision, "preload": needed}
        return {}

    def _ensure_engine(self, item: M.JobItem, voices: dict[str, catalog.Voice]) -> None:
        prev = item.status
        try:
            if not self.client.is_alive():
                self._set(item, M.LOADING)
                self.cb.status(tr("TTS-Laufzeit wird gestartet …"))
                hello = self.client.start()
                if not hello.get("cuda_available") and self.s.engine == "qwen3":
                    self.cb.warning(tr(CPU_WARNING))
            args = self._load_args(voices)
            if not self.client.loaded or self.client.loaded.get("engine") != self.s.engine:
                self._set(item, M.LOADING)
                self.cb.status(tr("TTS-Modell wird geladen …"))
            info = self.client.ensure_engine(self.s.engine, args)
            self.cb.engine_info({**self.client.hello, **info})
            for v in voices.values():
                self.client.request("prepare_voice", {"engine": self.s.engine, "voice": v.spec}, timeout=600)
        except WorkerUnavailable as e:
            raise UserError(tr("{error} Bitte unter „Modelle“ die TTS-Laufzeit installieren.", error=str(e))) from e
        except WorkerRequestError as e:
            raise UserError(self._explain(e), e.detail) from e
        except WorkerCrashed as e:
            raise UserError(tr("Der TTS-Prozess ist beim Laden abgestürzt."), str(e)) from e
        finally:
            if item.status == M.LOADING:
                item.status = prev
        self.cb.status("")

    @staticmethod
    def _explain(e: WorkerRequestError) -> str:
        if e.code == "oom":
            return tr("Nicht genug Grafikspeicher (VRAM). Bitte andere GPU-Anwendungen schließen oder die Stapelgröße verringern.")
        if e.code == "model_missing":
            return tr("{message} Bitte unter „Modelle“ herunterladen.", message=e.message)
        if e.code == "dependency":
            return tr("{message} Bitte die TTS-Laufzeit neu installieren.", message=e.message)
        if e.code == "cuda":
            return tr("CUDA-Fehler bei der Sprachsynthese: {message}", message=e.message)
        return e.message

    def _synthesize(self, item: M.JobItem, chunks: list[Chunk], voices: dict, tmp: Path) -> list[Path]:
        wav_paths = [tmp / f"chunk_{c.index:05d}.wav" for c in chunks]
        pending = [c for c in chunks]
        batch_size = self.s.batch_size if self.s.engine == "qwen3" else 1
        req_size = max(batch_size * 2, 4)
        crash_retries = 0
        oom_mode = False
        t_synth = time.monotonic()
        chars_done = 0
        while pending:
            self._checkpoint()
            group = pending[:req_size]
            items = [
                {"id": c.index, "text": c.text, "lang": c.lang, "voice": voices[c.lang].spec, "out": str(wav_paths[c.index])}
                for c in group
            ]
            done_ids: set[int] = set()

            def on_event(msg, _group=group):
                nonlocal chars_done
                if msg.get("event") == "item_done":
                    cid = int(msg["item_id"])
                    done_ids.add(cid)
                    item.chunks_done += 1
                    ch = chunks[cid]
                    chars_done += len(ch.text)
                    elapsed = time.monotonic() - t_synth
                    if elapsed > 2 and chars_done > 0:
                        self.rate_chars_per_sec = chars_done / elapsed
                    if msg.get("warning"):
                        log.warning("Abschnitt %d: Auffällige Audiodauer (%s) – bester Versuch wird verwendet", cid, msg["warning"])
                    self.cb.item_changed(item)
                elif msg.get("event") == "warning":
                    log.warning("Worker: %s", msg.get("message"))
                    self.cb.status(msg.get("message", ""))

            opts = {"batch_size": 1 if oom_mode else batch_size, "retries": 2, "seed": 1234 + item.id}
            try:
                res = self.client.request("synth", {"engine": self.s.engine, "items": items, "options": opts}, timeout=None, on_event=on_event)
                if res.get("oom_downgrades"):
                    log.warning("%d OOM-Rückfälle in diesem Stapel", res["oom_downgrades"])
            except WorkerRequestError as e:
                if e.code == "oom" and not oom_mode:
                    log.warning("OOM – Wiederholung mit Stapelgröße 1")
                    oom_mode = True
                    self.cb.warning(tr("Grafikspeicher knapp – es wird mit kleineren Stapeln weitergearbeitet."))
                    pending = [c for c in pending if c.index not in done_ids]
                    continue
                raise UserError(self._explain(e), e.detail) from e
            except WorkerCrashed as e:
                crash_retries += 1
                log.error("Worker abgestürzt (%s) – Neustart %d", e, crash_retries)
                if crash_retries > 2:
                    raise UserError(tr("Der TTS-Prozess ist wiederholt abgestürzt. Details im Debug-Protokoll."), str(e)) from e
                self.client.stop(force=True)
                self._ensure_engine(item, voices)
                self._set(item, M.SYNTH)
                pending = [c for c in pending if c.index not in done_ids]
                continue
            pending = [c for c in pending if c.index not in done_ids]
            if self._cancel_item.is_set() or self._cancel_all.is_set():
                self._checkpoint()
            if res.get("cancelled"):
                self._checkpoint()
        missing = [p for p in wav_paths if not p.exists()]
        if missing:
            raise UserError(tr("{n} Textabschnitte konnten nicht erzeugt werden.", n=len(missing)))
        return wav_paths

    def eta_seconds(self) -> float | None:
        item = self.current
        if item is None or self.rate_chars_per_sec is None or item.chunks_total == 0:
            return None
        frac_left = 1 - item.chunks_done / item.chunks_total
        return item.chars_total * frac_left / self.rate_chars_per_sec
