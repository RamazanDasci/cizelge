# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_dynamic_libs

datas = [
    ("examples", "examples"),
    ("timetable/ui/assets", "timetable/ui/assets"),
    ("timetable/i18n/locales", "timetable/i18n/locales"),
]
binaries = collect_dynamic_libs("ortools")
hiddenimports = [
    "ortools.sat.python.cp_model",
    "ortools.sat.python.cp_model_helper",
]

a = Analysis(
    ["timetable/__main__.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick"],
    noarchive=False,
)
# Arayüz yalnız QtWidgets kullanır: yazılımla OpenGL (20 MB) ve Qt'nin kendi çevirileri gerekmez.
def _needed(entry):
    name = entry[0].replace("\\", "/")
    return not (name.endswith("opengl32sw.dll") or "/translations/" in name)


a.binaries = [entry for entry in a.binaries if _needed(entry)]
a.datas = [entry for entry in a.datas if _needed(entry)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Timetable",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon="timetable/ui/assets/logo.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Timetable",
)
