"""Verwaltung der TTS-Laufzeit (eigene Python-Umgebung mit PyTorch + CUDA).

Die GUI selbst enthält kein PyTorch. Die KI-Inferenz läuft in einem separaten
Prozess mit einer eigenen Python-Umgebung, die beim ersten Start geführt
installiert wird (oder bereits im Programmordner mitgeliefert ist):

    %LOCALAPPDATA%\\Advanced TTS\\runtime\\venv\\Scripts\\python.exe   (Windows)
    ~/.local/share/advanced-tts/runtime/venv/bin/python                  (Linux)

Für die Installation wird das mitgelieferte Werkzeug „uv“ verwendet.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import paths
from ..i18n import tr
from ..proc import hidden_popen_kwargs, run_hidden

log = logging.getLogger(__name__)

PYTHON_VERSION = "3.12"
TORCH_VERSION = "2.8.0"
TORCHAUDIO_VERSION = "2.8.0"
PACKAGES = [
    "qwen-tts==0.1.1",
    "faster-qwen3-tts==0.3.2",
    "piper-tts==1.8.0",
    "soundfile",
    "librosa",
    "numpy<2.3",
]
RUNTIME_SPEC_VERSION = 1


@dataclass
class RuntimeStatus:
    installed: bool
    python: Path | None
    location: Path | None
    info: dict


def candidate_dirs() -> list[Path]:
    return [paths.install_dir() / "runtime", paths.runtime_dir()]


def find_runtime_python() -> Path | None:
    for base in candidate_dirs():
        for py in (base / "venv" / "Scripts" / "python.exe", base / "venv" / "bin" / "python", base / "python" / "python.exe"):
            if py.is_file() and (base / "runtime.json").exists():
                return py
    override = os.environ.get("ADVTTS_RUNTIME_PYTHON")
    if override and Path(override).exists():
        return Path(override)
    return None


def direct_launch(py: Path) -> tuple[Path, Path] | None:
    """Basis-Interpreter und site-packages der venv, um den venv-Starter (uv-Trampolin) zu umgehen.

    Manche Systeme blockieren das Weiterreichen über den Verzeichnis-Link, den uv für die
    Python-Installation anlegt („uv trampoline failed to spawn Python child process“). Dann wird
    der echte Interpreter direkt gestartet und die site-packages der venv im Worker eingebunden.
    """
    venv = py.parent.parent
    site = venv / "Lib" / "site-packages"
    if not site.is_dir():
        return None
    homes: list[Path] = []
    # zuerst echte Verzeichnisse (keine Verzeichnis-Links/Junctions) der uv-Python-Installation
    pydir = venv.parent / "python"
    if pydir.is_dir():
        for d in sorted(pydir.glob("cpython-3.12.*"), reverse=True):
            try:
                if d.is_dir() and not d.is_symlink() and not (hasattr(d, "is_junction") and d.is_junction()):
                    homes.append(d)
            except OSError:
                pass
    try:
        for line in (venv / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace").splitlines():
            k, _, v = line.partition("=")
            if k.strip().lower() == "home" and v.strip():
                home = Path(v.strip())
                homes += [Path(os.path.realpath(home)), home]
    except OSError:
        pass
    for h in homes:
        exe = h / ("python.exe" if sys.platform == "win32" else "bin/python3")
        if exe.is_file():
            return exe, site
    return None


def status() -> RuntimeStatus:
    py = find_runtime_python()
    if py is None:
        return RuntimeStatus(False, None, None, {})
    base = py.parents[2] if py.parent.name in ("Scripts", "bin") else py.parent.parent
    info = {}
    try:
        info = json.loads((base / "runtime.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    return RuntimeStatus(True, py, base, info)


def find_uv() -> Path | None:
    exe = "uv.exe" if sys.platform == "win32" else "uv"
    for c in (paths.bundled_tools_dir() / "uv" / exe, paths.bundled_tools_dir() / exe, paths.tools_dir() / exe):
        if c.is_file():
            return c
    w = shutil.which("uv")
    return Path(w) if w else None


def cuda_index_for_driver() -> tuple[str, str]:
    """Wählt den PyTorch-CUDA-Build passend zum installierten NVIDIA-Treiber."""
    from ..sysinfo import query_nvidia_gpus

    gpus = query_nvidia_gpus()
    if not gpus:
        return "cpu", "https://download.pytorch.org/whl/cpu"
    try:
        major = float(gpus[0].driver.split(".")[0])
    except ValueError:
        major = 0
    if major >= 570:
        return "cu128", "https://download.pytorch.org/whl/cu128"
    if major >= 560:
        return "cu126", "https://download.pytorch.org/whl/cu126"
    return "cpu", "https://download.pytorch.org/whl/cpu"


def estimated_download_mb(variant: str) -> int:
    return 3600 if variant.startswith("cu") else 900


LineCb = Callable[[str], None]


def _run_stream(cmd: list[str], env: dict, on_line: LineCb | None, cancelled: Callable[[], bool] | None) -> int:
    log.info("Starte: %s", " ".join(cmd))
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, **hidden_popen_kwargs()
    )
    assert proc.stdout is not None
    buf = b""
    while True:
        ch = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
        if not ch:
            break
        buf += ch
        parts = re.split(rb"[\r\n]", buf)
        buf = parts[-1]
        for p in parts[:-1]:
            line = p.decode("utf-8", "replace").strip()
            if line:
                log.info("[uv] %s", line)
                if on_line:
                    on_line(line)
        if cancelled and cancelled():
            proc.kill()
            raise RuntimeError(tr("Installation abgebrochen"))
    return proc.wait()


def install_runtime(on_line: LineCb | None = None, cancelled: Callable[[], bool] | None = None, target: Path | None = None) -> Path:
    uv = find_uv()
    if uv is None:
        raise RuntimeError(tr("Das Installationswerkzeug „uv“ fehlt im Programmordner ({path}).", path=paths.bundled_tools_dir() / "uv"))
    base = target or paths.runtime_dir()
    base.mkdir(parents=True, exist_ok=True)
    variant, index = cuda_index_for_driver()
    env = dict(os.environ)
    env.update(
        {
            "UV_PYTHON_INSTALL_DIR": str(base / "python"),
            "UV_CACHE_DIR": str(base / "uv-cache"),
            "UV_NO_PROGRESS": "1",
            "UV_LINK_MODE": "copy",
            "UV_HTTP_TIMEOUT": "300",
            "PYTHONUTF8": "1",
        }
    )
    steps = [
        (tr("Python wird installiert …"), [str(uv), "python", "install", PYTHON_VERSION]),
        (
            tr("Virtuelle Umgebung wird erstellt …"),
            [str(uv), "venv", str(base / "venv"), "--python", PYTHON_VERSION, "--python-preference", "only-managed", "--clear"],
        ),
    ]
    vpy = base / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    steps.append(
        (
            tr("PyTorch ({variant}) wird installiert – das kann einige Minuten dauern …", variant=variant),
            [str(uv), "pip", "install", "--python", str(vpy), f"torch=={TORCH_VERSION}", f"torchaudio=={TORCHAUDIO_VERSION}", "--index-url", index],
        )
    )
    steps.append((tr("TTS-Bibliotheken werden installiert …"), [str(uv), "pip", "install", "--python", str(vpy), *PACKAGES]))
    for title, cmd in steps:
        if on_line:
            on_line(title)
        code = _run_stream(cmd, env, on_line, cancelled)
        if code != 0:
            raise RuntimeError(
                tr(
                    "Installationsschritt fehlgeschlagen ({step}), Code {code}. Details im Debug-Protokoll.",
                    step=title.strip(" .…"),
                    code=code,
                )
            )
    # Prüfung
    res = run_hidden([str(vpy), "-c", "import torch, qwen_tts, piper; print(torch.__version__, torch.cuda.is_available())"], timeout=600, env=env)
    log.info("Laufzeitprüfung: %s %s", res.stdout.strip(), res.stderr.strip()[-2000:])
    if res.returncode != 0:
        raise RuntimeError(tr("Die installierte Laufzeit lässt sich nicht starten. Details im Debug-Protokoll."))
    (base / "runtime.json").write_text(
        json.dumps(
            {"spec": RUNTIME_SPEC_VERSION, "variant": variant, "torch": TORCH_VERSION, "python": PYTHON_VERSION,
             "installed": time.strftime("%Y-%m-%d %H:%M:%S"), "check": res.stdout.strip()},
            indent=2,
        ),
        encoding="utf-8",
    )
    shutil.rmtree(base / "uv-cache", ignore_errors=True)
    return vpy


def worker_env() -> dict:
    env = dict(os.environ)
    env.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "DO_NOT_TRACK": "1",
            "GRADIO_ANALYTICS_ENABLED": "False",
            "HF_HOME": str(paths.data_dir() / "hf_home"),
            "NUMBA_CACHE_DIR": str(paths.data_dir() / "numba_cache"),
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONNOUSERSITE": "1",
            "PYTHONPATH": str(paths.worker_source_dir()),
        }
    )
    for k in ("PYTHONHOME", "VIRTUAL_ENV", "CONDA_PREFIX"):
        env.pop(k, None)
    return env
