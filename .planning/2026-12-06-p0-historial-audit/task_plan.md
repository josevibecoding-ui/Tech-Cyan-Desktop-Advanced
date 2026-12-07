# Task Plan: P0 — Auditoría de arquitectura y diseño técnico de la nueva vista Historial

## Goal

Auditar el estado actual de Tech Cyan Desktop Advanced y preparar el diseño técnico de una nueva vista principal denominada **Historial**, sin modificar código. Identificar componentes existentes, funcionalidades reutilizables, funcionalidades faltantes, y proponer arquitectura, modelo de datos, contratos e integración GUI.

## Next Step

Informe generado en docs/audits/P0_HISTORIAL_AUDITORIA_DISENO_REPORT.md. Esperando autorización para fase de implementación (P1-P5).

## Current Phase

Phase 5: Generación de informe final

## Phases

### Phase 1: Lectura de documentación normativa y especializada

- [x] Leer AGENTS.md completo (272 líneas)
- [x] Leer FRONTEND.md (175 líneas)
- [x] Leer BACKEND.md (159 líneas)
- [x] Leer TESTS.md (185 líneas)
- [x] Identificar skills aplicables: planning-with-files (1), document-engine (2) — máx 2 skills
- **Status:** complete

### Phase 2: Auditoría del estado actual (Inspección del repositorio)

- [x] Inspeccionar MainWindow: navegación, 7 vistas existentes, componentes, workers, job_queue
- [x] Inspeccionar DocumentEngineAdapter: 12 métodos contractuales, DTOs, cancelación cooperativa
- [x] Inspeccionar SettingsService/CredentialService: SQLite + keyring, autorización A9
- [x] Inspeccionar Repository: 2 SQLite independientes, job_history, provider_profiles, settings
- [x] Inspeccionar Models/DTOs: 11 DTOs contractuales (EngineStatusDTO, DocumentDTO, QueryResultDTO, etc.)
- [x] Inspeccionar MainWindow: 7 vistas (Inicio, Documentos, Búsqueda, Preguntar, Procesamiento, Mantenimiento, Configuración)
- [x] Inspeccionar workers/colas: threading.Thread + queue.Queue + after(100, _process_job_queue)
- [x] Revisar tests existentes: 61 tests B3 GUI + 33 engine isolated + tests P2
- **Status:** complete

### Phase 3: Análisis de funcionalidades existentes vs requeridas

- [x] **A. Preguntas y conversaciones**: Parcial — Existe vista "Preguntar" con ask_document_question, QueryResultDTO con evidence/citations, provider mock/api. FALTA: persistencia de conversaciones, sesiones temáticas, múltiples chats, búsqueda en historial, eliminación.
- [x] **B. Búsqueda de archivos**: Parcial — Existe vista "Búsqueda" con search_documents, FTS5, resultados con evidence. FALTA: persistencia de consultas, filtros, historial de búsquedas, repetir búsqueda.
- [x] **C. Operaciones**: Parcial — Existe vista "Mantenimiento" + "Procesamiento" con run_job, job_history, 7 operaciones (scan, update, ocr, rebuild, validate, reindex, clean). FALTA: registro unificado en Historial con detalles completos (inicio, fin, duración, estado, advertencias, errores).
- [x] **Persistencia**: Tech Cyan usa SQLite propio (Repository) + keyring. Ya existen tablas: job_history, provider_profiles, settings, meta. Motor documental usa su propia SQLite independiente (documents, pages, pages_fts, meta, artifacts, processing_runs).
- [x] **Jobs/Workers**: Sistema run_job + job_history implementado. Workers daemon + queue.Queue + polling 100ms. Cancelación cooperativa RA-01 implementada.
- **Status:** complete

### Phase 4: Diseño técnico propuesto

- [x] Arquitectura: nueva vista "Historial" en MainWindow (8va vista en sidebar)
- [x] Modelo de datos: 4 tablas nuevas en SQLite Tech Cyan (conversation_sessions, conversation_messages, search_history, operation_history)
- [x] Contratos: nuevos métodos en SettingsService/Repository + nuevos DTOs en src/tech_cyan/models.py
- [x] Integración GUI: nueva vista en sidebar, navegación _switch_view, reutilizar componentes (ModernCard, ModernButton, StatusIndicator, EmptyState)
- [x] Persistencia: nuevas tablas en SQLite Tech Cyan (job_history ya existe, extender/conversation_sessions, search_history, operation_history)
- [x] Reutilización: run_job + job_history existente, SettingsService, componentes UI (ModernCard, ModernButton, StatusIndicator, EmptyState, MockCTk* para tests)
- **Status:** complete

### Phase 5: Generación de informe final

- [x] Crear informe en docs/audits/P0_HISTORIAL_AUDITORIA_DISENO_REPORT.md
- [x] Verificar reglas protegidas AGENTS.md §117-124
- [x] Validar separación dos SQLite, DocumentEngineAdapter como frontera, sin nube/embeddings
- **Status:** complete

## Key Questions

1. ¿Persistencia de conversaciones en SQLite Tech Cyan o motor documental? → SQLite Tech Cyan (base propia, separada del motor)
2. ¿Extender job_history o nuevas tablas? → Nuevas tablas especializadas (conversation_sessions, conversation_messages, search_history, operation_history) para consultas eficientes
3. ¿DTOs nuevos en vendor/document_engine o en Tech Cyan? → DTOs de dominio en Tech Cyan (src/tech_cyan/models.py nuevo) para no tocar vendor
4. ¿Tests headless o GUI real? → Headless con mocks (HEADLESS_MOCK) + validación Windows si se autoriza

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| SQLite Tech Cyan para historial | ADR-002: dos bases separadas; historial es dato de Tech Cyan, no del motor |
| Nuevas tablas especializadas | job_history genérico no sirve para consultas eficientes por tipo/conversación |
| DTOs en src/tech_cyan/models.py | No tocar vendor/document_engine; aislamiento por capas |
| 8va vista en sidebar | Patrón _switch_view existente; 3 sub-pestañas A/B/C |
| Tests HEADLESS_MOCK | TESTS.md §4.6; entorno CI headless |
| Máx 2 skills: planning-with-files + document-engine | AGENTS.md §140 |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Actividad EXCLUSIVAMENTE de auditoría y diseño. NO modificar código.
- Informe en docs/audits/P0_HISTORIAL_AUDITORIA_DISENO_REPORT.md
- Dictamen esperado: APPROVED WITH OBSERVATIONS (diseño completo, pendiente autorización para implementación)