# Task Plan: P0-DOC — Reconciliación documental, planificación persistente y actualización de la secuencia de desarrollo

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

Realizar una auditoría documental completa del estado actual de Tech Cyan Desktop Advanced y actualizar la documentación y las instrucciones de trabajo de OpenCode para que reflejen fielmente el progreso técnico, actividades completadas, deudas abiertas, actividades pendientes y la secuencia correcta de las siguientes fases, integrando `planning-with-files` en el flujo de trabajo.

## Next Step

Iniciar Fase 0: Confirmar raíz real del proyecto, leer AGENTS.md completo, identificar instrucciones aplicables al agente `build`, inspeccionar instrucciones de `planning-with-files`, confirmar cómo se invoca la skill y su disponibilidad, identificar plugin asociado y skills de Superpowers disponibles.

## Current Phase

Phase 0: Inspección del entorno y de las instrucciones

## Phases

Break the task into three to seven verifiable phases. Use only `pending`, `in_progress`, or `complete` for each status and update the value when work advances.

Check each item after verifying its result. Keep the phase open while any item is unchecked. Record skipped or deferred steps in a note with the reason and any follow-up.

### Phase 0: Inspección del entorno y de las instrucciones

- [x] Confirmar raíz real del proyecto: `C:\workspace\Tech-Cyan-Desktop-Advanced`
- [x] Leer AGENTS.md completo (214 líneas, todas las reglas protegidas presentes)
- [x] Identificar instrucciones aplicables al agente `build` (OPENCODE_BUILD_WORKFLOW.md §1-12)
- [x] Inspeccionar instrucciones de `planning-with-files` en `.opencode/skills/planning-with-files/SKILL.md`
- [x] Confirmar cómo se invoca la skill: `pwf_init`, `pwf_status`, `pwf_check` (plugin `opencode-planning-with-files`)
- [x] Identificar plugin asociado: `.opencode/plugins/planning-with-files.ts` — inyecta plan activo en cada turno, modo gated re-prompt en `session.idle`
- [x] Identificar skills de Superpowers disponibles realmente: brainstorming, writing-plans, test-driven-development, systematic-debugging, verification-before-completion, code-review, using-superpowers, find-skills (vía plugin MCP/OpenCode)
- [x] Aplicar límite de skills (máximo 2 por actividad según AGENTS.md §134)
- **Status:** complete

### Phase 1: Inventario documental y estado Git

- [x] Identificar documentos existentes, especializados, informes P0/P1/P1-R1/F4-0/F4-1/F4-2, ADRs, prompts, índices maestros, archivos de planificación, skills e instrucciones
- [x] Revisar estado Git (modificados, nuevos no rastreados, eliminados, preexistentes, atribuibles a esta actividad)
- [x] Registrar hallazgos en findings.md
- **Status:** complete

### Phase 2: Matriz de reconciliación del proyecto

- [x] Crear matriz con clasificación de cada actividad (COMPLETED_VERIFIED, COMPLETED_REPORTED, PARTIAL, PENDING, BLOCKED, NOT_RUN, INCONCLUSIVE, SUPERSEDED, NOT_APPLICABLE)
- [x] Incluir campos: ID, Actividad, Estado anterior, Estado reconciliado, Evidencia, Dependencias, Observaciones, Próximo paso, Autorización
- [x] No convertir resultados declarados en verificados sin evidencia independiente
- [x] Conservar informes contradictorios explicando cuál es más reciente
- **Status:** complete

### Phase 3: Evaluación de coherencia documental

- [x] Evaluar instrucciones existentes y detectar: referencias inexistentes, fases completadas como pendientes, actividades pendientes no en secuencia, duplicados, conflictos AGENTS.md vs docs especializadas, reglas obsoletas, skills no disponibles, límites ambiguos, testing insuficiente, criterios de cierre sin evidencia, dependencias obsoletas
- [x] Clasificar hallazgos: EFFECTIVE, INSTRUCTION_MISSING, AMBIGUOUS, CONFLICT, REDUNDANT, OBSOLETE, UNVERIFIED
- [x] Indicar documento, sección y efecto práctico
- [x] No modificar instrucciones aún
- **Status:** complete

### Phase 4: Rediseño de la secuencia de trabajo

- [x] Proponer secuencia actualizada basada en dependencias reales
- [x] Distinguir: A) Trabajo completado, B) Validaciones pendientes, C) Deuda técnica, D) Trabajo condicionado, E) Trabajo excluido
- [x] Evaluar mínimo: cierre P0/P1, validaciones P1, P2 ciclo vida asíncrono, deudas F4-0/F4-1/F4-2, F-04 empaquetado, QA final, revisión documentación
- [x] Para cada fase: objetivo, alcance, dependencias, actividades, prioridad, criterios entrada/salida, tests/evidencias, riesgos, autorizaciones, fuera de alcance
- [x] Evitar abrir fases simultáneas con mismos archivos/contratos
- **Status:** complete

