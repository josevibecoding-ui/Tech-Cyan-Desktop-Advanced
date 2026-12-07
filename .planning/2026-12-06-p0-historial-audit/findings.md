# Findings & Decisions — P0 Historial Auditoría

## Requirements

- Auditar estado actual de Tech Cyan Desktop Advanced
- Preparar diseño técnico de nueva vista **Historial** con 3 apartados:
  - A. Preguntas y conversaciones (sesiones temáticas, chats, nuevo chat, continuar, buscar, eliminar)
  - B. Búsqueda de archivos (consultas, filtros, resultados, repetir, abrir, eliminar)
  - C. Operaciones (scan, update, ocr, rebuild, validate, reindex, clean, validate + inicio/fin/duración/estado/advertencias/errores)
- Respetar arquitectura protegida: 2 SQLite independientes, DocumentEngineAdapter frontera, preserve/embedded/safe
- Entregar informe en docs/audits/

## Research Findings

### 1. Estado actual del repositorio (verificado)

#### MainWindow (src/tech_cyan/ui/main_window.py — 1914 líneas)
- **7 vistas existentes**: Inicio, Documentos, Búsqueda, Preguntar, Procesamiento, Mantenimiento, Configuración
- **Navegación**: Sidebar con SidebarButton, _switch_view oculta/muestra frames (_view_frames), _nav_buttons dict
- **Componentes reutilizables**: ModernCard, ModernButton, SidebarButton, StatusIndicator, EmptyState, ModernButton.set_loading
- **Workers**: threading.Thread(daemon=True) + queue.Queue + after(100, _process_job_queue)
- **Cancelación cooperativa**: _shutdown_cancel_event (threading.Event) inyectado en adapter via set_cancel_event()
- **Job queue**: _job_queue (queue.Queue) + _process_job_queue cada 100ms
- **Estados loading**: StatusIndicator.set_loading(bool), ModernButton.set_loading(bool)
- **Diálogos**: CTkToplevel con grab_set, transient, protocol WM_DELETE_WINDOW

#### Vistas existentes (resumen)
| Vista | Funcionalidad clave | Métodos adapter usados |
|-------|---------------------|------------------------|
| Inicio | Dashboard stats, acciones rápidas, últimas operaciones | get_engine_status, scan_collection, update_collection |
| Documentos | Lista, refresh, scan, ver detalle (get_document) | scan_collection, get_document |
| Búsqueda | FTS5 search, resultados con evidence | search_documents |
| Preguntar | ask_entry, provider mock/api, evidence/citations | ask_document_question |
| Procesamiento | 4 acciones: scan, update, ocr, rebuild | scan_collection, update_collection, process_pending_ocr, rebuild_search_index |
| Mantenimiento | 3 ops: validate, reindex, clean_derived_data | validate_engine, reindex_collection, clean_derived_data |
| Configuración | Colección, proveedor IA (A9), motor | SettingsService, CredentialService |

#### DocumentEngineAdapter (vendor/document_engine/src/documental/document_engine_adapter.py)
- **12 métodos contractuales**: get_engine_status, scan_collection, update_collection, search_documents, get_document, rebuild_search_index, process_pending_ocr, ask_document_question, validate_engine, clean_derived_data, reindex_collection, run_job
- **DTOs de retorno**: OperationResult con data: EngineStatusDTO, DocumentDTO, QueryResultDTO, UpdateReportDTO, ValidationReportDTO, OcrPageResultDTO, CleanupReportDTO, ReindexReportDTO
- **Cancelación cooperativa**: set_cancel_event(threading.Event), _check_cancelled() en OCR loop y reindex
- **Backup verificable**: _verify_backup_before_destructive() antes de update_collection y clean_derived_data
- **Autorización API (A9)**: _is_api_authorized() via SettingsService.is_ai_provider_authorized()
- **Proveedores**: mock (default) + api (requiere autorización explícita)
- **SettingsService inyectado**: get_settings_service() expone SettingsService para UI

