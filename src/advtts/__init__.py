"""Advanced TTS – lokale Text-zu-MP3-Sprachausgabe für Windows und Linux.

Namen und Vorgaben dieser Ausgabe stehen in EDITION. Eine lokale Datei ``edition.json`` neben diesem Modul
kann einzelne Werte ersetzen (eigene Ausgabe mit anderem Namen); sie gehört nicht ins Repository.
"""
import json as _json
import sys as _sys
from pathlib import Path as _Path

EDITION = {
    "name": "Advanced TTS",                  # Anzeigename (Fenster, Startmenü, Infobereich)
    "short": "Advanced TTS",                 # Kurzname (MP3-Tags, Ordner, Protokoll)
    "exe": "Advanced-TTS.exe",
    "publisher": "MolNi1993",
    "app_id": "MolNi1993.AdvancedTTS",       # Windows-AppUserModelID (Taskleiste)
    "data_dir": "Advanced TTS",              # versionsunabhängig: Modelle und Laufzeit bleiben bei Updates erhalten
    "legacy_data_dirs": ["ADV TTS (W01)", "TextToMP3"],  # Datenordner von Version 2 und 1
    "remote_app": "Advanced TTS Remote",     # Android-App
    "remote_app_url": "https://github.com/MolNi1993/Advanced-TTS-Remote/releases/latest",
    "firewall_rule": "Advanced TTS Remote",  # Name der Regel in der Windows-Firewall
    "source_url": "https://github.com/MolNi1993/Advanced-TTS",
    "default_language": "en",                # Oberflächensprache beim ersten Start
    "ask_language": True,                    # beim ersten Start nach der Sprache fragen
    # Installer (packaging/build_installer.ps1)
    "installer_id": "{7C2E5B94-1F6A-4D38-9B0D-52A8E3C6F417}",
    "installer_name": "Advanced-TTS-v{version}-Setup",
    "portable_name": "Advanced-TTS-v{version}-portable",
    "replaces_id": "",                       # weitere Vorgängerversion, die der Installer entfernt (AppId)
    "replaces_window": "",                   # deren Fenstertitel (läuft sie noch?)
}
try:
    EDITION.update(_json.loads(_Path(__file__).with_name("edition.json").read_text(encoding="utf-8")))
except FileNotFoundError:
    pass

APP_VERSION = "4.0.0"
APP_NAME = EDITION["name"]
APP_SHORT = EDITION["short"]
APP_PUBLISHER = APP_AUTHOR = EDITION["publisher"]
APP_ID = EDITION["app_id"]
APP_EXE = EDITION["exe"]
APP_SLUG = APP_EXE.rsplit(".", 1)[0]
# Unter Linux: Name von Programm, Paket, Menüeintrag und Symbol (klein, ohne Leerzeichen)
APP_UNIX_NAME = APP_SLUG.lower()
DATA_DIR_NAME = EDITION["data_dir"] if _sys.platform == "win32" else EDITION["data_dir"].lower().replace(" ", "-")
LEGACY_DATA_DIR_NAMES = tuple(EDITION["legacy_data_dirs"])
