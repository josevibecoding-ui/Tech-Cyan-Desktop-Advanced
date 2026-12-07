# Findings & Decisions — DOC-1

Use this file as the durable knowledge base for discoveries, evidence, and decisions.

## Requirements

- Aplicar 20 propuestas de P0-DOC-R1: 10 factuales/menores + 8 con autorización explícita
- Verificar BASELINE_PLAN.md (B1/B2) y evaluar LEEME_INTEGRACION.md (L1)
- Generar informe final DOC-1 en docs/audits/
- NO modificar código, tests, config, deps, datos, ADRs, informes históricos

## Research Findings

### Propuestas Factuales/Menores (10) - Sin Autorización Requerida

| ID | Documento | Sección | Cambio | Justificación (P0-DOC-R1) |
|----|-----------|---------|--------|---------------------------|
| P1 | PROJECT_STATUS.md | Tabla fases (§6-23) | Añadir filas P0, P1, P1-R1, P2 | C17 OBSOLETE - no refleja actividades reales |
| P2 | PROJECT_STATUS.md | §75 Estado global | Actualizar texto | C18 SUPERSEDED - lista genérica |
| P3 | PROJECT_STATUS.md | §79 Próximos pasos | Secuencia Phase 4: DOC-1→DOC-2→P2→POST-F4-2 | C18 SUPERSEDED |
| F2 | FRONTEND.md | §8 Estados (§53) | Añadir "loading" a lista | Consistencia con F1 (patrón loading) |
| F3 | FRONTEND.md | §10 Pruebas frontend | Referencia TESTS.md §6.7 widget destruido | C14 INSTRUCTION_MISSING |
| T3 | TESTS.md | §10 Estados permitidos | Añadir HEADLESS_MOCK a tabla | Consistencia con T1 |
| O2 | OPENCODE_BUILD_WORKFLOW.md | §3-8 Pasos | Paso 0: pwf_init si ≥5 tool calls | Phase 5 integración |
| A4 | AGENTS.md | §183-187 Ponytail | Nota compatibilidad Ponytail + planning-with-files | Phase 5 deliverable |
| A3 | AGENTS.md | §131 ADRs | Verificar ruta docs/decisions/ (ya hecho en P0) | C1 EFFECTIVE |
| A5 | AGENTS.md | §197-214 edit-recovery | Sin cambio (protocolo válido) | Verificado en uso |

### Propuestas con Autorización Requerida (8)

| ID | Documento | Sección | Cambio | Clasificación | Riesgo |
|----|-----------|---------|--------|---------------|--------|
| A1 | AGENTS.md | §134-143 | Eliminar tabla 7 skills project-specific | REQUERIDA | Alto (normativa) |
| A2 | AGENTS.md | §164-181 | Aclarar: skills proyecto vs Superpowers; máx 2 TOTALES | REQUERIDA | Alto (normativa) |
| A6 | AGENTS.md | Nueva § | Sección "Integración planning-with-files" | REQUERIDA | Medio (normativa) |
| F1 | FRONTEND.md | §7 Hilo principal | Patrón StatusIndicator.set_loading(bool) | REQUERIDA | Medio (contrato visual) |
| T1 | TESTS.md | §4.6 Clasificación GUI | Criterio GUI headless + estado HEADLESS_MOCK | REQUERIDA | Alto (criterios tests) |
| T2 | TESTS.md | §6.7 Widgets destruidos | Template test widget destruido (nota mock limitación) | REQUERIDA | Alto (template tests) |
| O1 | OPENCODE_BUILD_WORKFLOW.md | §12 Prompt base | Alinear con AGENTS.md §134 (máx 2 skills) | REQUERIDA | Alto (protocolo build) |
| R1 | README.md | Completa | Reescritura estado F4-2 completado | REQUERIDA | Alto (público) |

### Verificaciones Condicionadas

| ID | Documento | Acción |
|----|-----------|--------|
| B1 | BASELINE_PLAN.md | Leer completo y comparar vs F4-2 maestro, PROJECT_STATUS.md, informes |
| B2 | BASELINE_PLAN.md | Si discrepancias > umbral, documentar y proponer corrección |
| L1 | LEEME_INTEGRACION.md | Evaluar: ¿Duplica FRONTEND/BACKEND/TESTS? ¿Obsoleto? ¿Consolidar/archivar? |

## Technical Decisions

| Decision | Rationale |
|----------|-----------|
| Factuales primero | Avance inmediato en cambios seguros; control en normativos |
| Un diff por cambio REQUERIDA | Revisión granular, aprobación individual |
| Verificar reglas protegidas tras cada cambio | AGENTS.md §117-124 son invariantes |

## Issues Encountered

| Issue | Resolution |
|-------|------------|

## Resources

- P0-DOC-R1 informe: docs/audits/P0_DOC_R1_RECONCILIACION_REPORT.md
- Matriz 20 propuestas: findings.md Phase 8 (plan P0-DOC)
- Reglas protegidas: AGENTS.md §117-124