#### Models/DTOs (vendor/document_engine/src/documental/models.py — 11 DTOs)
| DTO | Uso |
|-----|-----|
| OperationResult | Resultado estándar (success, message, data, warnings, error) |
| EngineStatusDTO | get_engine_status |
| DocumentDTO | get_document |
| UpdateReportDTO | update_collection |
| QueryResultDTO | ask_document_question, search_documents |
| ValidationReportDTO | validate_engine |
| OcrPageResultDTO | process_pending_ocr |
| CleanupReportDTO | clean_derived_data |
| ReindexReportDTO | reindex_collection |
| JobState | run_job, job_history |
| ProviderProfileDTO | proveedores IA |

#### SettingsService/CredentialService (src/tech_cyan/settings_service.py + vendor/document_engine/src/documental/settings_service.py)
- **SQLite Tech Cyan** (Repository): settings, provider_profiles (con authorized), job_history, settings, meta
- **Keyring**: CredentialService (Windows Credential Manager via keyring)
- **Autorización A9**: SettingsService.is_ai_provider_authorized() / set_ai_provider_authorized() / revoke_ai_provider_authorization() — columna authorized INTEGER en provider_profiles
- **Persistencia**: Tech Cyan usa Repository del motor (misma BD SQLite del motor para settings/providers/jobs)

#### Repository/Database (vendor/document_engine/src/documental/database.py)
- **Tablas motor**: documents, pages, pages_fts (FTS5), meta, artifacts, processing_runs
- **Tablas Tech Cyan**: job_history, provider_profiles (con authorized), settings, settings, meta
- **job_history**: job_id, status (pending/running/completed/failed/cancelled), progress, current_step, elapsed_seconds, error, extra (JSON)
- **provider_profiles**: id, name, base_url, model, created_at, updated_at, authorized (INTEGER DEFAULT 0)
- **settings**: key/value + updated_at
- **job_history**: job_id PK, status, progress, current_step, elapsed_seconds, error, extra (JSON)

#### Tests existentes
- **B3 GUI Integration**: 61 tests (7 vistas + workers + shutdown + race conditions)
- **P2 Validación ciclo vida asíncrono**: 8 tests nuevos + 1 existente (test_b3_shutdown_03) — 94 PASS
- **Engine isolated**: 33 tests
- **Total**: 257 PASS en F4-2 (3 runs, 0% variabilidad)
- **Clasificación**: HEADLESS_MOCK (tests headless con mocks, válidos para comportamiento observable, NO fidelidad visual Windows)

### 2. Análisis de funcionalidades existentes vs requeridas

#### A. Preguntas y conversaciones — PARCIAL
| Requerido | Existente | Gap |
|-----------|-----------|-----|
| Sesiones temáticas | ❌ | Nueva tabla conversation_sessions |
| Varios chats por sesión | ❌ | Nueva tabla conversation_messages |
| Nuevo chat | Parcial | ask_document_question existe, pero no persiste sesión |
| Continuar conversación | ❌ | Cargar mensajes previos, mantener contexto |
| Cambiar título | ❌ | Campo title en conversation_sessions |
| Consultar preguntas/respuestas/evidencias | Parcial | QueryResultDTO tiene evidence/citations, pero no persiste |
| Buscar conversaciones | ❌ | Índice/tabla con búsqueda |
| Eliminar conversaciones | ❌ | Soft delete o hard delete con confirmación |

#### B. Búsqueda de archivos — PARCIAL
| Requerido | Existente | Gap |
|-----------|-----------|-----|
| Consulta realizada | ✅ | search_documents + FTS5 |
| Fecha y hora | Parcial | No persiste timestamp de consulta |
| Filtros y tipo de búsqueda | Parcial | FTS5 query string, sin filtros guardados |
| Resultados e identificadores | ✅ | QueryResultDTO con document_id, page, evidence |
| Repetir búsqueda | ❌ | Re-ejecutar desde historial |
| Abrir documentos | ✅ | get_document + vista mantenimiento |
| Eliminar entradas historial | ❌ | Nueva tabla search_history |

#### C. Operaciones — PARCIAL
| Requerido | Existente | Gap |
|-----------|-----------|-----|
| Registrar: scan, update, ocr, rebuild, validate, reindex, clean | Parcial | job_history genérico existe, pero sin detalles por operación |
| Inicio, finalización, duración | Parcial | job_history tiene elapsed_seconds, pero no start/end timestamps separados |
| Estado (success/failed/cancelled) | ✅ | job_history.status |
| Resultado, advertencias, errores | Parcial | job_history.error + extra JSON, pero no estructurado por tipo operación |
| Historial unificado consultable | ❌ | Nueva tabla operation_history con campos tipados |

