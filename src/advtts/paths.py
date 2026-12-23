"""Zentrale Pfadverwaltung.

Alle veränderlichen Daten liegen unter %LOCALAPPDATA%\\Advanced TTS (Windows)
bzw. $XDG_DATA_HOME/advanced-tts, normalerweise ~/.local/share/advanced-tts (Linux).
Die Umgebungsvariable ADVTTS_HOME überschreibt den Datenordner (Tests).

Beim ersten Start wird der Datenordner einer Vorgängerversion (LEGACY_DATA_DIR_NAMES) samt Modellen und
TTS-Laufzeit übernommen (umbenannt), damit nichts erneut heruntergeladen werden muss.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from . import DATA_DIR_NAME, LEGACY_DATA_DIR_NAMES

_data_dir_cache: Path | None = None
migration_note: str = ""


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def install_dir() -> Path:
    """Ordner, in dem die EXE (bzw. das Projekt) liegt."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    # src/advtts/paths.py -> Projektwurzel
    return Path(__file__).resolve().parents[2]


def resource_dir() -> Path:
    """Gebündelte, schreibgeschützte Ressourcen (Icons, Worker-Quellcode …)."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", install_dir()))
    return install_dir()


def data_dir() -> Path:
    global _data_dir_cache
    if _data_dir_cache is not None:
        return _data_dir_cache
    override = os.environ.get("ADVTTS_HOME")
    if override:
        base = Path(override)
    else:
        if sys.platform == "win32":
            root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        else:
            xdg = os.environ.get("XDG_DATA_HOME", "")
            root = Path(xdg) if os.path.isabs(xdg) else Path.home() / ".local" / "share"
        base = root / DATA_DIR_NAME
        if not base.exists():
            base = _migrate_legacy(root, base)
    base.mkdir(parents=True, exist_ok=True)
    _data_dir_cache = base
    return base


def _migrate_legacy(root: Path, target: Path) -> Path:
    """Übernimmt den Datenordner der Vorgängerversion (gleiches Laufwerk → nur Umbenennen)."""
    global migration_note
    for name in LEGACY_DATA_DIR_NAMES:
        old = root / name
        if not (old / "settings.json").exists() and not (old / "models").exists():
            continue
        if _used_by_other_edition(old):
            continue
        try:
            os.rename(old, target)
        except OSError as e:
            # z. B. weil die alte Version noch läuft: diesmal den alten Ordner weiterverwenden
            migration_note = f"legacy data folder kept ({type(e).__name__})"
            return old
        try:
            _repair_after_move(old, target)
        except Exception as e:  # noqa: BLE001
            migration_note = f"moved, repair incomplete: {e!r}"
        else:
            migration_note = "legacy data folder moved"
        return target
    return target


def _used_by_other_edition(folder: Path) -> bool:
    """Ordner, die schon Version 3 oder neuer benutzt, gehören zu einer anderen Ausgabe und bleiben unberührt."""
    try:
        return "remote_enabled" in json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False


def _repair_after_move(old: Path, new: Path) -> None:
    """Absolute Pfade nach dem Umbenennen nachziehen (venv-Konfiguration, Einstellungen)."""
    # 1) Python-venv der TTS-Laufzeit: „home“ zeigt auf den alten Ordner (bzw. einen
    #    Verzeichnis-Link dorthin). Auf den echten Interpreter-Ordner im neuen Ort umstellen.
    cfg = new / "runtime" / "venv" / "pyvenv.cfg"
    pydir = new / "runtime" / "python"
    if cfg.exists() and pydir.is_dir():
        real = [d for d in sorted(pydir.glob("cpython-3.*"), reverse=True)
                if d.is_dir() and not d.is_symlink() and not _is_junction(d) and (d / "python.exe").exists()]
        if real:
            lines = cfg.read_text(encoding="utf-8", errors="replace").splitlines()
            out = [f"home = {real[0]}" if ln.split("=", 1)[0].strip().lower() == "home" else ln for ln in lines]
            cfg.write_text("\n".join(out) + "\n", encoding="utf-8")
    # 2) In JSON-Dateien gespeicherte Pfade (z. B. LibreOffice-Pfad in den Einstellungen)
    old_s, new_s = str(old), str(new)
    for f in (new / "settings.json", new / "runtime" / "runtime.json"):
        if not f.exists():
            continue
        txt = f.read_text(encoding="utf-8", errors="replace")
        enc_old, enc_new = json.dumps(old_s)[1:-1], json.dumps(new_s)[1:-1]
        if enc_old in txt:
            # nur ganze Pfadpräfixe ersetzen (danach Trenner oder Stringende)
            txt2 = re.sub(re.escape(enc_old) + r'(?=\\\\|/|")', lambda _m: enc_new, txt)
            f.write_text(txt2, encoding="utf-8")


def _is_junction(p: Path) -> bool:
    try:
        return bool(getattr(p, "is_junction", lambda: False)())
    except OSError:
        return False


def _sub(name: str) -> Path:
    p = data_dir() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def user_folder(kind: str, fallback: str) -> Path:
    """Persönlicher Ordner des Benutzers (DOCUMENTS, DESKTOP …) – unter Linux aus user-dirs.dirs, z. B. ~/Dokumente."""
    home = Path.home()
    if sys.platform == "linux":
        cfg = os.environ.get("XDG_CONFIG_HOME", "")
        base = Path(cfg) if os.path.isabs(cfg) else home / ".config"
        try:
            m = re.search(rf'^\s*XDG_{kind}_DIR="(.*)"\s*$', (base / "user-dirs.dirs").read_text(encoding="utf-8"), re.M)
        except (OSError, ValueError):
            m = None
        if m:
            value = m.group(1).replace("$HOME", str(home)).replace("\\", "")
            # zeigt der Eintrag auf den Benutzerordner selbst, ist er abgeschaltet
            if os.path.isabs(value) and Path(value) != home:
                return Path(value)
    return home / fallback


def models_dir() -> Path:
    return _sub("models")


def logs_dir() -> Path:
    return _sub("logs")


def temp_root() -> Path:
    return _sub("temp")


def runtime_dir() -> Path:
    """Python-Laufzeit für die TTS-Worker (PyTorch/CUDA)."""
    return _sub("runtime")


def voices_dir() -> Path:
    """Benutzerdefinierte Stimmen (Referenzaufnahmen)."""
    return _sub("voices")


def tools_dir() -> Path:
    """Vom Programm verwaltete Hilfsprogramme (z. B. heruntergeladenes ffmpeg)."""
    return _sub("tools")


def settings_file() -> Path:
    return data_dir() / "settings.json"


def lexicon_file() -> Path:
    return data_dir() / "pronunciation.json"


def worker_source_dir() -> Path:
    """Quellcode des TTS-Workers (wird mit der Laufzeit-Python ausgeführt)."""
    for cand in (install_dir() / "worker", resource_dir() / "worker"):
        if (cand / "ttsworker" / "__main__.py").exists():
            return cand
    return install_dir() / "worker"


def bundled_tools_dir() -> Path:
    """Mit dem Release ausgelieferte Werkzeuge (ffmpeg, tesseract, uv, sdocx …)."""
    return install_dir() / "tools"


def bundled_voices_dir() -> Path:
    for cand in (install_dir() / "voices", resource_dir() / "voices", install_dir() / "assets" / "voices"):
        if cand.exists():
            return cand
    return install_dir() / "voices"


def assets_dir() -> Path:
    for cand in (resource_dir() / "assets", install_dir() / "assets"):
        if cand.exists():
            return cand
    return resource_dir() / "assets"
