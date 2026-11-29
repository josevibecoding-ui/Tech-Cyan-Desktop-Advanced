# -*- mode: python ; coding: utf-8 -*-

"""
PyInstaller spec para Tech Cyan Desktop Advanced - build onedir.

ADR-006: PyMuPDF (AGPL-3.0) + PyPDF (BSD-3-Clause) dual licensing.
Tesseract OCR binario externo incluido (licencia Apache-2.0).
"""

import sys
import os
from pathlib import Path

# Rutas base - en spec files no existe __file__, usar spec_namespace
try:
    ROOT = Path(spec_namespace.get('__file__', '.')).parent
except NameError:
    ROOT = Path.cwd()

SRC = ROOT / "src"
VENDOR = ROOT / "vendor" / "document_engine" / "src"
TESSERACT_DIR = Path(r"C:\Program Files\Tesseract-OCR")

# Entradas principales (ambas en un solo Analysis)
ENTRY_UI = SRC / "tech_cyan" / "app.py"           # tech-cyan (CustomTkinter UI)
ENTRY_CLI = ROOT / "run_app.py"                   # documental (CLI motor) - entry point bridge

# Datos a incluir (binarios, assets, licencias)
datas = []

# 1. Tessdata (requerido por Tesseract OCR)
if TESSERACT_DIR.exists():
    tessdata_src = TESSERACT_DIR / "tessdata"
    if tessdata_src.exists():
        datas.append((str(tessdata_src), "tessdata"))

# 2. Licencias (ADR-006: documentar AGPL PyMuPDF + BSD PyPDF)
licenses_dir = ROOT / "licenses"
if licenses_dir.exists():
    datas.append((str(licenses_dir), "licenses"))

# Binarios adicionales (Tesseract + DLLs)
binaries = []
if TESSERACT_DIR.exists():
    # tesseract.exe
    tesseract_exe = TESSERACT_DIR / "tesseract.exe"
    if tesseract_exe.exists():
        binaries.append((str(tesseract_exe), "."))
    # DLLs de Tesseract/Leptonica
    for dll in TESSERACT_DIR.glob("*.dll"):
        binaries.append((str(dll), "."))

# Hidden imports para PyInstaller
hiddenimports = [
    # CustomTkinter
    "customtkinter",
    # Motor documental
    "documental",
    "documental.cli",
    "documental.config",
    "documental.database",
    "documental.document_engine_adapter",
    "documental.evidence",
    "documental.extractor",
    "documental.fingerprint",
    "documental.models",
    "documental.ocr",
    "documental.providers",
    "documental.query",
    "documental.scanner",
    # Dependencias
    "fitz",           # PyMuPDF
    "pypdf",          # PyPDF
    "pytesseract",
    "PIL",
    "PIL.Image",
    "sqlite3",
    "json",
    "pathlib",
    "threading",
    "queue",
    "urllib.request",
    "urllib.error",
    "logging",
]

# Excluir módulos innecesarios para reducir tamaño
excludes = [
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    "unittest",
    "doctest",
    "pdb",
    "pydoc",
]

# Análisis único con ambas entry points
a = Analysis(
    [str(ENTRY_UI), str(ENTRY_CLI)],
    pathex=[str(SRC), str(VENDOR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

# Executable UI (sin consola)
exe_ui = EXE(
    pyz,
    a.scripts,
    [],
    name="tech-cyan",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # UI: sin consola
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# Executable CLI (con consola)
exe_cli = EXE(
    pyz,
    a.scripts,
    [],
    name="documental",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,           # CLI: con consola
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# Build onedir (carpeta completa)
coll = COLLECT(
    exe_ui,
    exe_cli,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="TechCyanDesktopAdvanced",
    exclude_binaries=["*.h", "*.lib", "*.a", "*.hpp", "*.pdb"],
    exclude_datas=["*.h", "*.lib", "*.a", "*.hpp", "*.pdb"],
)