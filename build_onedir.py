#!/usr/bin/env python3
"""
Script de build PyInstaller onedir para Tech Cyan Desktop Advanced.

Uso:
    python build_onedir.py

Requisitos previos:
    - PyInstaller instalado (pip install pyinstaller)
    - Tesseract OCR instalado en el sistema (para bundling)
    - Dependencias del pyproject.toml instaladas

Valida checklist ADR-006 antes de empaquetar.
"""

import subprocess
import sys
import shutil
from pathlib import Path


def check_adr006_checklist():
    """Verifica que todos los archivos requeridos por ADR-006 existan."""
    print("🔍 Verificando checklist ADR-006...")

    required_files = {
        "licenses/AGPL-3.0.txt": "PyMuPDF (AGPL-3.0)",
        "licenses/BSD-3-Clause.txt": "PyPDF (BSD-3-Clause)",
        "licenses/Apache-2.0.txt": "Tesseract/pytesseract (Apache-2.0)",
        "licenses/MIT.txt": "customtkinter (MIT)",
        "licenses/HPND.txt": "Pillow (HPND)",
        "THIRD_PARTY_LICENSES.md": "Resumen de licencias de terceros",
        "SOURCE_OFFER.txt": "Oferta de código fuente (AGPL-3.0)",
    }

    missing = []
    for f, desc in required_files.items():
        p = Path(f)
        if not p.exists():
            missing.append(f"  ❌ {f} ({desc})")
        else:
            print(f"  ✅ {f} ({desc})")

    if missing:
        print("\n❌ Faltan archivos requeridos por ADR-006:")
        for m in missing:
            print(m)
        return False

    print("\n✅ Checklist ADR-006 completo")
    return True


