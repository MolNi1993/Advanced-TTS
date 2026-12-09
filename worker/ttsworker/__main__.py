"""Einstiegspunkt: python -m ttsworker"""
from __future__ import annotations

import os
import sys


def _isolate_std_streams():
    """Reserviert die echten stdin/stdout-Pipes exklusiv für das JSON-Protokoll.

    * Alles, was Bibliotheken auf stdout schreiben (auch nativer Code über fd 1),
      landet stattdessen auf stderr und damit im Debug-Protokoll.
    * stdin wird für Bibliotheken und Kindprozesse auf NUL umgeleitet, damit kein
      Kindprozess (z. B. eine Shell, die eine Bibliothek beim Import startet) die
      Protokoll-Pipe erbt oder blockiert. Unter Windows werden dazu auch die
      Win32-Standardhandles umgesetzt.
    """
    proto_out_fd = os.dup(1)  # nicht vererbbar
    proto_in_fd = os.dup(0)  # nicht vererbbar
    os.dup2(2, 1)
    nul = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nul, 0)
    os.close(nul)
    if sys.platform == "win32":
        try:
            import ctypes
            import msvcrt

            k32 = ctypes.windll.kernel32
            k32.SetStdHandle(-10, msvcrt.get_osfhandle(0))  # STD_INPUT_HANDLE -> NUL
            k32.SetStdHandle(-11, msvcrt.get_osfhandle(2))  # STD_OUTPUT_HANDLE -> stderr
        except Exception:  # noqa: BLE001
            pass
    proto_out = os.fdopen(proto_out_fd, "w", encoding="utf-8", buffering=1, newline="\n")
    proto_in = os.fdopen(proto_in_fd, "rb", buffering=0)
    sys.stdout = sys.stderr
    sys.stdin = open(os.devnull, encoding="utf-8")
    return proto_in, proto_out


def main() -> int:
    # Offline-/Datenschutz-Einstellungen VOR allen Importen setzen
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    proto_in, proto_out = _isolate_std_streams()
    venv_site = os.environ.get("ADVTTS_VENV_SITE")
    if venv_site and os.path.isdir(venv_site):
        # Direktstart des Basis-Interpreters: site-packages der venv einbinden (inkl. .pth-Dateien)
        import site

        site.addsitedir(venv_site)
    from .server import Server

    return Server(proto_in, proto_out).run()


if __name__ == "__main__":
    sys.exit(main())
