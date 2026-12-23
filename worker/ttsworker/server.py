"""JSON-Zeilen-Protokoll des TTS-Workers."""
from __future__ import annotations

import json
import logging
import queue
import sys
import threading
import time
import traceback
from typing import Any

from . import PROTOCOL_VERSION

log = logging.getLogger("ttsworker")


class WorkerError(Exception):
    def __init__(self, code: str, message: str, detail: str = ""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail


class Server:
    def __init__(self, proto_in, proto_out):
        self.inp = proto_in
        self.out = proto_out
        self.out_lock = threading.Lock()
        self.inbox: "queue.Queue[dict]" = queue.Queue()
        self.cancel_flag = threading.Event()
        self.engines: dict[str, Any] = {}
        self.device_info: dict | None = None
        logging.basicConfig(
            level=logging.INFO,
            stream=sys.stderr,
            format="[worker %(levelname)s] %(name)s: %(message)s",
        )

    # ------------------------------------------------------------ Ausgabe
    def send(self, obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False)
        with self.out_lock:
            self.out.write(line + "\n")
            self.out.flush()

    def event(self, req_id, name: str, **data) -> None:
        self.send({"type": "event", "id": req_id, "event": name, **data})

    # ------------------------------------------------------------ Eingabe
    def _reader(self) -> None:
        buf = b""
        while True:
            try:
                chunk = self.inp.read(65536)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self._handle_line(line.decode("utf-8", "replace").strip())
        self.inbox.put({"cmd": "shutdown", "id": None})

    def _handle_line(self, raw: str) -> None:
        if not raw:
            return
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            log.error("Ungültige Nachricht: %r", raw[:200])
            return
        if msg.get("cmd") == "cancel":
            self.cancel_flag.set()
            self.send({"type": "response", "id": msg.get("id"), "ok": True, "result": {}})
            return
        self.inbox.put(msg)

    def run(self) -> int:
        threading.Thread(target=self._reader, name="stdin-reader", daemon=True).start()
        self.send({"type": "ready", "protocol": PROTOCOL_VERSION})
        while True:
            msg = self.inbox.get()
            cmd = msg.get("cmd")
            req_id = msg.get("id")
            if cmd == "shutdown":
                self.send({"type": "response", "id": req_id, "ok": True, "result": {}})
                self._unload_all()
                return 0
            handler = getattr(self, f"cmd_{cmd}", None)
            if handler is None:
                self.send({"type": "response", "id": req_id, "ok": False, "error": {"code": "unknown_cmd", "message": f"Unbekannter Befehl {cmd}"}})
                continue
            try:
                result = handler(req_id, msg.get("args") or {})
                self.send({"type": "response", "id": req_id, "ok": True, "result": result or {}})
            except WorkerError as e:
                log.error("%s: %s %s", e.code, e.message, e.detail)
                self.send({"type": "response", "id": req_id, "ok": False, "error": {"code": e.code, "message": e.message, "detail": e.detail}})
            except Exception as e:  # noqa: BLE001
                tb = traceback.format_exc()
                log.error("Fehler bei %s:\n%s", cmd, tb)
                code = "oom" if _is_oom(e) else ("cuda" if "cuda" in str(e).lower() else "exception")
                self.send({"type": "response", "id": req_id, "ok": False, "error": {"code": code, "message": str(e)[:500], "detail": tb}})

    # ------------------------------------------------------------ Befehle
    def cmd_ping(self, req_id, args):
        return {"pong": time.time()}

    def cmd_hello(self, req_id, args):
        info: dict[str, Any] = {"python": sys.version.split()[0], "protocol": PROTOCOL_VERSION}
        try:
            import torch

            info["torch"] = torch.__version__
            info["cuda_available"] = bool(torch.cuda.is_available())
            info["cuda_version"] = torch.version.cuda
            if torch.cuda.is_available():
                idx = torch.cuda.current_device()
                props = torch.cuda.get_device_properties(idx)
                info["gpu_name"] = props.name
                info["vram_total_mb"] = int(props.total_memory / 1024**2)
                info["compute_capability"] = f"{props.major}.{props.minor}"
                info["bf16_supported"] = bool(torch.cuda.is_bf16_supported())
        except Exception as e:  # noqa: BLE001
            info["torch_error"] = repr(e)
        from importlib import metadata, util

        for mod, dist in (("qwen_tts", "qwen-tts"), ("faster_qwen3_tts", "faster-qwen3-tts"), ("piper", "piper-tts"),
                          ("transformers", "transformers"), ("onnxruntime", "onnxruntime")):
            try:
                if util.find_spec(mod) is None:
                    info[f"{mod}_version"] = None
                    continue
                info[f"{mod}_version"] = metadata.version(dist)
            except Exception as e:  # noqa: BLE001
                info[f"{mod}_version"] = "installiert"
                info[f"{mod}_error"] = repr(e)[:200]
        self.device_info = info
        return info

    def _engine(self, name: str, args: dict):
        eng = self.engines.get(name)
        if eng is None:
            if name == "qwen3":
                from .engines.qwen3 import Qwen3Engine

                eng = Qwen3Engine(self)
            elif name == "libra":
                from .engines.libra import LibraEngine

                eng = LibraEngine(self)
            elif name == "piper":
                from .engines.piper_engine import PiperEngine

                eng = PiperEngine(self)
            else:
                raise WorkerError("unknown_engine", f"Unbekannte TTS-Engine: {name}")
            self.engines[name] = eng
        return eng

    def cmd_load(self, req_id, args):
        name = args["engine"]
        # andere GPU-Engines entladen, um VRAM freizugeben
        if args.get("exclusive", True):
            for other in list(self.engines):
                if other != name and getattr(self.engines[other], "uses_gpu", False):
                    self.engines.pop(other).unload()
        eng = self._engine(name, args)
        t0 = time.time()
        info = eng.load(args)
        info["load_seconds"] = round(time.time() - t0, 2)
        return info

    def cmd_prepare_voice(self, req_id, args):
        eng = self._engine(args["engine"], args)
        return eng.prepare_voice(args["voice"])

    def cmd_synth(self, req_id, args):
        """Synthetisiert eine Liste von Abschnitten und schreibt je eine WAV-Datei."""
        self.cancel_flag.clear()
        eng = self._engine(args["engine"], args)
        return eng.synthesize(req_id, args["items"], args.get("options") or {}, self.cancel_flag)

    def cmd_unload(self, req_id, args):
        name = args.get("engine")
        if name:
            e = self.engines.pop(name, None)
            if e:
                e.unload()
        else:
            self._unload_all()
        return {}

    def cmd_memory(self, req_id, args):
        try:
            import torch

            if torch.cuda.is_available():
                free, total = torch.cuda.mem_get_info()
                return {"free_mb": free // 2**20, "total_mb": total // 2**20, "allocated_mb": torch.cuda.memory_allocated() // 2**20}
        except Exception:  # noqa: BLE001
            pass
        return {}

    def _unload_all(self):
        for e in list(self.engines.values()):
            try:
                e.unload()
            except Exception:  # noqa: BLE001
                log.exception("Entladen fehlgeschlagen")
        self.engines.clear()


def _is_oom(e: BaseException) -> bool:
    name = type(e).__name__
    return name == "OutOfMemoryError" or "out of memory" in str(e).lower()
