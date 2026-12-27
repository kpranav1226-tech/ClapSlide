# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

block_cipher = None
root = Path(SPECPATH)
src_dir = root / "src"
assets_dir = src_dir / "clapslide" / "assets"
icon_file = assets_dir / "clapslide.ico"

datas = [
    (str(assets_dir), "clapslide/assets"),
]
binaries = []
try:
    datas += collect_data_files("sounddevice")
except Exception:
    pass
try:
    binaries += collect_dynamic_libs("sounddevice")
except Exception:
    pass

hiddenimports = [
    "clapslide",
    "clapslide.app",
    "clapslide.main_window",
    "clapslide.widgets",
    "clapslide.theme",
    "clapslide.audio",
    "clapslide.powerpoint",
    "clapslide.detector",
    "clapslide.config",
    "clapslide.constants",
    "clapslide.logging_setup",
    "PySide6",
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "pythoncom",
    "pywintypes",
    "win32com",
    "win32com.client",
    "win32api",
    "win32con",
    "sounddevice",
    "_sounddevice_data",
    "numpy",
]

a = Analysis(
    [str(root / "run_clapslide.py")],
    pathex=[str(src_dir)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "matplotlib",
        "scipy",
        "pandas",
        "PySide6.QtWebEngine",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "tkinter",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ClapSlide",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_file) if icon_file.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ClapSlide",
)
