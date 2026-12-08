# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('licenses', 'licenses'), ('THIRD_PARTY_LICENSES.md', '.'), ('SOURCE_OFFER.txt', '.'), ('vendor/document_engine/src', 'vendor/document_engine/src'), ('C:/Program Files/Tesseract-OCR/tessdata', 'tessdata'), ('tessdata', 'tessdata'), ('VERSION', '.')]
binaries = [('C:/Program Files/Tesseract-OCR/tesseract.EXE', '.')]
hiddenimports = ['pymupdf', 'customtkinter', 'PIL', 'pytesseract', 'pypdf', 'pymupdf', 'documental', 'documental.database', 'documental.models', 'documental.document_engine_adapter', 'documental.providers', 'documental.config', 'documental.scanner', 'documental.operations', 'documental.query', 'documental.evidence', 'documental.ocr']
tmp_ret = collect_all('pymupdf')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('PIL')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['src/tech_cyan/app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tests', 'pytest', 'matplotlib', 'numpy', 'scipy', 'pandas'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='TechCyanDesktop',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='NONE',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='TechCyanDesktop',
)
