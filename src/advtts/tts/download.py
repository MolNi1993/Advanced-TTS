"""Modell-Downloads von Hugging Face (nur für die Installation; danach offline).

Es werden ausschließlich Modelldateien heruntergeladen – keine Telemetrie,
keine Übertragung von Texten. Downloads sind fortsetzbar (.part-Dateien).
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import APP_SLUG, APP_VERSION
from ..i18n import tr
from .catalog import MARKER, ModelDef

log = logging.getLogger(__name__)

HF = "https://huggingface.co"
USER_AGENT = f"{APP_SLUG}/{APP_VERSION} (model download)"


class DownloadError(Exception):
    pass


class DownloadCancelled(Exception):
    pass


@dataclass
class RemoteFile:
    path: str
    size: int


def _open(url: str, headers: dict | None = None, timeout: float = 60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def list_files(m: ModelDef) -> list[RemoteFile]:
    if m.files:
        out = []
        for f in m.files:
            out.append(RemoteFile(f, _remote_size(m, f)))
        return out
    url = f"{HF}/api/models/{m.hf_repo}/tree/{m.revision}?recursive=true"
    try:
        with _open(url) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        raise DownloadError(tr("Dateiliste von {repo} konnte nicht abgerufen werden: {error}", repo=m.hf_repo, error=e)) from e
    files = []
    for it in data:
        if it.get("type") != "file":
            continue
        p = it["path"]
        if p.split("/")[-1].startswith("."):
            continue
        size = (it.get("lfs") or {}).get("size") or it.get("size") or 0
        files.append(RemoteFile(p, int(size)))
    return files


def _remote_size(m: ModelDef, path: str) -> int:
    url = f"{HF}/{m.hf_repo}/resolve/{m.revision}/{urllib.parse.quote(path)}"
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            return int(r.headers.get("X-Linked-Size") or r.headers.get("Content-Length") or 0)
    except Exception:  # noqa: BLE001
        return 0


ProgressCb = Callable[[int, int, str], None]  # (bytes_done, bytes_total, aktuelle Datei)


def download_model(m: ModelDef, progress: ProgressCb | None = None, cancelled: Callable[[], bool] | None = None) -> None:
    target = m.local_dir
    target.mkdir(parents=True, exist_ok=True)
    files = list_files(m)
    total = sum(f.size for f in files)
    done = 0
    log.info("Download %s: %d Dateien, %.1f MB -> %s", m.id, len(files), total / 2**20, target)
    for f in files:
        dest = target / f.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and (f.size == 0 or dest.stat().st_size == f.size):
            done += dest.stat().st_size
            if progress:
                progress(done, total, f.path)
            continue
        part = dest.with_name(dest.name + ".part")
        url = f"{HF}/{m.hf_repo}/resolve/{m.revision}/{urllib.parse.quote(f.path)}"
        attempt = 0
        while True:
            attempt += 1
            have = part.stat().st_size if part.exists() else 0
            headers = {"Range": f"bytes={have}-"} if have else {}
            try:
                with _open(url, headers, timeout=120) as r:
                    if have and r.status != 206:
                        have = 0  # Server unterstützt kein Fortsetzen
                    mode = "ab" if have else "wb"
                    base_done = done
                    with open(part, mode) as fh:
                        got = have
                        last = 0.0
                        while True:
                            if cancelled and cancelled():
                                raise DownloadCancelled()
                            buf = r.read(1024 * 1024)
                            if not buf:
                                break
                            fh.write(buf)
                            got += len(buf)
                            now = time.monotonic()
                            if progress and now - last > 0.2:
                                progress(base_done + got, total, f.path)
                                last = now
                if f.size and part.stat().st_size < f.size and attempt < 8:
                    log.warning("Verbindung vorzeitig beendet bei %s (%d/%d) – setze fort", f.path, part.stat().st_size, f.size)
                    continue
                break
            except DownloadCancelled:
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                if attempt >= 5:
                    raise DownloadError(tr("Download von {path} fehlgeschlagen: {error}", path=f.path, error=e)) from e
                log.warning("Download-Fehler (%s), Versuch %d – setze fort", e, attempt)
                time.sleep(min(30, 2 * attempt))
        if f.size and part.stat().st_size != f.size:
            raise DownloadError(
                tr("{path}: unvollständig ({got} von {total} Bytes)", path=f.path, got=part.stat().st_size, total=f.size)
            )
        os.replace(part, dest)
        done += dest.stat().st_size
        if progress:
            progress(done, total, f.path)
    (target / MARKER).write_text(
        json.dumps({"model": m.id, "repo": m.hf_repo, "version": m.version, "installed": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "files": [f.path for f in files]}, indent=2),
        encoding="utf-8",
    )
    log.info("Modell %s installiert", m.id)


def free_space_mb(path: Path) -> float:
    try:
        return shutil.disk_usage(path).free / 2**20
    except OSError:
        return float("inf")
