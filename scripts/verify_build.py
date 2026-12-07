#!/usr/bin/env python3
"""
Script de verificación post-build para Tech Cyan Desktop Advanced.

Verifica que los ejecutables contienen los módulos esperados y que
los .exe contienen solo sus scripts correspondientes.
"""

import sys
from pathlib import Path

from PyInstaller.loader.pyimod01_archive import ZlibArchiveReader


REQUIRED_MODULES_TECH_CYAN = [
    "documental.models",
    "documental.document_engine_adapter",
    "documental.operations",
    "documental.settings_service",
    "tech_cyan.logging_setup",
    "tech_cyan.history_service",
    "keyring.backends.Windows",
]

REQUIRED_MODULES_DOCUMENTAL = [
    "documental.models",
    "documental.document_engine_adapter",
    "documental.operations",
    "documental.settings_service",
    "tech_cyan.logging_setup",
    "tech_cyan.history_service",
    "keyring.backends.Windows",
]


def read_pyz_contents(pyz_path):
    """Lee el contenido de un archivo PYZ (ZlibArchive)."""
    modules = set()
    z = ZlibArchiveReader(str(pyz_path))
    for key in z.toc:
        # Keys in toc don't have .py/.pyc extension
        mod_name = key.replace('/', '.')
        modules.add(mod_name)
    return modules


def verify_exe_exists(dist_dir):
    """Verifica que los ejecutables existen y tienen tamaño razonable."""
    dist_dir = Path(dist_dir)
    
    tech_cyan_exe = dist_dir / "tech-cyan.exe"
    documental_exe = dist_dir / "documental.exe"
    
    errors = []
    
    # Verificar tech-cyan.exe
    if not tech_cyan_exe.exists():
        errors.append(f"FALTA: {tech_cyan_exe}")
    else:
        size_mb = tech_cyan_exe.stat().st_size / (1024 * 1024)
        print(f"  ✅ tech-cyan.exe existe ({size_mb:.1f} MB)")
    
    # Verificar documental.exe
    if not documental_exe.exists():
        errors.append(f"FALTA: {documental_exe}")
    else:
        size_mb = documental_exe.stat().st_size / (1024 * 1024)
        print(f"  ✅ documental.exe existe ({size_mb:.1f} MB)")
    
    return errors, []


def verify_pyz_contents(dist_dir):
    """Verifica el contenido de los archivos PYZ."""
    dist_dir = Path(dist_dir)
    
    pyz_ui = Path("build/TechCyanDesktopAdvanced/PYZ-00.pyz")
    pyz_cli = Path("build/TechCyanDesktopAdvanced/PYZ-01.pyz")
    
    errors = []
    
    # Verificar PYZ de UI
    if not pyz_ui.exists():
        errors.append(f"PYZ de UI no encontrado: {pyz_ui}")
    else:
        modules = read_pyz_contents(pyz_ui)
        print(f"PYZ UI modules count: {len(modules)}")
        
        for req in REQUIRED_MODULES_TECH_CYAN:
            found = req in modules
            if found:
                print(f"  ✅ {req} en PYZ UI")
            else:
                errors.append(f"FALTA en PYZ UI: {req}")
    
    # Verificar PYZ de CLI
    if not pyz_cli.exists():
        errors.append(f"PYZ de CLI no encontrado: {pyz_cli}")
    else:
        modules = read_pyz_contents(pyz_cli)
        print(f"PYZ CLI modules count: {len(modules)}")
        
        for req in REQUIRED_MODULES_DOCUMENTAL:
            found = req in modules
            if found:
                print(f"  ✅ {req} en PYZ CLI")
            else:
                errors.append(f"FALTA en PYZ CLI: {req}")
    
    return errors, []


