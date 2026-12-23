# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Spezifikation (GUI) für Windows und Linux. Aufruf: pyinstaller packaging/app.spec (Namen aus src/advtts/__init__.py)
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)
import advtts

WIN = sys.platform == "win32"
NAME = advtts.APP_SLUG if WIN else advtts.APP_UNIX_NAME

# Versionsangaben der EXE
VERSION_FILE = os.path.join(SPECPATH, "work", "version_info.txt")
os.makedirs(os.path.dirname(VERSION_FILE), exist_ok=True)
_v = tuple(int(x) for x in advtts.APP_VERSION.split(".")) + (0,)
_strings = {
    "CompanyName": advtts.APP_PUBLISHER, "FileDescription": advtts.APP_NAME, "FileVersion": advtts.APP_VERSION,
    "InternalName": advtts.APP_SLUG, "LegalCopyright": f"Copyright 2026 {advtts.APP_PUBLISHER} - AGPL-3.0",
    "OriginalFilename": advtts.APP_EXE, "ProductName": advtts.APP_NAME, "ProductVersion": advtts.APP_VERSION,
}
with open(VERSION_FILE, "w", encoding="utf-8") as f:
    f.write(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={_v}, prodvers={_v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, "
        f"subtype=0x0, date=(0, 0)), kids=[StringFileInfo([StringTable('040904B0', ["
        + ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in _strings.items())
        + "])]), VarFileInfo([VarStruct('Translation', [0x0409, 1200])])])"
    )

datas = [(os.path.join(ROOT, "assets", d), os.path.join("assets", d)) for d in ("icon", "ui")]
# Übersetzungen der Oberfläche (JSON je Sprache)
# Nur die JSON-Dateien, keine kompilierten Python-Dateien
datas += [(os.path.join(SRC, "advtts", "i18n", "*.json"), os.path.join("advtts", "i18n"))]
if os.path.exists(os.path.join(SRC, "advtts", "edition.json")):
    datas += [(os.path.join(SRC, "advtts", "edition.json"), "advtts")]
datas += collect_data_files("py3langid")
datas += collect_data_files("rapidocr_onnxruntime")
datas += collect_data_files("docx")
datas += collect_data_files("pymupdf")

hiddenimports = []
hiddenimports += collect_submodules("num2words")
hiddenimports += collect_submodules("advtts")
hiddenimports += ["py3langid", "charset_normalizer", "lxml.etree", "lxml._elementpath", "soundfile", "segno"]
hiddenimports += ["winsound"] if WIN else ["PySide6.QtDBus"]

excludes = [
    "tkinter", "matplotlib", "IPython", "pytest", "notebook", "scipy", "pandas", "torch", "transformers",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.Qt3DCore",
    "PySide6.Qt3DRender", "PySide6.QtQuick3D", "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf",
    "PySide6.QtLocation", "PySide6.QtPositioning", "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtTextToSpeech", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtOpenGL",
    "PySide6.QtVirtualKeyboard",
]

a = Analysis(
    [os.path.join(SRC, "main.py")],
    pathex=[SRC],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
_drop = ("opengl32sw", "qt6pdf", "qt6qml", "qt6quick", "qt6virtualkeyboard", "qt6network", "qtnetwork", "qpdf", "qtvirtualkeyboard")
a.binaries = [b for b in a.binaries if not any(d in os.path.basename(b[0]).lower() for d in _drop)]
if not WIN:
    # Bibliotheken des Baurechners bleiben draußen: Sie müssen zu Grafiktreiber, Desktop und glibc des Zielrechners passen
    # und sind dort vorhanden. Beigelegt werden nur die xcb-Hilfsbibliotheken von Qt, weil sie vielen Distributionen fehlen
    # (prepare_tools.sh legt sie für glibc 2.28 bereit), und alles, was aus den Python-Paketen selbst stammt.
    _own = tuple(os.path.realpath(p) + os.sep for p in (sys.prefix, sys.base_prefix))
    _helpers = ("libxcb-", "libxkbcommon")
    # Plugins für fremde Toolkits oder ohne Fenstersystem; Dateidialoge kommen über das XDG-Portal
    _plugins = ("libqgtk3", "libqeglfs", "libqlinuxfb", "libqminimalegl", "libqvnc", "libqvkkhrdisplay", "libqtuiotouch", "libqevdev",
                "libqnetworkmanager", "libqwebp", "libqtiff", "libqpdf", "libqt6eglfs")

    def _keep(entry):
        base = os.path.basename(entry[0]).lower()
        if base.startswith(_plugins) or any(d in base for d in _drop):
            return False
        if entry[2] == "SYMLINK" or ".so" not in base:
            return True
        return os.path.realpath(entry[1]).startswith(_own) or base.startswith(_helpers)

    a.binaries = [b for b in a.binaries if _keep(b)]
    a.datas = [d for d in a.datas if _keep(d)]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NAME,
    icon=os.path.join(ROOT, "assets", "icon", "app.ico") if WIN else None,
    version=VERSION_FILE if WIN else None,
    console=False,
    disable_windowed_traceback=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=NAME)
