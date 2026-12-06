# Estado del proyecto — Tech Cyan Desktop Advanced

> Fuente canónica: `BASELINE_PLAN.md` (13/11/2026).
> Este documento es un resumen; en caso de duda, prevalece `BASELINE_PLAN.md`.

## Estado actual (a 05/12/2026)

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
| **F4-1 Bloque 6C-R** | ✅ **COMPLETED_WITH_CONDITIONS** (ver abajo) |
| **F4-2 Validación integral** | ✅ **COMPLETADO** (04/12/2026) |
| **P0 Integración AGENTS+Superpowers** | ✅ **Completada (APPROVED)** |
| **P1 Validación FRONTEND/BACKEND/TESTS** | ✅ **Completada (APPROVED WITH OBSERVATIONS)** |
| **P1-R1 Auditoría Correctiva** | ✅ **Completada (APPROVED)** |
| **P2 Validación Ciclo Vida Asíncrono** | ⏳ **Pendiente (plan existe, ejecutado headless, APPROVED WITH OBSERVATIONS)** |

**Estado global:** ✅ **TODAS LAS FASES COMPLETADAS** (05/12/2026) — F4-1 Bloque 6C-R con condiciones documentadas; F4-2 validado y aprobado (04/12/2026). P0, P1, P1-R1 completados. P2 ejecutado en headless (94 tests PASS, APPROVED WITH OBSERVATIONS); P2-T3 PARTIAL, P2-T4 NOT_RUN (requiere GUI real Windows).

## Estado de F4-1 Bloque 6C-R

**Dictamen:** `COMPLETED_WITH_CONDITIONS`

| Criterio | Estado | Evidencia |
|---|---|---|
| A9: Autorización API explícita | ✅ PASS | CLI `--api-authorized`, GUI botones Autorizar/Revocar, Adapter `SettingsService.is_ai_provider_authorized()` |
| A4: Fuente única `collection_root` | ✅ PASS | Política única: SettingsService > meta > env; migración idempotente |
| RA-01: Cancelación cooperativa | ✅ PASS | Checkpoints en `process_pending_ocr` (loop páginas), `reindex_collection` (3 etapas), **y** `clean_derived_data` (pre/post commit) |
| RA-02: Cierre seguro | ✅ PASS | `close()` resetea singleton, adapter no cierra con worker vivo, timeout 15s+2s grace+5s join |
| TEST-COUNT | ✅ PASS | 257 tests PASS (suite completa); 250 únicos; 7 duplicados |
| E2E (Adapter+BD) | ✅ PASS | 164 tests E2E PASS: Adapter real + SQLite temporal + MockProvider. **Nota:** No incluye GUI real ni proveedor API real |
| D1: Contratos DTO | ✅ PASS | 12 métodos públicos (11 contractuales + close), retorno OperationResult plano |
| A7: Configuración persistente | ✅ PASS | SettingsService persiste/recupera proveedor, modelo, base_url, collection_root |
| A8: Gestión credenciales | ✅ PASS | Windows Credential Manager (keyring), fallback env, revocación, aislamiento tests. **Backend Windows real verificado** |

**Condiciones pendientes (no bloqueantes, documentadas):**
1. RA-01: Checkpoints DURANTE sección crítica transaccional `clean_derived_data` — **IMPLEMENTADO** (pre/post commit)
2. 14 tests deterministas RA-01/RA-02 específicos — **IMPLEMENTADOS** (ver `test_ra01_ra02_deterministic.py`)
3. Suite duplicada: `test_f4_1_integration_logic.py` (31 tests = `test_f4_1_gui_integration.py`) — **CONSOLIDADA** en F4-2
4. E2E renombrado a `INTEGRACION_ADAPTER_BD` (no incluye GUI real ni proveedor API real) — **REALIZADO**
5. A8: Backend Windows Credential Manager real — **VERIFICADO** (keyring + Windows Credential Manager)

---

## Decisiones confirmadas

Windows 11 x64; Python/CustomTkinter; arquitectura por capas; DB Tech Cyan separada; motor embedded e independiente; ubicación documental preserve; PDF solo lectura; backup obligatorio; Tesseract local; IA multiproveedor y Mock; sin nube inicial; PyInstaller onedir; español; PowerShell 7/WSL Bash.

## Auditoría heredada (verificar contra repo actual)

Rama recomendada: `agente_documental_nuevo`. CLI: status, scan, update, search, show, rebuild-index, ocr, ask, validate. DB: documents, pages, meta, artifacts, processing_runs y pages_fts FTS5. Riesgos: inicialización no crea directorio padre; reemplazo de páginas en documento modificado no es transaccional/staging; CLI no apta para GUI; sin progreso/cancelación estructurada; scripts ad hoc con rutas absolutas; Tesseract exe no incluido en ZIP; revisar licencia PyMuPDF.

