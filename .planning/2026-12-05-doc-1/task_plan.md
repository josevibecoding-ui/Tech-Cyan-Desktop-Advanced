# Task Plan: DOC-1 — Actualización Documental Controlada

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

Aplicar las 20 propuestas documentales preparadas en P0-DOC-R1: 10 cambios factuales/menores (sin autorización requerida) + 8 cambios con autorización explícita (presentar diffs para aprobación). Verificar BASELINE_PLAN.md y evaluar LEEME_INTEGRACION.md. Generar informe final DOC-1.

## Next Step

Iniciar Fase 1: Aplicar 10 cambios factuales/menores sin autorización requerida (PROJECT_STATUS.md, FRONTEND.md F2/F3, TESTS.md T3, OPENCODE_BUILD_WORKFLOW.md O2, AGENTS.md A4).

## Current Phase

Phase 1: Cambios Factuales/Menores (Sin Autorización)

## Phases

### Phase 1: Cambios Factuales/Menores (Sin Autorización Requerida)

- [x] PROJECT_STATUS.md: P1 - Añadir filas P0, P1, P1-R1, P2 a tabla fases (§6-23)
- [x] PROJECT_STATUS.md: P2 - Actualizar estado global (§75)
- [x] PROJECT_STATUS.md: P3 - Reemplazar próximos pasos con secuencia Phase 4 (§79)
- [x] FRONTEND.md: F2 - Añadir "loading" a lista estados visuales coherentes (§8, §53)
- [x] FRONTEND.md: F3 - Añadir referencia cruzada TESTS.md §6.7 en §10
- [x] TESTS.md: T3 - Añadir estado HEADLESS_MOCK a tabla §10
- [x] OPENCODE_BUILD_WORKFLOW.md: O2 - Añadir paso 0 planificación persistente (§3-8)
- [x] AGENTS.md: A4 - Añadir nota compatibilidad Ponytail + planning-with-files (§183-187)
- [x] Verificar que no hay regresiones en reglas protegidas AGENTS.md
- **Status:** complete

### Phase 2: Cambios con Autorización (6 aplicados, 1 rechazado, 1 pendiente)

- [x] **A1** AGENTS.md: Eliminar tabla skills project-specific §134-143 → sustituida por referencia breve (cuándo/dónde)
- [x] **A2** AGENTS.md: Límite unificado "máx 2 skills TOTALES" añadido tras §181
- [x] **F1** FRONTEND.md: §7.x patrón set_loading(True/False) con restauración estado previo + requerimiento set_status() tras resultado
- [x] **T1** TESTS.md: §4.6 clasificación GUI headless (mocks) + HEADLESS_MOCK con limitaciones
- [x] **T2** TESTS.md: §6 Template test widget destruido con TclError, no actualización, liberación estado, nota NO declarar P2-T4 completado
- [x] **O1** OPENCODE_BUILD_WORKFLOW.md: §13 Límite skills 2 TOTALES + ejemplos (no obligatorios)
- [x] **R1** README.md: Reescritura completa estado real (P0 APPROVED WITH OBSERVATIONS, P2 94 PASS clarificado, sin cierre prematuro)
- [ ] **A6** AGENTS.md: RECHAZADA — pendiente propuesta revisada (verificar comandos/argumentos/procedimientos reales planning-with-files, sin fases fijas, respetar 3 archivos operativos)
- [ ] Presentar diffs finales al usuario
- **Status:** complete (6 aplicados, 1 rechazado)

### Phase 3: Verificaciones Condicionadas

- [ ] BASELINE_PLAN.md: B1 - Leer completo y comparar vs F4-2 maestro, PROJECT_STATUS.md, informes
- [ ] BASELINE_PLAN.md: B2 - Si discrepancias > umbral, documentar y proponer corrección
- [ ] LEEME_INTEGRACION.md: L1 - Evaluar duplicado/obsoleto vs docs especializadas
- **Status:** pending

### Phase 4: Validación Final y Informe

- [ ] Ejecutar validaciones documentales (grep, diff, referencias)
- [ ] Verificar reglas protegidas AGENTS.md §117-124 preservadas
- [ ] Generar informe final: docs/audits/DOC-1_ACTUALIZACION_DOCUMENTAL_REPORT.md
- [ ] Archivar planificación
- **Status:** pending

## Key Questions

1. ¿Usuario aprueba cada uno de los 8 cambios REQUERIDA individualmente?
2. ¿BASELINE_PLAN.md tiene discrepancias que requieran corrección?
3. ¿LEEME_INTEGRACION.md se consolida, archiva o mantiene?

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Separar factuales vs autorización | Permite avance inmediato en cambios seguros; control en cambios normativos |
| Modo gated | Requiere aprobación explícita entre fases críticas |
| Una skill: planning-with-files | Actividad documental, no requiere Superpowers adicionales |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.
- Actividad EXCLUSIVAMENTE documental. NO modificar código, tests, config, deps, datos.