### 3. Componentes reutilizables identificados

| Componente | Ubicación | Reutilizable para Historial |
|------------|-----------|----------------------------|
| SidebarButton / _nav_buttons / _switch_view | main_window.py | ✅ 8va vista en sidebar |
| ModernCard, ModernButton, StatusIndicator, EmptyState | main_window.py | ✅ UI consistente |
| ModernButton.set_loading / StatusIndicator.set_loading | main_window.py | ✅ Loading states |
| _switch_view / _nav_buttons / _view_frames | main_window.py | ✅ Navegación |
| _job_queue + _process_job_queue + threading.Thread | main_window.py | ✅ Workers async |
| _run_maintenance / _run_processing / _run_processing | main_window.py | ✅ Patrones async |
| SettingsService / CredentialService | settings_service.py | ✅ Persistencia + keyring |
| Repository.job_history / save_job_state | database.py | ✅ Base para operation_history |
| job_history table (status, progress, elapsed, error, extra) | database.py | Extender para operation_history |
| MockAdapter / MockCTk* / TestContext | test_b3_gui_integration.py | ✅ Tests HEADLESS_MOCK |
| @pytest.mark.isolated | TESTS.md | ✅ Aislamiento |

### 4. Arquitectura protegida — Restricciones confirmadas

| Restricción | Estado | Implementación en diseño |
|-------------|--------|-------------------------|
| 2 SQLite independientes | ✅ | Historial en SQLite Tech Cyan (base propia), NO en motor |
| DocumentEngineAdapter única frontera | ✅ | Historial NO usa adapter; usa SettingsService/Repository directo |
| preserve: no mover PDFs | ✅ | Historial solo metadatos |
| embedded: adapter única frontera | ✅ | Historial usa SettingsService/Repository, no adapter |
| safe: backup verificable | ✅ | Nuevas tablas en BD Tech Cyan, backup existente cubre |
| Sin nube/sync | ✅ | Local-first |
| Sin embeddings | ✅ | No se requieren |
| GUI no SQL/HTTP/CLI | ✅ | Historial usa SettingsService/Repository (capa servicios) |

## Technical Decisions

| Decision | Rationale |
|----------|-----------|
| Historial en SQLite Tech Cyan (no motor) | ADR-002: dos bases separadas; historial es dato de Tech Cyan |
| Nuevas tablas especializadas (no extender job_history) | job_history genérico no permite consultas eficientes por tipo/conversación |
| DTOs en src/tech_cyan/models.py (nuevo) | No tocar vendor/document_engine; aislamiento por capas |
| 8va vista en sidebar (Historial) | Patrón _switch_view existente; 3 sub-pestañas A/B/C |
| Tests HEADLESS_MOCK | TESTS.md §4.6; entorno CI headless |
| Máx 2 skills: planning-with-files + document-engine | AGENTS.md §140; document-engine para DTOs/adapter |
| DTOs nuevos en src/tech_cyan/models.py | No tocar vendor; capa aplicación Tech Cyan |

## Issues Encountered

| Issue | Resolution |
|-------|------------|
| job_history genérico no sirve para consultas conversacionales | Nuevas tablas especializadas |
| DTOs de conversación/búsqueda no existen | Nuevos DTOs en src/tech_cyan/models.py |
| Tests GUI real Windows no ejecutados | HEADLESS_MOCK aceptado (TESTS.md §4.6) |

## Resources

- MainWindow: src/tech_cyan/ui/main_window.py
- Adapter: vendor/document_engine/src/documental/document_engine_adapter.py
- Models: vendor/document_engine/src/documental/models.py
- Settings: src/tech_cyan/settings_service.py + vendor/document_engine/src/documental/settings_service.py
- Database: vendor/document_engine/src/documental/database.py
- Tests: scripts/tests/test_b3_gui_integration.py
- Docs: AGENTS.md, FRONTEND.md, BACKEND.md, TESTS.md, ADR-001 a ADR-006