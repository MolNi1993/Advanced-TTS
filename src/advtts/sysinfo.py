"""Systeminformationen für Debug-Protokoll und Einstellungsdialog."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

from .proc import run_hidden


@dataclass
class GpuInfo:
    name: str
    memory_total_mb: int
    driver: str = ""


@dataclass
class SystemInfo:
    os_name: str = ""
    cpu: str = ""
    cpu_cores: int = 0
    ram_total_gb: float = 0.0
    gpus: list[GpuInfo] = field(default_factory=list)
    python: str = ""

    def lines(self) -> list[str]:
        out = [
            f"Betriebssystem: {self.os_name}",
            f"CPU: {self.cpu} ({self.cpu_cores} logische Kerne)",
            f"RAM: {self.ram_total_gb:.1f} GB",
            f"Python (GUI): {self.python}",
        ]
        if self.gpus:
            for i, g in enumerate(self.gpus):
                out.append(f"GPU {i}: {g.name}, {g.memory_total_mb} MB VRAM, Treiber {g.driver}")
        else:
            out.append("GPU: keine NVIDIA-GPU per nvidia-smi gefunden")
        return out


def _windows_version() -> str:
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            def q(name: str, default=""):
                try:
                    return winreg.QueryValueEx(k, name)[0]
                except OSError:
                    return default

            build = int(q("CurrentBuildNumber", "0") or 0)
            product = q("ProductName", "Windows")
            if build >= 22000 and "Windows 10" in product:
                product = product.replace("Windows 10", "Windows 11")
            disp = q("DisplayVersion", "")
            ubr = q("UBR", "")
            return f"{product} {disp} (Build {build}.{ubr})".strip()
    except Exception:
        return platform.platform()


def _linux_version() -> str:
    """Distribution, Kernel, glibc und Desktop, z. B. „Ubuntu 24.04 LTS, Kernel 6.8, glibc 2.39, GNOME (wayland)“."""
    try:
        name = platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
    except OSError:
        name = "Linux"
    parts = [name, f"Kernel {platform.release()}", " ".join(p for p in platform.libc_ver() if p)]
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "")
    session = os.environ.get("XDG_SESSION_TYPE", "")
    if desktop or session:
        parts.append(f"{desktop} ({session})".strip() if session else desktop)
    kind = "AppImage" if os.environ.get("APPIMAGE") else ""
    return ", ".join(p for p in (*parts, kind) if p)


def _cpu_name() -> str:
    if sys.platform == "win32":
        try:
            import winreg  # type: ignore

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except Exception:
            pass
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or "unbekannt"


def _ram_gb() -> float:
    try:
        if sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return stat.ullTotalPhys / 1024**3
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
    except Exception:
        return 0.0


def query_nvidia_gpus() -> list[GpuInfo]:
    exe = shutil.which("nvidia-smi")
    if not exe and sys.platform == "win32":
        cand = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")
        if os.path.exists(cand):
            exe = cand
    if not exe:
        return []
    try:
        res = run_hidden(
            [exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
            timeout=15,
        )
        gpus = []
        for line in res.stdout.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                try:
                    mem = int(float(parts[1]))
                except ValueError:
                    mem = 0
                gpus.append(GpuInfo(parts[0], mem, parts[2]))
        return gpus
    except (OSError, subprocess.SubprocessError):
        return []


def collect() -> SystemInfo:
    return SystemInfo(
        os_name=_windows_version() if sys.platform == "win32" else _linux_version() if sys.platform == "linux" else platform.platform(),
        cpu=_cpu_name(),
        cpu_cores=os.cpu_count() or 0,
        ram_total_gb=_ram_gb(),
        gpus=query_nvidia_gpus(),
        python=sys.version.split()[0],
    )
