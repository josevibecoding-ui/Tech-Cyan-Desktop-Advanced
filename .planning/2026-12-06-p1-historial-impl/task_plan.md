# Task Plan: P1-HISTORIAL-IMPL — Implementación vista Historial

## Goal

Implementar la vista **Historial** con 3 tabs (Conversaciones, Búsquedas, Operaciones) según el diseño técnico aprobado en P0-HISTORIAL-AUDITORIA. Implementación por fases: P1 (datos/migración) → P2 (servicios/integración) → P3 (GUI) → P4 (tests) → P5 (validación).

## Next Step

P4.5: Tests integración — conversación completa, búsqueda persistida, operación registrada

## Current Phase

Phase 4: Tests (unit + GUI + integración) — P4.1-4.4 complete (30 tests PASS), P4.5 in progress

## Phases

### Phase 1: Modelo de datos + Migración BD + DTOs + SettingsService/Repository

- [x] P1.1: Crear `src/tech_cyan/models.py` con 4 DTOs (ConversationSessionDTO, ConversationMessageDTO, SearchHistoryDTO, OperationHistoryDTO) + utilidades (new_id, now_iso, to_json, from_json)
- [x] P1.1: Actualizar `src/tech_cyan/__init__.py` para exportar nuevos DTOs y utilidades
- [x] P1.2: Migración BD en `vendor/document_engine/src/documental/database.py` — añadir 4 tablas + índices en `_create_tables()`
- [x] P1.3: Extender `Repository` con 20+ métodos CRUD para nuevas tablas (conversation_sessions, conversation_messages, search_history, operation_history)
- [x] P1.4: Extender `SettingsService` (src/tech_cyan/settings_service.py) con 15 métodos CRUD conversación/búsqueda/operaciones + imports uuid, json, datetime
- [x] P1.5: Verificar migración con `create_if_missing=True` y tests unitarios (modelos ✅, imports ✅)
- **Status:** complete

### Phase 2: HistoryService + Integración en ask/search/operaciones

- [x] P2.1: Crear `src/tech_cyan/history_service.py` (orquesta SettingsService + Repository)
- [x] P2.1: Actualizado `src/tech_cyan/__init__.py` para exportar HistoryService
- [x] P2.2: Integrado en `ask_document_question` — persiste conversación (sesión + mensajes + evidencia)
- [x] P2.3: Integrado en `search_documents` — persiste búsqueda en search_history
- [x] P2.4: Integrado en `_run_processing` / `_run_maintenance` — persiste operación en operation_history
- [ ] P2.5: Tests unitarios HistoryService + integración
- **Status:** complete

### Phase 3: Vista GUI Historial (3 tabs)

- [x] P3.1: Añadir vista "Historial" en sidebar (8va vista) + `_show_historial` + `_switch_historial_tab`
- [x] P3.2: Tab A Conversaciones — lista sesiones, panel chat, evidencia, nuevo chat, eliminar/archivar
- [x] P3.3: Tab B Búsquedas — lista consultas, repetir, abrir doc, eliminar entrada
- [x] P3.4: Tab C Operaciones — lista ops, detalle con warnings/errors, exportar, filtrar
- [x] P3.5: Integración en `_setup_ui` + `_show_historial` + `_switch_historial_tab` + handlers de eventos
- **Status:** complete

### Phase 4: Tests (unit + GUI + integración)

- [x] P4.1: Tests unitarios SettingsService/Repository (HEADLESS_MOCK) — `test_history_services.py` (17/17 PASS)
- [x] P4.2: Tests GUI Historial Tab A (MockAdapter, MockCTk*) — conversación, chat, evidencia, nuevo, eliminar (6/6 PASS)
- [x] P4.3: Tests GUI Historial Tab B — lista búsquedas, repetir, abrir, eliminar (3/3 PASS)
- [x] P4.4: Tests GUI Historial Tab C — lista ops, detalle, exportar, filtrar (4/4 PASS)
- [ ] P4.5: Tests integración — conversación completa, búsqueda persistida, operación registrada
- [ ] P4.6: Regresión suite completa — 257 PASS + nuevos tests = 297+ PASS
- **Status:** in_progress

### Phase 5: Validación final + Documentación

- [ ] P5.1: Ejecutar suite completa (257 PASS + nuevos) — 0 FAIL
- [ ] P5.2: Validar migración BD con `create_if_missing=True` y BD existente
- [ ] P5.3: Actualizar docs — AGENTS.md, README.md, PROJECT_STATUS.md
- [ ] P5.4: Generar informe final en `docs/audits/P1_HISTORIAL_IMPLEMENTACION_REPORT.md`
- [ ] P5.5: Archivar planificación
- **Status:** pending

## Key Questions

1. ¿Migración BD automática con `create_if_missing=True` suficiente o script manual?
2. ¿Soft delete (`is_archived`) para conversaciones o hard delete? → Soft delete por defecto
3. ¿Exportar CSV en Tab C operaciones? → Sí, botón "Exportar CSV"

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| SQLite Tech Cyan para historial | ADR-002: dos bases separadas; historial es dato de Tech Cyan |
| Nuevas tablas especializadas | job_history genérico no sirve para consultas eficientes |
| DTOs en src/tech_cyan/models.py | No tocar vendor/document_engine; aislamiento por capas |
| Tests HEADLESS_MOCK | TESTS.md §4.6; entorno CI headless |
| Máx 2 skills: planning-with-files + document-engine | AGENTS.md §140 |
| Soft delete conversations | `is_archived=1` + `deleted_at`; UI muestra "Archivadas" con restaurar |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Actividad de implementación. Modificar código según diseño aprobado.
- Verificar reglas protegidas AGENTS.md §117-124 tras cada fase.
- Informe final en `docs/audits/P1_HISTORIAL_IMPLEMENTACION_REPORT.md`
- Dictamen esperado: APPROVED