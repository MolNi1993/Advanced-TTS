"""Prüft die Linux-Teile ohne Oberfläche: Ordner, Dateinamen, Protokoll, Autostart, Firewall-Befehle, Wachhalten, LibreOffice-Pakete.

Aufruf: python tests/linux_test.py   (nur unter Linux; ändert nichts am System)
"""
import io
import logging
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

if sys.platform != "linux":
    sys.exit("nur unter Linux")
root = Path(tempfile.mkdtemp(prefix="advtts-linux-"))
home = root / "home" / "max.muster"
(home / ".config").mkdir(parents=True)
os.environ.update({"HOME": str(home), "USER": "max.muster", "QT_QPA_PLATFORM": "offscreen"})
for k in ("ADVTTS_HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "APPIMAGE"):
    os.environ.pop(k, None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from advtts import logsetup, paths, proc, tools_manager  # noqa: E402
from advtts.jobs.output import sanitize_filename, shorten  # noqa: E402
from advtts.jobs.processor import default_output_dir  # noqa: E402
from advtts.remote import linuxconf  # noqa: E402

bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print("ok    " if ok else "FEHLER", name, "" if ok else info)


# --- Ordner
check("Datenordner", paths.data_dir() == home / ".local/share/advanced-tts", paths.data_dir())
check("Dokumente ohne Eintrag", default_output_dir() == home / "Documents/Advanced TTS", default_output_dir())
(home / ".config/user-dirs.dirs").write_text('# Kommentar\nXDG_DESKTOP_DIR="$HOME/Schreibtisch"\nXDG_DOCUMENTS_DIR="$HOME/Dokumente"\n', encoding="utf-8")
check("Dokumente laut Desktop", default_output_dir() == home / "Dokumente/Advanced TTS", default_output_dir())
(home / ".config/user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/"\n', encoding="utf-8")
check("abgeschalteter Eintrag", default_output_dir() == home / "Documents/Advanced TTS", default_output_dir())

# --- Dateinamen (255 Byte)
for name in ("Ein ganz normaler Name", "Очень длинное название " * 12, "很长的文件名" * 40, "बहुत लंबा नाम " * 20):
    n = sanitize_filename(name)
    full = shorten(n, 150) + " - " + sanitize_filename("भाग 01") + " - " + shorten(sanitize_filename(name)[:60], 60) + " (12).part.mp3"
    p1, p2 = root / f"{n} (12).part.mp3", root / full
    try:
        p1.touch(), p2.touch()
        ok = True
    except OSError as e:
        ok = e
    check(f"Dateiname anlegbar ({len(n)} Zeichen)", ok is True, ok)

# --- Protokoll ohne persönliche Angaben
f = logsetup.PrivacyFormatter("%(message)s")
mask = lambda t: f.format(logging.LogRecord("x", 20, "", 0, t, (), None))  # noqa: E731
check("Benutzerordner ersetzt", mask(f"Datei {home}/Texte/a.txt") == "Datei $HOME/Texte/a.txt", mask(f"Datei {home}/Texte/a.txt"))
check("Datenträger ersetzt", mask("/run/media/max.muster/USB/a.txt") == "/run/media/$USER/USB/a.txt")
check("ähnlicher Name bleibt", mask(f"{home}2/a") == f"{home}2/a", mask(f"{home}2/a"))

# --- Umgebung und Neustart
os.environ.update({"LD_LIBRARY_PATH": "/opt/app/_internal", "LD_LIBRARY_PATH_ORIG": "/usr/local/lib"})
sys.frozen = True
proc.clean_child_environment()
check("Bibliothekspfad wiederhergestellt", os.environ.get("LD_LIBRARY_PATH") == "/usr/local/lib" and "LD_LIBRARY_PATH_ORIG" not in os.environ)
os.environ.update({"LD_LIBRARY_PATH": "/opt/app/_internal/cv2:", "QT_PLUGIN_PATH": "/opt/app/_internal/plugins"})
proc.clean_child_environment(QT_PLUGIN_PATH=None)
check("auch nach dem Import von OpenCV", os.environ.get("LD_LIBRARY_PATH") == "/usr/local/lib" and "QT_PLUGIN_PATH" not in os.environ)
proc._foreign_env.clear()
os.environ["LD_LIBRARY_PATH"] = "/opt/app/_internal"
out = proc.run_hidden(["/bin/sh", "-c", "echo ${LD_LIBRARY_PATH-leer}"]).stdout.strip()
check("Bibliothekspfad entfernt, auch für Kindprozesse", out == "leer", out)
check("Startbefehl", proc.launch_command() == [sys.executable])
os.environ["APPIMAGE"] = str(home / "Meine Apps/Advanced TTS $1 100%.AppImage")
check("Startbefehl im AppImage", proc.launch_command() == [os.environ["APPIMAGE"]])

# --- Autostart
check("Autostart anfangs aus", not linuxconf.autostart_enabled())
linuxconf.set_autostart(True)
entry = home / ".config/autostart/advanced-tts.desktop"
check("Autostart ein", linuxconf.autostart_enabled() and entry.exists())
txt = entry.read_text(encoding="utf-8")
exec_line = next(ln for ln in txt.splitlines() if ln.startswith("Exec="))
check("Exec-Zeile maskiert", exec_line == f'Exec="{home}/Meine Apps/Advanced TTS \\\\$1 100%%.AppImage" --tray', exec_line)
if shutil.which("desktop-file-validate"):
    r = subprocess.run(["desktop-file-validate", str(entry)], capture_output=True, text=True)
    check("Eintrag gültig", r.returncode == 0, r.stdout)
entry.write_text(txt.replace("X-GNOME-Autostart-enabled=true", "X-GNOME-Autostart-enabled=false"), encoding="utf-8")
check("im Desktop abgeschaltet", not linuxconf.autostart_enabled())
linuxconf.set_autostart(False)
check("Autostart aus", not entry.exists())
del os.environ["APPIMAGE"], sys.frozen

# --- Firewall: nur die Befehle, ausgeführt wird nichts
ufw = [shlex.join(c) for c in linuxconf.firewall_commands("ufw", 47815)]
check("ufw: vier Netze, kein Internet", len(ufw) == 4 and all("from 1" in c and "port 47815" in c and "proto tcp" in c for c in ufw), ufw)
fwd = [shlex.join(c) for c in linuxconf.firewall_commands("firewalld", 47815)]
check("firewalld: sofort und dauerhaft", len(fwd) == 8 and sum("--permanent" in c for c in fwd) == 4 and all('source address="' in c for c in fwd), fwd)
real_name = linuxconf.firewall_name
linuxconf.firewall_name = lambda: ""
check("ohne Firewall nichts zu tun", linuxconf.firewall_rule_present(47815) is True)
linuxconf.firewall_name = lambda: "ufw"
check("Freigabe fehlt", linuxconf.firewall_rule_present(47815) is False)
linuxconf._marker().parent.mkdir(parents=True, exist_ok=True)
linuxconf._marker().write_text("ufw 47815\n", encoding="utf-8")
check("Freigabe vermerkt, anderer Port nicht", linuxconf.firewall_rule_present(47815) is True and linuxconf.firewall_rule_present(50000) is False)
linuxconf.firewall_name = real_name

# --- Wachhalten: Attrappe von systemd-inhibit, die wie das Original den Befehl startet
fake = root / "systemd-inhibit"
fake.write_text('#!/bin/sh\nwhile [ "${1#--}" != "$1" ]; do shift; done\nexec "$@"\n', encoding="utf-8")
fake.chmod(0o755)
which, linuxconf._which = linuxconf._which, lambda n: str(fake) if n == "systemd-inhibit" else None
linuxconf.keep_awake(True)
p = linuxconf._inhibitor
time.sleep(0.3)
check("Wachhalten läuft", p is not None and p.poll() is None)
linuxconf.keep_awake(True)
check("nur ein Hilfsprozess", linuxconf._inhibitor is p)
linuxconf.keep_awake(False)
check("Wachhalten beendet", p.poll() is not None and linuxconf._inhibitor is None)
linuxconf._which = which
code = ("import sys, os; sys.path.insert(0, %r); from advtts.remote import linuxconf as l; l._which = lambda n: %r; "
        "l.keep_awake(True); print(l._inhibitor.pid, flush=True); os._exit(9)") % (sys.path[0], str(fake))
pid = int(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout)
time.sleep(0.5)
try:
    os.kill(pid, 0)
    state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    alive = state != "Z"
except (OSError, IndexError):
    alive = False
check("Hilfsprozess endet nach einem Absturz mit", not alive)

# --- Prozessbaum
p = subprocess.Popen(["/bin/sh", "-c", "sleep 60 & echo $!; wait"], stdout=subprocess.PIPE, text=True, **proc.hidden_popen_kwargs())
child = int(p.stdout.readline())
proc.kill_tree(p.pid)
p.wait(timeout=5)
time.sleep(0.2)
try:
    alive = Path(f"/proc/{child}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
except OSError:
    alive = False
check("Kindprozesse werden mit beendet", not alive)


# --- LibreOffice-Archiv: .deb-Pakete ohne dpkg entpacken, nichts außerhalb des Zielordners anlegen
def tar_bytes(entries, mode):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode=mode) as t:
        for name, data, link in entries:
            ti = tarfile.TarInfo(name)
            if link:
                ti.type, ti.linkname = tarfile.SYMTYPE, link
                t.addfile(ti)
            else:
                ti.size, ti.mode = len(data), 0o755
                t.addfile(ti, io.BytesIO(data))
    return b.getvalue()


def ar(members):
    out = b"!<arch>\n"
    for name, data in members:
        out += f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode() + data + b"\n" * (len(data) % 2)
    return out


good = ar([("debian-binary", b"2.0\n"), ("control.tar.xz", b"abc"), ("data.tar.xz", tar_bytes([
    ("./opt/libreoffice26.8/program/soffice", b"#!/bin/sh\n", ""), ("./opt/libreoffice26.8/program/link", b"", "soffice"),
    ("./usr/local/bin/libreoffice", b"", "/opt/libreoffice26.8/program/soffice")], "w:xz"))])
arch = root / "lo.tar.gz"
arch.write_bytes(tar_bytes([("LO/DEBS/a.deb", good, ""), ("LO/readmes/x.txt", b"x", "")], "w:gz"))
target = paths.tools_dir() / "libreoffice"
tools_manager._unpack_debs(arch, target, None)
so = tools_manager.find_managed_soffice()
check("LibreOffice entpackt", so == target / "libreoffice26.8/program/soffice" and os.access(so, os.X_OK), so)
check("nur der Programmordner", sorted(x.name for x in target.iterdir()) == ["libreoffice26.8"])
evil = ar([("data.tar.gz", tar_bytes([("./opt/../../../../evil.txt", b"x", "")], "w:gz"))])
arch.write_bytes(tar_bytes([("LO/DEBS/b.deb", evil, "")], "w:gz"))
try:
    tools_manager._unpack_debs(arch, target, None)
    ok = False
except tarfile.TarError:
    ok = True
check("Pfade nach außen abgewiesen", ok and not list(root.rglob("evil.txt")))
shutil.rmtree(root, ignore_errors=True)
print("alles in Ordnung" if not bad else f"{bad} Fehler")
sys.exit(bool(bad))
