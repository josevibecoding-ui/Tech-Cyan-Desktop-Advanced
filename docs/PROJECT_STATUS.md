# Estado del proyecto — Tech Cyan Desktop Advanced

> Fuente canónica: `BASELINE_PLAN.md` (13/11/2026).
> Este documento es un resumen; en caso de duda, prevalece `BASELINE_PLAN.md`.

## Estado actual (a 28/11/2026)

| Fase | Estado |
|---|---|
| 0. Reconocimiento | ✅ Completada |
| 1. E1: Aislamiento TCDA | ✅ Completada (27/27 tests) |
| 2. E2: Estabilizar motor | ✅ Completada (27/27 tests) |
| 2.5. Adapter | ✅ Completada (12/12 métodos + tests) |
| 3. SQLite Tech Cyan | ✅ Completada (ER + migraciones) |
| 4. Servicios/Jobs | ✅ Completada (job_history + run_job + test) |
| 5. UI base | ✅ Completada (CustomTkinter + MainWindow) |
| 5. IA/Proveedores | ✅ Completada (mock/api + UI Preguntar) |
| 6. Mantenimiento seguro | ✅ Completada (UI + adapter) |
| 7. QA/Licencias/PyInstaller | ✅ Completada (onedir + licencias) |
| 8. Auditoría/Fixes | ✅ Completada (19 hallazgos resueltos) |

**Estado global:** ✅ **TODAS LAS FASES COMPLETADAS** (28/11/2026)

## Decisiones confirmadas
Windows 11 x64; Python/CustomTkinter; arquitectura por capas; DB Tech Cyan separada; motor embedded e independiente; ubicación documental preserve; PDF solo lectura; backup obligatorio; Tesseract local; IA multiproveedor y Mock; sin nube inicial; PyInstaller onedir; español; PowerShell 7/WSL Bash.

## Auditoría heredada (verificar contra repo actual)
Rama recomendada: `agente_documental_nuevo`. CLI: status, scan, update, search, show, rebuild-index, ocr, ask, validate. DB: documents, pages, meta, artifacts, processing_runs y pages_fts FTS5. Riesgos: inicialización no crea directorio padre; reemplazo de páginas en documento modificado no es transaccional/staging; CLI no apta para GUI; sin progreso/cancelación estructurada; scripts ad hoc con rutas absolutas; Tesseract exe no incluido en ZIP; revisar licencia PyMuPDF.

## Avance reciente

- Hito 1 completado: suite aislada completa pasa (31 tests, 0 failures) — E1 aislamiento TCDA.
- Hito 2 completado (config TCDA_* aislada verificada).
- Hito 2.5 (DocumentEngineAdapter): metodos contractuales implementados/verificados.
- Hito 3 (SQLite Tech Cyan): diseño de migraciones registrado (`docs/architecture/DATA_MODEL.md`).
- Hito 4 (Servicios y Jobs): arquitectura jobs + esquema `job_history` + `run_job` integrado + test integración.
- Hito 5 (UI base): CustomTkinter app mínima con MainWindow, lista documentos, búsqueda, barra estado + jobs (entry point `tech-cyan`).
- Hito 6 (Investigación IA y proveedores): Proveedores mock/api integrados en motor + UI "Preguntar" con evidencia y citas (entry point `ask_document_question`).
- Hito 7 (Mantenimiento seguro): UI "Mantenimiento" con Validar Motor, Reindexar Colección, Limpiar Datos Derivados integrados con adapter (validate_engine, reindex_collection, clean_derived_data).
- Hito 8 (QA, licencias y PyInstaller onedir): Build onedir funcional con tech-cyan.exe + documental.exe, Tesseract OCR bundled, licencias AGPL/BSD/Apache incluidas, spec `TechCyanDesktopAdvanced.spec`.
- Hito 9 (Auditoría y fixes): 19 hallazgos resueltos (3 Must Fix, 7 Should Fix, 4 Nice to Have).

## Estado del proyecto
✅ **PROYECTO COMPLETADO** — Todas las fases y auditoría finalizadas.

## Referencias
- `BASELINE_PLAN.md` — Plan canónico y criterios de aceptación
- `IMPLEMENTATION_ROADMAP.md` — Hoja de ruta y estado
- `QUALITY_AND_TESTING.md` — 10 casos críticos de calidad
- `docs/architecture/` — Documentación técnica (ARQUITECTURA, DATA_MODEL, etc.)
- `docs/decisions/ADR-*.md` — Decisiones de arquitectura registradas