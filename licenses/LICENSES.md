# Resumen de Licencias - Tech Cyan Desktop Advanced

Este documento resume las licencias de las dependencias principales usadas en el proyecto, según lo definido en **ADR-006**.

## Dependencias con licencia copyleft / restrictiva

| Paquete | Licencia | Archivo | Uso |
|---------|----------|---------|-----|
| **PyMuPDF (fitz)** | **AGPL-3.0** | `licenses/AGPL-3.0.txt` | Extracción PDF (fallback). Ver ADR-006. |

> **ADR-006**: PyMuPDF se mantiene como fallback dual junto a PyPDF. Si se distribuye el binario, la licencia AGPL-3.0 requiere que el código fuente esté disponible para los usuarios. Ver `docs/decisions/ADR-006-extractor-license.md`.

## Dependencias con licencia permisiva

| Paquete | Licencia | Archivo | Uso |
|---------|----------|---------|-----|
| **PyPDF** | **BSD-3-Clause** | `licenses/BSD-3-Clause.txt` | Extracción PDF principal |
| **customtkinter** | **MIT** | (incluida en paquete) | UI |
| **Pillow** | **HPND** (similar a MIT) | (incluida en paquete) | Imágenes |
| **pytesseract** | **Apache-2.0** | `licenses/Apache-2.0.txt` | Wrapper Python para Tesseract |
| **Tesseract OCR** | **Apache-2.0** | `licenses/Apache-2.0.txt` | Motor OCR binario (bundled) |
| **Leptonica** | **BSD-like** | (incluida en Tesseract) | Dependencia de Tesseract |

## Licencias de la biblioteca estándar de Python

Python en sí usa la **Python Software Foundation License (PSF-2.0)**, compatible con todas las anteriores.

## Decisiones de distribución (ADR-006)

1. **PyMuPDF (AGPL) se mantiene como fallback** - no se elimina arbitrariamente.
2. **PyPDF (BSD) es el extractor principal** - compatible con distribución cerrada.
3. **Al distribuir binarios con PyInstaller onedir**, se incluyen los archivos de licencia en la carpeta `licenses/`.
4. **Código fuente disponible** en el repositorio Git para cumplimiento AGPL.

## Archivos de licencia incluidos en la distribución

```
licenses/
├── AGPL-3.0.txt      # PyMuPDF
├── BSD-3-Clause.txt  # PyPDF
└── Apache-2.0.txt    # Tesseract / pytesseract
```

---

*Generado como parte del Hito 8 - QA, licencias y PyInstaller onedir*