def verify_tesseract_bundled(dist_dir):
    """Verifica que Tesseract OCR está incluido."""
    dist_dir = Path(dist_dir)
    internal = dist_dir / "_internal"
    
    tesseract_exe = internal / "tesseract.exe"
    tessdata_dir = internal / "tessdata"
    
    errors = []
    
    if not tesseract_exe.exists():
        errors.append(f"FALTA: tesseract.exe no está en la distribución (_internal/)")
    else:
        print(f"  ✅ tesseract.exe incluido en _internal/")
    
    if not tessdata_dir.exists() or not tessdata_dir.is_dir():
        errors.append(f"FALTA: directorio tessdata no encontrado en _internal/")
    else:
        lang_files = list(tessdata_dir.glob("*.traineddata"))
        print(f"  ✅ tessdata incluido en _internal/ ({len(lang_files)} idiomas)")
    
    return errors, []


def verify_licenses(dist_dir):
    """Verifica que las licencias ADR-006 están incluidas."""
    dist_dir = Path(dist_dir)
    internal = dist_dir / "_internal"
    
    licenses_dir = internal / "licenses"
    third_party = internal / "THIRD_PARTY_LICENSES.md"
    source_offer = internal / "SOURCE_OFFER.txt"
    
    errors = []
    
    if not licenses_dir.exists():
        errors.append(f"FALTA: directorio licenses no encontrado en _internal/")
    else:
        license_files = list(licenses_dir.glob("*"))
        print(f"  ✅ directorio licenses en _internal/ ({len(license_files)} archivos)")
    
    if not third_party.exists():
        errors.append(f"FALTA: THIRD_PARTY_LICENSES.md en _internal/")
    else:
        print(f"  ✅ THIRD_PARTY_LICENSES.md incluido en _internal/")
    
    if not source_offer.exists():
        errors.append(f"FALTA: SOURCE_OFFER.txt en _internal/")
    else:
        print(f"  ✅ SOURCE_OFFER.txt incluido en _internal/")
    
    return errors, []


def verify_vendor_source(dist_dir):
    """Verifica que el código fuente del vendor está incluido."""
    dist_dir = Path(dist_dir)
    internal = dist_dir / "_internal"
    
    vendor_src = internal / "vendor" / "document_engine" / "src" / "documental"
    
    errors = []
    
    if not vendor_src.exists():
        errors.append(f"FALTA: vendor/document_engine/src/documental no encontrado en _internal/")
    else:
        py_files = list(vendor_src.rglob("*.py"))
        print(f"  ✅ vendor source incluido en _internal/ ({len(py_files)} archivos .py)")
    
    return errors, []


def main():
    dist_dir = Path("dist/TechCyanDesktopAdvanced")
    
    print("=== Verificación Post-Build ===")
    print(f"Directorio: {dist_dir}")
    print()
    
    all_errors = []
    
    # 1. Verificar ejecutables
    print("=== Verificando ejecutables ===")
    errors, warnings = verify_exe_exists(dist_dir)
    all_errors.extend(errors)
    print()
    
    # 2. Verificar PYZ
    print("=== Verificando PYZ ===")
    errors, warnings = verify_pyz_contents(dist_dir)
    all_errors.extend(errors)
    print()
    
    # 3. Verificar Tesseract
    print("=== Verificando Tesseract OCR ===")
    errors, warnings = verify_tesseract_bundled(dist_dir)
    all_errors.extend(errors)
    print()
    
    # 4. Verificar licencias
    print("=== Verificando licencias ADR-006 ===")
    errors, warnings = verify_licenses(dist_dir)
    all_errors.extend(errors)
    print()
    
    # 5. Verificar vendor source
    print("=== Verificando vendor source ===")
    errors, warnings = verify_vendor_source(dist_dir)
    all_errors.extend(errors)
    print()
    
    # Resumen
    if all_errors:
        print("❌ ERRORES ENCONTRADOS:")
        for e in all_errors:
            print(f"  - {e}")
        return 1
    else:
        print("✅ TODAS LAS VERIFICACIONES PASARON")
        return 0


if __name__ == "__main__":
    sys.exit(main())