---
name: packaging-windows
description: PyInstaller onedir, licencias (ADR-006), Tesseract y artefactos limpios.
compatibility: opencode
---

# packaging-windows

Reglas transversales: ver AGENTS.md.

## Checklist ADR-006 (PyMuPDF AGPL) — verificar antes de onedir
- [ ] `LICENSES/AGPL-3.0.txt` presente
- [ ] `THIRD_PARTY_LICENSES.md` con atribución a PyMuPDF, PyPDF, Tesseract,
      Pillow, CustomTkinter
- [ ] `SOURCE_OFFER.txt` con URL o texto de oferta de fuente
- [ ] PyMuPDF en `hiddenimports`
Si alguna falta: abortar empaquetado y reportar.

## PyInstaller onedir
- `--onedir`, `--collect-all pymupdf`, `--collect-all customtkinter`.
- Tesseract: `--add-data "tessdata;tessdata"` + verificar `tesseract.exe` incluido
  (riesgo 6 de PROJECT_STATUS.md).
- Verificar que onedir NO incluya: `tests/`, `organized_files/`, `.env*`,
  `*.sqlite*`, `.pytest_cache/`, `docs/adr/`.
- Firma de código: opcional V1; documentar como pendiente.

## Validación post-build
- Ejecutar onedir en VM limpia Windows 11 x64.
- Verificar que `documental status` funciona sin Python instalado.
- Verificar que no aparecen secretos en logs del onedir.