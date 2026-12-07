# Licencias de Terceros - Tech Cyan Desktop Advanced

Este documento enumera las licencias de todas las dependencias de terceros incluidas en la distribución onedir de Tech Cyan Desktop Advanced, conforme a **ADR-006**.

---

## Dependencias incluidas en la distribución onedir

| Paquete | Versión | Licencia | Archivo de licencia | Uso |
|---------|---------|----------|---------------------|-----|
| **PyMuPDF (fitz)** | 1.23.x | **AGPL-3.0** | `licenses/AGPL-3.0.txt` | Extracción PDF (fallback) |
| **PyPDF** | 4.x | **BSD-3-Clause** | `licenses/BSD-3-Clause.txt` | Extracción PDF principal |
| **customtkinter** | 5.x | **MIT** | `licenses/MIT.txt` | UI Framework |
| **Pillow** | 10.x | **HPND** | `licenses/HPND.txt` | Procesamiento de imágenes |
| **pytesseract** | 0.3.x | **Apache-2.0** | `licenses/Apache-2.0.txt` | Wrapper Python para Tesseract |
| **Tesseract OCR** | 5.x | **Apache-2.0** | `licenses/Apache-2.0.txt` | Motor OCR binario (bundled) |
| **Leptonica** | 1.82.x | BSD-like | (incluida en Tesseract) | Dependencia de Tesseract |
| **customtkinter deps** | - | MIT / BSD | (incluidas en paquete) | UI Framework deps |

---

## Licencias con requisitos de copyleft / atribución especial

### PyMuPDF (fitz) — AGPL-3.0
**Archivo:** `licenses/AGPL-3.0.txt`

PyMuPDF se distribuye bajo **GNU Affero General Public License v3.0 (AGPL-3.0)**.
Esta licencia requiere que, si se distribuye el software como binario (incluyendo PyInstaller onedir),
el código fuente completo esté disponible para los usuarios finales.

**Cumplimiento en esta distribución:**
- El código fuente completo del proyecto está disponible en el repositorio Git.
- Se incluye `licenses/AGPL-3.0.txt` en la distribución onedir.
- Se ofrece el código fuente a los usuarios vía `SOURCE_OFFER.txt`.

---

## Dependencias con licencia permisiva (incluidas sin restricciones adicionales)

| Paquete | Licencia | Archivo | Notas |
|---------|----------|---------|-------|
| **PyPDF** | BSD-3-Clause | `licenses/BSD-3-Clause.txt` | Extracción PDF principal |
| **customtkinter** | MIT | `licenses/MIT.txt` | UI Framework |
| **Pillow** | HPND | `licenses/HPND.txt` | Procesamiento de imágenes |
| **pytesseract** | Apache-2.0 | `licenses/Apache-2.0.txt` | Wrapper Python para Tesseract |
| **Tesseract OCR** | Apache-2.0 | `licenses/Apache-2.0.txt` | Motor OCR binario |
| **Leptonica** | BSD-like | (bundled con Tesseract) | Dependencia de Tesseract |
| **customtkinter deps** | MIT / BSD | (incluidas en paquete) | Deps de customtkinter |
| **Python stdlib** | PSF-2.0 | (incluida en Python) | Biblioteca estándar |

---

## Decisiones de distribución (ADR-006)

1. **PyMuPDF (AGPL) se mantiene como fallback** — no se elimina arbitrariamente.
2. **PyPDF (BSD) es el extractor principal** — compatible con distribución cerrada.
3. **Al distribuir binarios con PyInstaller onedir**, se incluyen los archivos de licencia en la carpeta `licenses/`.
3. **Código fuente disponible** en el repositorio Git para cumplimiento AGPL.

---

## Archivos de licencia incluidos en la distribución onedir

```
licenses/
├── AGPL-3.0.txt      # PyMuPDF (AGPL-3.0)
├── BSD-3-Clause.txt  # PyPDF
├── Apache-2.0.txt    # Tesseract / pytesseract
├── MIT.txt           # customtkinter
└── HPND.txt          # Pillow
```

---

## Oferta de código fuente (AGPL-3.0)

Ver `SOURCE_OFFER.txt` para la oferta formal de código fuente requerida por AGPL-3.0.

---

*Generado como parte del proceso de empaquetado PyInstaller onedir*
*Conforme a ADR-006 - ver `docs/decisions/ADR-006-extractor-license.md`*