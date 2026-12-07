# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[1]
MPV_DLL = ROOT / "third_party" / "mpv" / "libmpv-2.dll"
ICON_PATH = ROOT / "assets" / "branding" / "app_icon.ico"
VERSION_INFO = ROOT / "build" / "pyinstaller" / "version_info.txt"

datas = [
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "docs"), "docs"),
]

binaries = []
if MPV_DLL.exists():
    binaries.append((str(MPV_DLL), "."))

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["mpv", "sqlite3"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PyQt6"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SKPlayer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ICON_PATH) if ICON_PATH.exists() else None,
    version=str(VERSION_INFO) if VERSION_INFO.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SKPlayer",
)
