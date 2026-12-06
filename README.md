# Tech Cyan Desktop Advanced

![Status](https://img.shields.io/badge/status-validated-brightgreen)
![Tests](https://img.shields.io/badge/tests-257%2F257_passing-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows%2011%20x64-blue)
![Phase](https://img.shields.io/badge/F4--2-Approved-brightgreen)

## Estado Actual (05/12/2026)

**Fases de ingeniería completadas (F0–F4-2):**
- F0: Reconocimiento y baseline canónico (13/11/2026)
- F1–F4-2: Arquitectura, motor embedded, DocumentEngineAdapter, SQLite dual, UI CustomTkinter, IA multiproveedor (Mock + API autorizada), mantenimiento seguro, QA, PyInstaller onedir con Tesseract bundled
- **Validación integral F4-2**: 257 tests PASS, 3 runs consecutivas, 0% variabilidad (04/12/2026)

**Actividades documentales completadas:**
- P0: Integración de AGENTS.md con documentación especializada y reglas de Superpowers — **APPROVED WITH OBSERVATIONS**
- P1: Validación FRONTEND/BACKEND/TESTS + botón refresh estado motor — APPROVED WITH OBSERVATIONS
- P1-R1: Auditoría correctiva (tests loading, mocks, aserciones) — APPROVED

**Validación P2 (ciclo vida asíncrono GUI):**
- Ejecutada en entorno **headless** con mocks deterministas
- **Suite combinada**: 94 tests PASS (61 B3 GUI + 33 engine isolated), dictamen **APPROVED WITH OBSERVATIONS**
- **Tests P2 específicos**: 9 (8 nuevos + 1 existente `test_b3_shutdown_03`)
- Cobertura headless: P2-T1 (loading), P2-T2 (exclusión mutua), P2-T5 (liberación recursos) ✅
- Limitaciones documentadas: P2-T3 (resultado tardío shutdown) = **PARTIAL**; P2-T4 (widgets destruidos) = **NOT_RUN**
  - Requieren **GUI real Windows interactivo** para validación completa (mocks headless no replican TclError/destroy())

**Deudas técnicas abiertas (condicionadas a autorización):**
- AUD-05: `reindex_collection()` no verifica fallos `unlink` de `*.bak_reindex_*`
- DTO-10: GUI acoplada a `CleanupReportDTO` (refactor pendiente)
- GUI-REAL-WIN: Validación visual real en Windows interactivo
- Multi-proveedor API, rotación claves, auditoría Credential Manager

## Arquitectura

- **Capas**: Presentation (CustomTkinter) → Application → Domain → Infrastructure
- **Motor**: Embebido vía `DocumentEngineAdapter` (única frontera GUI→motor; sin SQL/HTTP/CLI en UI)
- **Datos**: 2 SQLite independientes (motor + Tech Cyan), FTS5, PDFs solo lectura (`preserve`)
- **IA**: MockProvider (default, sin red) + APIProvider (autorizado explícito con `--api-authorized`, Windows Credential Manager via `keyring`)
- **Empaquetado**: PyInstaller onedir (`tech-cyan.exe` GUI sin consola, `documental.exe` CLI con consola), Tesseract OCR 5.3.0 + tessdata bundled
- **Licencias**: AGPL-3.0 (PyMuPDF), BSD-3-Clause (PyPDF), Apache-2.0 (Tesseract), MIT (CustomTkinter)

## CLI

```bash
documental status|scan|update|search|show|rebuild-index|ocr|ask|validate
tech-cyan          # Lanza GUI
```

## Tests

- **Suite F4-2**: 257 PASS (F4-1 + F4-0 + RA-01/02 + A9), 3 runs 0% variabilidad
- **Reconciliado histórico**: 340 PASS / 329 únicos / 31 duplicados exactos / 1 `tech_test.py` ERROR preexistente
- **10 Casos Críticos**: 9 PASS, 1 PARCIAL (Cancelación cooperativa: checkpoints pre/post commit, no DURANTE transacción por seguridad BD)
- **Clasificación GUI**: `HEADLESS_MOCK` = comportamiento observable (callbacks, colas, flags); NO fidelidad visual real

## Documentación

- **Normativa**: AGENTS.md, FRONTEND.md, BACKEND.md, TESTS.md
- **ADRs**: `docs/decisions/ADR-001` a `ADR-006` (plataforma, motor, seguridad, local-first, IA, licencias)
- **Técnica**: `docs/architecture/`, `docs/development/` (BASELINE_PLAN, QUALITY_AND_TESTING, OPENCODE_BUILD_WORKFLOW, etc.)
- **Planificación persistente**: `planning-with-files` (`.planning/YYYY-MM-DD-<slug>/`)
- **Informes históricos**: `docs/audits/`, `docs/informes/`

## Próximos Pasos (Condicionados)

1. **DOC-1** (en curso): Actualización documental controlada (AGENTS, FRONTEND, TESTS, OPENCODE_BUILD_WORKFLOW, PROJECT_STATUS, README)
2. **POST-F4-2** (requieren autorización individual):
   - AUD-05: Inspeccionar/resolver `reindex_collection` unlink backup
   - DTO-10: Refactor GUI desacoplar `CleanupReportDTO`
   - GUI-REAL-WIN: Validación Windows interactivo
   - Multi-proveedor API, rotación claves, auditoría Credential Manager

---

> **Nota**: Este proyecto sigue un proceso de validación por fases con dictámenes documentados. "Completado" significa validado con evidencia; "condicionado" requiere autorización explícita. No hay cierre global prematuro: las deudas y validaciones pendientes están declaradas y trazadas.