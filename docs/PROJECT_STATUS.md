# Estado del proyecto — Tech Cyan Desktop Advanced

> Fuente canónica: `BASELINE_PLAN.md` (13/11/2026).
> Este documento es un resumen; en caso de duda, prevalece `BASELINE_PLAN.md`.

## Estado actual (a 13/11/2026)

| Fase | Estado |
|---|---|
| 0. Reconocimiento | ✅ Completada |
| 1. E1: Aislamiento TCDA | ~80% (27/27 tests) |
| 2. E2: Estabilizar motor | ~60% (27/27 tests) |
| 3. E3: Adapter + UI | 0% (pendiente) |
| 4–9 | 0% (pendientes de fases anteriores) |

## Decisiones confirmadas
Windows 11 x64; Python/CustomTkinter; arquitectura por capas; DB Tech Cyan separada; motor embedded e independiente; ubicación documental preserve; PDF solo lectura; backup obligatorio; Tesseract local; IA multiproveedor y Mock; sin nube inicial; PyInstaller onedir; español; PowerShell 7/WSL Bash.

## Auditoría heredada (verificar contra repo actual)
Rama recomendada: `agente_documental_nuevo`. CLI: status, scan, update, search, show, rebuild-index, ocr, ask, validate. DB: documents, pages, meta, artifacts, processing_runs y pages_fts FTS5. Riesgos: inicialización no crea directorio padre; reemplazo de páginas en documento modificado no es transaccional/staging; CLI no apta para GUI; sin progreso/cancelación estructurada; scripts ad hoc con rutas absolutas; Tesseract exe no incluido en ZIP; revisar licencia PyMuPDF.

## Avance reciente

- Hito 1 completado: suite aislada completa pasa (31 tests, 0 failures) — E1 aislamiento TCDA.
- Hito 2 completado (config TCDA_* aislada verificada).
- Hito 2.5 (DocumentEngineAdapter): metodos contractuales implementados/verificados.
- Hito 3 (SQLite Tech Cyan): diseno de migraciones registrado (`docs/architecture/DATA_MODEL.md`).
- Hito 4 (Servicios y Jobs): arquitectura jobs + esquema `job_history` + `run_job` integrado + test integración.
- Hito 5 (UI base): CustomTkinter app mínima con MainWindow, lista documentos, búsqueda, barra estado + jobs (entry point `tech-cyan`).
- Hito 6 (Investigación IA y proveedores): Proveedores mock/api integrados en motor + UI "Preguntar" con evidencia y citas (entry point `ask_document_question`).
- Hito 7 (Mantenimiento seguro): UI "Mantenimiento" con Validar Motor, Reindexar Colección, Limpiar Datos Derivados integrados con adapter (validate_engine, reindex_collection, clean_derived_data).
- Hito 8 (QA, licencias y PyInstaller onedir): Build onedir funcional con tech-cyan.exe + documental.exe, Tesseract OCR bundled, licencias AGPL/BSD/Apache incluidas, spec `TechCyanDesktopAdvanced.spec`.

## Próximos pasos
Ver `BASELINE_PLAN.md` para dependencias y estimaciones.
Ver `IMPLEMENTATION_ROADMAP.md` para hitos 0–8.
Ver `QUALITY_AND_TESTING.md` para los 10 casos críticos.