def find_tesseract():
    """Encuentra tesseract.exe y tessdata en el sistema."""
    # Buscar en PATH
    tesseract_exe = shutil.which("tesseract")
    if tesseract_exe:
        tesseract_dir = Path(tesseract_exe).parent
        tessdata_dir = tesseract_dir / "tessdata"
        if tessdata_dir.exists():
            return tesseract_exe, str(tessdata_dir)

    # Buscar en ubicaciones comunes de Windows
    common_paths = [
        Path(r"C:\Program Files\Tesseract-OCR"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR"),
        Path(r"C:\Tesseract-OCR"),
    ]

    for base in common_paths:
        exe = base / "tesseract.exe"
        tessdata = base / "tessdata"
        if exe.exists() and tessdata.exists():
            return str(exe), str(tessdata)

    return None, None


def build_onedir():
    """Ejecuta PyInstaller para crear distribución onedir."""

    # Verificar checklist ADR-006
    if not check_adr006_checklist():
        sys.exit(1)

    # Encontrar Tesseract
    tesseract_exe, tessdata_dir = find_tesseract()
    if not tesseract_exe:
        print("⚠️  ADVERTENCIA: Tesseract OCR no encontrado en el sistema.")
        print("   El OCR no funcionará en la distribución onedir.")
        print("   Instala Tesseract OCR y asegúrate de que tessdata/ esté accesible.")
    else:
        print(f"✅ Tesseract encontrado: {tesseract_exe}")
        print(f"✅ tessdata: {tessdata_dir}")

    # Limpiar builds anteriores
    for d in ["dist", "build"]:
        if Path(d).exists():
            print(f"🧹 Limpiando {d}/")
            shutil.rmtree(d)

    # Verificar que existe el entry point
    entry_point = "src/tech_cyan/app.py"
    if not Path(entry_point).exists():
        print(f"❌ Entry point no encontrado: {entry_point}")
        sys.exit(1)

    # Directorio vendor a incluir
    vendor_src = Path("vendor/document_engine/src")
    if not vendor_src.exists():
        print(f"❌ Vendor source no encontrado: {vendor_src}")
        sys.exit(1)

    # Construir comando PyInstaller
    cmd = [
        "pyinstaller",
        "--onedir",
        "--name=TechCyanDesktop",
        "--windowed",  # No console para GUI
        "--icon=NONE",  # Sin icono por ahora
        "--clean",
        "--noconfirm",
        # Hidden imports críticos
        "--hidden-import=pymupdf",
        "--hidden-import=customtkinter",
        "--hidden-import=PIL",
        "--hidden-import=pytesseract",
        "--hidden-import=pypdf",
        "--hidden-import=pymupdf",
        "--hidden-import=documental",
        "--hidden-import=documental.database",
        "--hidden-import=documental.models",
        "--hidden-import=documental.document_engine_adapter",
        "--hidden-import=documental.providers",
        "--hidden-import=documental.config",
        "--hidden-import=documental.scanner",
        "--hidden-import=documental.operations",
        "--hidden-import=documental.query",
        "--hidden-import=documental.evidence",
        "--hidden-import=documental.ocr",
        "--collect-all=pymupdf",
        "--collect-all=customtkinter",
        "--collect-all=PIL",
        # Excluir archivos innecesarios
        "--exclude-module=tests",
        "--exclude-module=pytest",
        "--exclude-module=matplotlib",
        "--exclude-module=numpy",
        "--exclude-module=scipy",
        "--exclude-module=pandas",
        # Datos adicionales - incluir vendor source
        "--add-data=licenses;licenses",
        "--add-data=THIRD_PARTY_LICENSES.md;.",
        "--add-data=SOURCE_OFFER.txt;.",
        f"--add-data={vendor_src};vendor/document_engine/src",
        # Entry point
        entry_point,
    ]

    # Añadir Tesseract si se encontró
    if tesseract_exe and tessdata_dir:
        cmd.extend([
            f"--add-binary={tesseract_exe};.",
            f"--add-data={tessdata_dir};tessdata",
        ])
    
    # Añadir tessdata local del proyecto (spa.traineddata, eng.traineddata)
    local_tessdata = Path("tessdata")
    if local_tessdata.exists():
        cmd.extend([
            f"--add-data={local_tessdata};tessdata",
        ])
        print(f"✅ tessdata local: {local_tessdata}")

    # Añadir archivo VERSION para la versión del build
    version_file = Path("VERSION")
    if version_file.exists():
        cmd.extend([
            f"--add-data={version_file};.",
        ])
        print(f"✅ VERSION: {version_file}")

    print("\n🚀 Ejecutando PyInstaller...")
    print(f"Comando: {' '.join(cmd)}")

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print("❌ Error en PyInstaller:")
        print(result.stdout)
        print(result.stderr)
        sys.exit(1)

    print("\n✅ Build completado exitosamente!")
    print(f"📦 Distribución en: dist/TechCyanDesktop/")

    # Verificar estructura básica
    dist_dir = Path("dist/TechCyanDesktop")
    if dist_dir.exists():
        print("\n📋 Estructura de distribución:")
        for item in sorted(dist_dir.rglob("*")):
            rel = item.relative_to(dist_dir)
            if item.is_file():
                size = item.stat().st_size
                print(f"  {rel} ({size:,} bytes)")

    # Copiar archivos de licencia a dist/licenses si no están
    dist_licenses = dist_dir / "licenses"
    if not dist_licenses.exists():
        shutil.copytree("licenses", dist_licenses)
        print("📄 Licencias copiadas a dist/TechCyanDesktop/licenses/")

    # Verificar archivos críticos en dist
    critical = [
        "TechCyanDesktop.exe",
        "licenses/AGPL-3.0.txt",
        "licenses/BSD-3-Clause.txt",
        "licenses/Apache-2.0.txt",
        "licenses/MIT.txt",
        "licenses/HPND.txt",
    ]

    print("\n🔍 Verificando archivos críticos en dist/:")
    for f in critical:
        p = dist_dir / f
        if p.exists():
            print(f"  ✅ {f}")
        else:
            print(f"  ❌ {f} - FALTA")

    print("\n✅ Build onedir completado!")
    print(f"📁 Directorio: {dist_dir.absolute()}")


if __name__ == "__main__":
    build_onedir()