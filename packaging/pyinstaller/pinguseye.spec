# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec – önálló (PySide6-ot tartalmazó) csomag Linuxra és Windowsra.

Linux build:  .venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/pinguseye.spec
Windows build: pyinstaller --noconfirm --clean packaging\\pyinstaller\\pinguseye.spec
"""
import os

spec_dir = SPECPATH  # noqa: F821 – PyInstaller biztosítja
src_dir = os.path.abspath(os.path.join(spec_dir, "..", "..", "src"))
pkg_dir = os.path.join(src_dir, "pinguseye")

a = Analysis(
    [os.path.join(spec_dir, "entry.py")],
    pathex=[src_dir],
    binaries=[],
    datas=[
        (os.path.join(pkg_dir, "locales"), os.path.join("pinguseye", "locales")),
        (os.path.join(pkg_dir, "assets"), os.path.join("pinguseye", "assets")),
    ],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
        "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
        "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
        "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
        "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtPdf",
        "tkinter", "unittest", "pydoc_data",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="pinguseye",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # Windows: rendszergazdai jog kérése induláskor (SMART olvasás + tesztek)
    uac_admin=os.name == "nt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="pinguseye",
)
