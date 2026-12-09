# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Spezifikation für ADV TTS (W01 V2) (GUI). Aufruf: pyinstaller build/ADV-TTS.spec
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)

datas = [(os.path.join(ROOT, "assets", "icon"), os.path.join("assets", "icon"))]
# Übersetzungen der Oberfläche (JSON je Sprache)
datas += [(os.path.join(SRC, "advtts", "i18n"), os.path.join("advtts", "i18n"))]
datas += collect_data_files("py3langid")
datas += collect_data_files("rapidocr_onnxruntime")
datas += collect_data_files("docx")
datas += collect_data_files("pymupdf")

hiddenimports = []
hiddenimports += collect_submodules("num2words")
hiddenimports += collect_submodules("advtts")
hiddenimports += ["py3langid", "charset_normalizer", "lxml.etree", "lxml._elementpath", "soundfile", "winsound"]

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
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ADV-TTS",
    icon=os.path.join(ROOT, "assets", "icon", "app.ico"),
    version=os.path.join(ROOT, "build", "version_info.txt"),
    console=False,
    disable_windowed_traceback=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ADV-TTS")
