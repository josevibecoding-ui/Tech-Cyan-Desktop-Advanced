# Task Plan: Ajuste hover y click en evidencias de "Hacer consulta"

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

En la vista "Hacer consulta" > zona "Respuesta", cada evidencia debe tener efecto hover y ser clickeable para abrir el documento PDF correspondiente en el visor del sistema.

## Next Step

Modificar `_display_ask_result` en main_window.py para reemplazar el CTkTextbox de evidencias por un frame scrollable con tarjetas de evidencia clickeables con hover.

## Current Phase

Name the phase currently being worked on.

Phase 2

## Phases

Break the task into three to seven verifiable phases. Use only `pending`, `in_progress`, or `complete` for each status and update the value when work advances.

Check each item after verifying its result. Keep the phase open while any item is unchecked. Record skipped or deferred steps in a note with the reason and any follow-up.

### Phase 1: Requirements & Discovery

- [x] Understand user intent: hover + click en evidencias para abrir PDF
- [x] Identify constraints: evidencia tiene document_id, filename, relative_path, page_number
- [x] Document findings in findings.md
- **Status:** complete

### Phase 2: Planning & Structure

- [x] Define technical approach: reemplazar textbox por frame scrollable con tarjetas ModernCard
- [x] Create project structure if needed
- [x] Document decisions with rationale
- **Status:** complete

### Phase 3: Implementation

- [x] Modificar `_create_vista_preguntar` para usar frame scrollable en lugar de textbox para evidencias
- [x] Modificar `_display_ask_result` para crear tarjetas de evidencia clickeables con hover
- [x] Añadir método `_on_open_evidence_document` para abrir PDF desde evidencia
- [x] Mantener respuesta y avisos en textbox, solo separar evidencias
- **Status:** complete

### Phase 4: Testing & Verification

- [x] Verificar que hover funciona en tarjetas de evidencia (ModernCard ya tiene hover)
- [x] Verificar que click abre el PDF correcto (reutiliza _on_view_document)
- [x] Verificar que respuesta y avisos siguen mostrándose (tests pasan)
- [x] Document test results in progress.md
- **Status:** complete

### Phase 5: Delivery

- [x] Review all output files
- [x] Ensure deliverables are complete
- [x] Deliver to user
- **Status:** complete

## Key Questions

Record important questions and replace them with answers as they are resolved.

1. ¿La evidencia siempre tiene document_id y relative_path? Sí, según evidence.py líneas 67-72
2. ¿Se usa os.startfile para abrir PDF? Sí, ver _on_view_document línea 735

## Decisions Made

Record significant choices and the reason for each one.

| Decision | Rationale |
|----------|-----------|
| Separar respuesta/avisos (textbox) de evidencias (frame scrollable) | Mantener texto seleccionable en respuesta, evidencias interactivas |
| Usar ModernCard para evidencias | Ya tiene hover implementado (líneas 76-94) |
| Reutilizar _on_view_document | Ya abre PDF con visor del sistema |

## Errors Encountered

Record each distinct error, the attempt number, and the resolution. Change the approach before retrying a failed action.

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.
