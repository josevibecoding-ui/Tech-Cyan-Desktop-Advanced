# Task Plan: Fix Historial View - Consultas tab with hover/click to open in Preguntar

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

En la vista "Historial", cambiar pestaña "Conversaciones" a "Consultas", solucionar por qué no se muestra el historial de búsquedas, y hacer que las consultas históricas sean una lista con fecha/etiquetas, con hover y click para abrir la consulta en "Hacer consulta" con sus respuestas y evidencia.

## Next Step

Analizar el código existente del historial de búsquedas y conversaciones, identificar por qué no se muestran las búsquedas, y diseñar la solución para abrir consultas históricas en la vista Preguntar.

## Current Phase

Name the phase currently being worked on.

Phase 1

## Phases

Break the task into three to seven verifiable phases. Use only `pending`, `in_progress`, or `complete` for each status and update the value when work advances.

Check each item after verifying its result. Keep the phase open while any item is unchecked. Record skipped or deferred steps in a note with the reason and any follow-up.

### Phase 1: Requirements & Discovery

- [x] Understand user intent: rename "Conversaciones" → "Consultas", fix search history display, add hover/click to open in Preguntar
- [x] Identify constraints: search_history table has query, created_at, results_count, doc_ids_json, search_type, etc.
- [x] Document findings in findings.md
- **Status:** complete

### Phase 2: Planning & Structure

- [x] Define technical approach for:
  - Rename tab button label
  - Fix search history loading (verify _historial_cargar_busquedas)
  - Add hover/click to search history items
  - Create method to open historical search in Preguntar view with evidence
- [x] Document decisions with rationale
- **Status:** complete

### Phase 3: Implementation

- [x] Change tab label "Conversaciones" → "Consultas"
- [x] Fix/verify _historial_cargar_busquedas loads correctly
- [x] Modify _crear_busqueda_item to add hover effect and click handler
- [x] Create _historial_abrir_consulta_historica method to open in Preguntar view
- [x] Use existing _create_evidence_card pattern for historical search evidence
- [x] Add job queue handlers for ask_historical_result and ask_historical_error
- **Status:** complete

### Phase 4: Testing & Verification

- [x] Verify tab label changed (code review)
- [x] Verify search history loads and displays (code review + tests pass)
- [x] Verify hover effect on search items (ModernCard has hover, click binding added)
- [x] Verify click opens Preguntar view with query, answer, evidence (_historial_abrir_consulta_historica created)
- [x] Run existing tests (Preguntar 5/5, Historial 24/24, Race 15/15)
- [x] Build onedir successful
- **Status:** complete

### Phase 5: Delivery

- [x] Review all output files
- [x] Ensure deliverables are complete
- [x] Deliver to user
- **Status:** complete

## Key Questions

Record important questions and replace them with answers as they are resolved.

1. ¿Por qué no se muestra el historial de búsquedas? → Posible: filtro vacío, búsqueda no registrada, o bug en _historial_cargar_busquedas
2. ¿Cómo abrir consulta histórica en Preguntar? → Reutilizar patrón de _historial_abrir_conversacion pero para búsquedas
3. ¿Qué datos tiene search_history? → query, created_at, results_count, doc_ids_json, search_type, clicked_doc_id, evidence se guarda en add_search_history del adapter

## Decisions Made

Record significant choices and the reason for each one.

| Decision | Rationale |
|----------|-----------|
| Reutilizar _create_evidence_card para evidencias históricas | Consistencia con vista Preguntar, ya tiene hover y click |
| Cambiar solo label del botón, no la key interna | Mantener compatibilidad con código existente (key="conversaciones") |
| Abrir en vista Preguntar (no Búsqueda) | El usuario pide ver "respuestas y evidencia correspondiente" |

## Errors Encountered

Record each distinct error, the attempt number, and the resolution. Change the approach before retrying a failed action.

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.