### Phase 5: Integración de planning-with-files

- [x] Definir uso de `planning-with-files` respetando procedimiento de la skill
- [x] Evaluar integración con AGENTS.md, OPENCODE_BUILD_WORKFLOW.md, PROMPT_MAESTRO.md, prompts de ejecución
- [x] Establecer: cuándo iniciar planificación, registrar objetivo/alcance, hallazgos/decisiones, progreso entre sesiones, tareas bloqueadas, actualizar tras cada bloque, verificaciones/resultados, evitar sustitución de informes técnicos, evitar contradicción con documentación normativa, cerrar/archivar planificación
- [x] Separar: documentación normativa, técnica, planificación operativa, informes
- [x] No convertir archivos temporales en fuentes de verdad
- **Status:** complete

### Phase 6: Actualización documental controlada

- [x] Preparar modificaciones solo tras completar fases anteriores
- [x] Priorizar: AGENTS.md, OPENCODE_BUILD_WORKFLOW.md, PROMPT_MAESTRO.md, docs/PROJECT_STATUS.md, índice maestro, docs especializadas solo con deficiencia concreta
- [x] No duplicar contenido, usar referencias
- [x] No introducir detalles operativos en AGENTS.md
- [x] No cambiar decisiones arquitectónicas ni reglas protegidas
- [x] No modificar informes históricos
- [x] No modificar código, tests, config, deps, datos
- [x] Solicitar autorización si cambio requiere decisión usuario
- **Status:** complete (propuestas preparadas, pendientes autorización usuario)

### Phase 7: Validación de los cambios

- [x] Verificaciones documentales y de consistencia (referencias, coherencia, contradicciones, estado-evidencia, decisiones protegidas, integración planning-with-files, AGENTS/workflow/prompts, ausencia cambios código no autorizados, ausencia cambios accidentales)
- [x] Comandos de inspección no destructivos
- [x] No ejecutar suite de tests de la aplicación
- [x] Registrar comandos exactos y resultados reales
- **Status:** complete

## Key Questions

Record important questions and replace them with answers as they are resolved.

1. ¿Está disponible `planning-with-files` y cómo se invoca exactamente?
2. ¿Qué skills de Superpowers están instaladas y cuáles aplican a esta tarea?
3. ¿Existe PROMPT_MAESTRO.md en el repositorio?
4. ¿Cuál es el estado real de P2 (ejecutado, pendiente, bloqueado)?
5. ¿Se ha resuelto AUD-05 (reindex_collection y archivos *.bak_reindex_*)?

## Decisions Made

Record significant choices and the reason for each one.

| Decision | Rationale |
|----------|-----------|
| Modo gated para planning-with-files | Requiere aprobación explícita antes de continuar entre fases |
| Máximo 2 skills por actividad | Según AGENTS.md §Skills |
| Actividad exclusivamente documental | Según objetivo y límites del prompt |

## Errors Encountered

Record each distinct error, the attempt number, and the resolution. Change the approach before retrying a failed action.

| Error | Attempt | Resolution |
|-------|---------|------------|
| (ninguno aún) | 1 | - |

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.
- Esta actividad es SOLO documental y de planificación. NO modificar código, tests, ni iniciar implementación.

---

### Phase 8: P0-DOC-R1 — Reconciliación de inconsistencias y preparación DOC-1

- [x] R1: Verificar recuento de 30 hallazgos declarados vs findings.md real; corregir totales (EFFECTIVE=18 no 13, AMBIGUOUS=2 no 3)
- [x] R2: Verificar 20 propuestas y reconciliar 7 vs 8 autorizaciones declaradas; O1 estado explícito confirmado REQUERIDA
- [x] R3: Inspeccionar P2_VALIDACION_CICLO_VIDA_ASINCRONO_GUI_REPORT.md: **INFORME DE EJECUCIÓN FINAL** — P2 EJECUTADA (8 tests nuevos, 94 PASS, APPROVED WITH OBSERVATIONS). T1/T2/T5 COMPLETED_VERIFIED, T3 PARTIAL, T4 NOT_RUN
- [x] R4: Distinguir P1-H03 (refresh manual) vs P2-T4 (shutdown); misma limitación mocks, contextos distintos; unificar en WIDGET-DESTROY
- [x] R5: Matriz completa 20 propuestas con trazabilidad (ID, hallazgo, doc/sección, cambio, clasificación, riesgo, dependencias, criterio validación, estado)
- [x] Confirmar secuencia: DOC-1 → POST-F4-2 (P2 ya ejecutada, no bloquea)
- [x] Actualizar task_plan.md, findings.md, progress.md
- [x] Generar informe independiente: docs/audits/P0_DOC_R1_RECONCILIACION_REPORT.md
- **Status:** complete