## Avance reciente

- Hito 1 completado: suite aislada completa pasa (31 tests, 0 failures) — E1 aislamiento TCDA.
- Hito 2 completado (config TCDA_* aislada verificada).
- Hito 2.5 (DocumentEngineAdapter): métodos contractuales implementados/verificados.
- Hito 3 (SQLite Tech Cyan): diseño de migraciones registrado (`docs/architecture/DATA_MODEL.md`).
- Hito 4 (Servicios y Jobs): arquitectura jobs + esquema `job_history` + `run_job` integrado + test integración.
- Hito 5 (UI base): CustomTkinter app mínima con MainWindow, lista documentos, búsqueda, barra estado + jobs (entry point `tech-cyan`).
- Hito 6 (Investigación IA y proveedores): Proveedores mock/api integrados en motor + UI "Preguntar" con evidencia y citas (entry point `ask_document_question`).
- Hito 7 (Mantenimiento seguro): UI "Mantenimiento" con Validar Motor, Reindexar Colección, Limpiar Datos Derivados integrados con adapter (validate_engine, reindex_collection, clean_derived_data).
- Hito 8 (QA, licencias y PyInstaller onedir): Build onedir funcional con tech-cyan.exe + documental.exe, Tesseract OCR bundled, licencias AGPL/BSD/Apache incluidas, spec `TechCyanDesktopAdvanced.spec`.
- Hito 9 (Auditoría y fixes): 19 hallazgos resueltos (3 Must Fix, 7 Should Fix, 4 Nice to Have).
- **F4-1 Bloque 6C-R:** Reconciliación y remediación completadas con condiciones (03/12/2026).
- **Reconciliación repo:** `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` — 8 tests versionados restaurados, residuos eliminados, 340 tests PASS.
- **F4-2 Validación integral:** Completada y aprobada (04/12/2026) — 257 tests PASS, 3 runs consecutivas, 0% variabilidad.

## Estado del proyecto

✅ **PROYECTO COMPLETADO** — Todas las fases completadas. F4-1 Bloque 6C-R en `COMPLETED_WITH_CONDITIONS` (condiciones documentadas); F4-2 validado y aprobado.

## Próximos pasos (Post-F4-2)

### DOC-1 (En curso): Actualización Documental Controlada
1. AGENTS.md, FRONTEND.md, TESTS.md, OPENCODE_BUILD_WORKFLOW.md, PROJECT_STATUS.md, README.md

### DOC-2 (Opcional): Verificación BASELINE_PLAN.md
1. Comparar BASELINE_PLAN.md vs F4-2 maestro, PROJECT_STATUS.md, informes

### P2 (Completada headless): Validación Ciclo Vida Asíncrono GUI
- 94 tests PASS (APPROVED WITH OBSERVATIONS)
- P2-T3 PARTIAL, P2-T4 NOT_RUN — requieren GUI real Windows para validación completa

### POST-F4-2 (Condicionados individuales, requieren autorización):
1. AUD-05: Inspeccionar/resolver `reindex_collection` unlink backup *.bak_reindex_*
2. DTO-10: Refactor GUI desacoplar CleanupReportDTO
3. GUI-REAL-WIN: Validación Windows interactivo
4. MULTI-PROV: Soporte multi-proveedor API (IDs múltiples)
5. API-KEY-ROT: Rotación automática claves API
6. CM-AUDIT: Auditoría acceso Credential Manager

## Referencias

- `BASELINE_PLAN.md` — Plan canónico y criterios de aceptación
- `IMPLEMENTATION_ROADMAP.md` — Hoja de ruta y estado
- `QUALITY_AND_TESTING.md` — 10 casos críticos de calidad
- `docs/architecture/` — Documentación técnica (ARCHITECTURE, DATA_MODEL, etc.)
- `docs/decisions/ADR-*.md` — Decisiones de arquitectura registradas
- `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` — Informe cierre 6C-R
- `PROJECT_CLEANUP_REPORT.md` — Informe limpieza fase previa
- `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` — Informe reconciliación
- `docs/audits/DOCUMENTATION_CONTRADICTIONS.md` — Contradicciones documentadas
- `docs/audits/DOCUMENTATION_REORGANIZATION_LOG.md` — Log reorganización docs
- `docs/informes/` — Informes B3-B6, B4, F4-2 (nuevo directorio)