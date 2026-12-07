# -*- mode: python ; coding: utf-8 -*-

"""
PyInstaller spec para Tech Cyan Desktop Advanced - build onedir.

ADR-006: PyMuPDF (AGPL-3.0) + PyPDF (BSD-3-Clause) dual licensing.
Tesseract OCR binario externo incluido (licencia Apache-2.0).
"""

import sys
import os
from pathlib import Path

# ROOT = Path(SPECPATH).parent - en spec files usar spec_namespace
try:
    ROOT = Path(spec_namespace['__file__']).parent
except (NameError, KeyError):
    ROOT = Path.cwd()

SRC = ROOT / "src"
VENDOR = ROOT / "vendor" / "document_engine" / "src"

# Insertar vendor y src al inicio de sys.path ANTES de collect_submodules
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(VENDOR))

# TESSERACT_DIR configurable por variable de entorno; si falta, avisa explícito
TESSERACT_DIR_ENV = os.getenv("TESSERACT_DIR")
if TESSERACT_DIR_ENV:
    TESSERACT_DIR = Path(TESSERACT_DIR_ENV)
else:
    TESSERACT_DIR = Path(r"C:\Program Files\Tesseract-OCR")

ALLOW_NO_OCR = os.getenv("TECH_CYAN_ALLOW_NO_OCR") == "1"

if not TESSERACT_DIR.exists():
    msg = f"TESSERACT_DIR no encontrado: {TESSERACT_DIR}. Define TESSERACT_DIR o instala Tesseract OCR."
    if ALLOW_NO_OCR:
        print(f"⚠️  ADVERTENCIA: {msg} (TECH_CYAN_ALLOW_NO_OCR=1 permite continuar sin OCR)")
    else:
        print(f"❌ ERROR: {msg}")
        sys.exit(1)
else:
    print(f"✅ TESSERACT_DIR: {TESSERACT_DIR}")

# Entradas principales separadas
ENTRY_UI = SRC / "tech_cyan" / "app.py"           # tech-cyan (CustomTkinter UI)
ENTRY_CLI = ROOT / "run_app.py"                   # documental (CLI motor) - entry point bridge

# Datos a incluir (binarios, assets, licencias)
datas = []

# 1. Tessdata (requerido por Tesseract OCR)
tessdata_src = TESSERACT_DIR / "tessdata"
if tessdata_src.exists():
    datas.append((str(tessdata_src), "tessdata"))
else:
    print(f"⚠️  tessdata no encontrado en {tessdata_src}")

# 2. Licencias (ADR-006: documentar AGPL PyMuPDF + BSD PyPDF)
licenses_dir = ROOT / "licenses"
if licenses_dir.exists():
    datas.append((str(licenses_dir), "licenses"))

# 3. THIRD_PARTY_LICENSES.md y SOURCE_OFFER.txt
for f in ["THIRD_PARTY_LICENSES.md", "SOURCE_OFFER.txt"]:
    p = ROOT / f
    if p.exists():
        datas.append((str(p), "."))

# 4. Vendor source (documental package) - como datos, no para importar
vendor_src = VENDOR
if vendor_src.exists():
    datas.append((str(vendor_src), "vendor/document_engine/src"))

# Binarios adicionales (Tesseract + DLLs)
binaries = []
if TESSERACT_DIR.exists():
    tesseract_exe = TESSERACT_DIR / "tesseract.exe"
    if tesseract_exe.exists():
        binaries.append((str(tesseract_exe), "."))
    for dll in TESSERACT_DIR.glob("*.dll"):
        binaries.append((str(dll), "."))

# Hidden imports usando collect_submodules para packages namespace
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = [
    "encodings",
    "encodings.utf_8",
    "encodings.ascii",
    "encodings.latin_1",
]

# Collect all submodules of documental (ahora regular package con __init__.py)
hiddenimports += collect_submodules("documental")

# Collect all submodules of tech_cyan
hiddenimports += collect_submodules("tech_cyan")

# Third-party packages - collect_all handles datas/binaries/hiddenimports
from PyInstaller.utils.hooks import collect_all

for pkg in ["pymupdf", "customtkinter", "PIL", "pytesseract", "pypdf"]:
    ret = collect_all(pkg)
    datas += ret[0]
    binaries += ret[1]
    hiddenimports += ret[2]

# Excluir módulos innecesarios para reducir tamaño
# NOTA: unittest, pdb, pydoc, doctest SE MANTIENEN por seguridad (punto 5 Fase 1)
# Solo se excluyen librerías pesadas de ciencia de datos y torch (no usado)
excludes = [
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "torch",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
]

# Análisis SEPARADO para UI y CLI
# Analysis UI (CustomTkinter, sin consola)
a_ui = Analysis(
    [str(ENTRY_UI)],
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

# Analysis CLI (consola)
a_cli = Analysis(
    [str(ENTRY_CLI)],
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

# PYZ separado para cada analysis
pyz_ui = PYZ(a_ui.pure, a_ui.zipped_data, cipher=None)
pyz_cli = PYZ(a_cli.pure, a_cli.zipped_data, cipher=None)

# Añadir base_library.zip a zipfiles explícitamente (Analysis lo pone en datas como 'DATA')
# El PKG/EXE lo necesita como 'ZIPFILE' para el bootloader
base_lib_zip = Path("build") / "TechCyanDesktopAdvanced" / "base_library.zip"
# Nota: base_library.zip se crea durante el Analysis, así que estará en workpath
# Lo añadimos a zipfiles de ambos analyses para que el EXE lo incluya correctamente
a_ui.zipfiles.append(("base_library.zip", str(base_lib_zip), "ZIPFILE"))
a_cli.zipfiles.append(("base_library.zip", str(base_lib_zip), "ZIPFILE"))

# Executable UI (sin consola)
exe_ui = EXE(
    pyz_ui,
    a_ui.scripts,
    a_ui.binaries,
    a_ui.zipfiles,
    a_ui.datas,
    name="tech-cyan",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# Executable CLI (con consola)
exe_cli = EXE(
    pyz_cli,
    a_cli.scripts,
    a_cli.binaries,
    a_cli.zipfiles,
    a_cli.datas,
    name="documental",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# Build onedir (carpeta completa) con COLLECT único
coll = COLLECT(
    exe_ui,
    exe_cli,
    a_ui.binaries + a_cli.binaries,
    a_ui.zipfiles + a_cli.zipfiles,
    a_ui.datas + a_cli.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="TechCyanDesktopAdvanced",
    exclude_binaries=["*.h", "*.lib", "*.a", "*.hpp", "*.pdb"],
    exclude_datas=["*.h", "*.lib", "*.a", "*.hpp", "*.pdb"],
)