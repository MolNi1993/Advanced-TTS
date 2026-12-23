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
from ..langs import CHARS_PER_SECOND, name as lang_name
from ..settings import Settings
from ..text.cleanup import CleanupOptions, clean_text
from ..text.extract import extract_document
from ..text.lexicon import Lexicon
from ..text.model import ExtractionError, parse_structured_text
from ..text.segment import Chunk, build_chunks
from ..tts import catalog
from ..tts.client import WorkerClient, WorkerCrashed, WorkerRequestError, WorkerUnavailable
from . import model as M
from .output import resolve_output, sanitize_filename, shorten

log = logging.getLogger(__name__)

# Warnung, die zusätzlich als Meldungsfenster erscheint (siehe MainWindow._warn)
CPU_WARNING = N_("Keine CUDA-fähige GPU verfügbar – die Sprachsynthese läuft auf der CPU und ist deutlich langsamer.")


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
    docs = paths.user_folder("DOCUMENTS", "Documents")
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
        self._t_synth = 0.0  # Sprechzeit und Zeichen des laufenden Dokuments (für die Restzeit)
        self._chars_done = 0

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
            fallback_language=self.s.ui_language if self.s.ui_language in CHARS_PER_SECOND else "de",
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

        # 4) und 5) Je Engine: Modell laden, dann alle Abschnitte ihrer Sprachen sprechen. So wird bei
        # gemischten Texten auch mit wenig Grafikspeicher höchstens einmal je Engine geladen.
        wav_paths = [tmp / f"chunk_{c.index:05d}.wav" for c in plan.chunks]
        self._t_synth, self._chars_done = 0.0, 0
        for engine in dict.fromkeys(voices[c.lang].engine for c in plan.chunks):
            mine = {lg: v for lg, v in voices.items() if v.engine == engine}
            self._ensure_engine(item, list(mine.values()))
            self._checkpoint()
            self._set(item, M.SYNTH)
            self._synthesize(item, plan.chunks, [c for c in plan.chunks if c.lang in mine], mine, wav_paths)
        missing = [p for p in wav_paths if not p.exists()]
        if missing:
            raise UserError(tr("{n} Textabschnitte konnten nicht erzeugt werden.", n=len(missing)))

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
                suffix = " - " + sanitize_filename(tr("Teil {n}", n=f"{seg.index + 1:02d}"))
                if seg.title:
                    suffix += " - " + shorten(sanitize_filename(seg.title)[:60], 60)
                name = shorten(base_name, 150) + suffix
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
        want = self.s.voices.get(lang, "")
        v = catalog.voice_for(self.s.engine, lang, want)
        if v is None:
            if catalog.engine_for(self.s.engine, lang) == catalog.FALLBACK_ENGINE:
                raise UserError(
                    tr(
                        "Für {language} wird das Modell Libra-TTS benötigt (rund 1 GB). Bitte unter „Modelle“ herunterladen.",
                        language=lang_name(lang),
                    )
                )
            raise UserError(
                tr(
                    "Für die gewählte TTS-Engine ist kein Modell bzw. keine Stimme installiert. "
                    "Bitte unter „Modelle“ das Modell herunterladen."
                )
            )
        if want and v.id != want:
            log.warning("Gewählte Stimme %s ist nicht verfügbar – %s wird verwendet", want, v.id)
        return v

    def _ensure_engine(self, item: M.JobItem, voices: list[catalog.Voice]) -> str:
        """Lädt die Engine der übergebenen Stimmen (alle von derselben Engine)."""
        engine = voices[0].engine
        prev = item.status
        try:
            if not self.client.is_alive():
                self._set(item, M.LOADING)
                self.cb.status(tr("TTS-Laufzeit wird gestartet …"))
                hello = self.client.start()
                if not hello.get("cuda_available") and engine == "qwen3":
                    self.cb.warning(tr(CPU_WARNING))
            args = catalog.load_args(engine, self.s, sorted({catalog.model_by_id(v.model).role for v in voices}))
            if engine not in self.client.engines:
                self._set(item, M.LOADING)
                self.cb.status(tr("TTS-Modell wird geladen …"))
            info = self.client.ensure_engine(engine, args)
            self.cb.engine_info({**self.client.hello, **info})
            for v in voices:
                self.client.request("prepare_voice", {"engine": engine, "voice": v.spec}, timeout=600)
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
        return engine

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

    def _synthesize(self, item: M.JobItem, chunks: list[Chunk], todo: list[Chunk], voices: dict, wav_paths: list[Path]) -> None:
        """Spricht die Abschnitte „todo“ (alle mit derselben Engine); chunks sind alle Abschnitte des Dokuments."""
        pending = list(todo)
        engine = next(iter(voices.values())).engine
        # Libra-TTS rechnet auf der GPU in größeren Stapeln kaum langsamer als einzeln
        batch_size = {"qwen3": self.s.batch_size, "libra": max(8, self.s.batch_size)}.get(engine, 1)
        req_size = max(batch_size * 2, 4)
        crash_retries = 0
        oom_mode = False
        t_synth = time.monotonic() - self._t_synth  # Sprechzeit der vorherigen Engine mitzählen
        while pending:
            self._checkpoint()
            group = pending[:req_size]
            items = [
                {"id": c.index, "text": c.text, "lang": c.lang, "voice": voices[c.lang].spec, "out": str(wav_paths[c.index])}
                for c in group
            ]
            done_ids: set[int] = set()

            def on_event(msg, _group=group):
                if msg.get("event") == "item_done":
                    cid = int(msg["item_id"])
                    done_ids.add(cid)
                    item.chunks_done += 1
                    ch = chunks[cid]
                    self._chars_done += len(ch.text)
                    self._t_synth = time.monotonic() - t_synth
                    if self._t_synth > 2:
                        self.rate_chars_per_sec = self._chars_done / self._t_synth
                    if msg.get("warning"):
                        log.warning("Abschnitt %d: Auffällige Audiodauer (%s) – bester Versuch wird verwendet", cid, msg["warning"])
                    self.cb.item_changed(item)
                elif msg.get("event") == "warning":
                    log.warning("Worker: %s", msg.get("message"))
                    self.cb.status(msg.get("message", ""))

            opts = {"batch_size": 1 if oom_mode else batch_size, "retries": 2, "seed": 1234 + item.id}
            try:
                res = self.client.request("synth", {"engine": engine, "items": items, "options": opts}, timeout=None, on_event=on_event)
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
                self._ensure_engine(item, list(voices.values()))
                self._set(item, M.SYNTH)
                pending = [c for c in pending if c.index not in done_ids]
                continue
            pending = [c for c in pending if c.index not in done_ids]
            if self._cancel_item.is_set() or self._cancel_all.is_set():
                self._checkpoint()
            if res.get("cancelled"):
                self._checkpoint()

    def eta_seconds(self) -> float | None:
        item = self.current
        if item is None or self.rate_chars_per_sec is None or item.chunks_total == 0:
            return None
        frac_left = 1 - item.chunks_done / item.chunks_total
        return item.chars_total * frac_left / self.rate_chars_per_sec
