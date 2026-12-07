# Task Plan: DOC-1-A6-BASELINE-LEEME — Propuesta A6 revisada + Verificación BASELINE_PLAN + Evaluación LEEME

## Goal

Completar los trabajos pendientes de DOC-1: (1) propuesta A6 revisada para integración planning-with-files en AGENTS.md verificando comandos/argumentos/procedimientos reales, (2) verificación BASELINE_PLAN.md vs F4-2/PROJECT_STATUS/informes, (3) evaluación LEEME_INTEGRACION.md vs docs especializadas.

## Next Step

Leer BASELINE_PLAN.md completo y comparar con F4-2 maestro, PROJECT_STATUS.md actualizado, e informes recientes.

## Current Phase

Phase 1: Verificación BASELINE_PLAN.md (B1/B2)

## Phases

### Phase 1: Verificación BASELINE_PLAN.md (B1/B2)

- [x] B1: Leer BASELINE_PLAN.md completo
- [x] B1: Comparar con F4-2_INFORME_MAESTRO.md
- [x] B1: Comparar con PROJECT_STATUS.md (actualizado DOC-1)
- [x] B1: Comparar con informes clave (P0, P1, P1-R1, P2, F4-2)
- [x] B2: Documentar discrepancias si las hay (> umbral) — 10 hallazgos (2 MAYOR, 1 FALTANTE, 5 RESUELTAS, 2 ACTUALIZADOS)
- [x] B2: Proponer corrección si discrepancias — 7 correcciones específicas en findings.md
- **Status:** complete

### Phase 2: Evaluación LEEME_INTEGRACION.md (L1)

- [x] Leer LEEME_INTEGRACION.md completo
- [x] Comparar con FRONTEND.md, BACKEND.md, TESTS.md, AGENTS.md
- [x] Identificar: duplicados, obsoletos, solapamientos, gaps
- [x] Determinar: consolidar en docs especializadas, archivar, o mantener
- **Status:** complete

### Phase 3: Propuesta A6 Revisada — Integración planning-with-files en AGENTS.md

- [x] Verificar comandos reales: pwf_init, pwf_status, pwf_check, check-complete.sh, set-active-plan, session-catchup.py
- [x] Verificar argumentos y procedimientos reales (modo gated, plan_id, validación formato)
- [x] Verificar 3 archivos operativos: task_plan.md, findings.md, progress.md
- [x] Redactar propuesta A6 revisada: sin fases fijas, respetando procedimiento nativo
- [x] Presentar diff para autorización → **APROBADO CON AJUSTES** (4 ajustes aplicados)
- [x] Aplicar A6 final en AGENTS.md (tras §181, antes de "Compatibilidad con Ponytail")
- **Status:** complete

### Phase 4: Aplicar Cambios Autorizados

- [x] Aplicar A6 revisada en AGENTS.md (tras §181, antes de "Compatibilidad con Ponytail") — **APLICADO**
- [x] Aplicar correcciones BASELINE_PLAN.md (B2) — **APLICADO** (8 correcciones)
- [x] Aplicar decisión LEEME: archivar en `docs/archive/integration-kit/` — **APLICADO**
- **Status:** complete

### Phase 5: Validación Final e Informe

- [x] Validar reglas protegidas AGENTS.md §117-124 — **PRESERVADAS**
- [x] Validar `git diff --check` — **PASS** (solo warnings preexistentes CRLF)
- [x] Generar informe final consolidado
- [x] Archivar planificación
- **Status:** complete

## Key Questions

1. ¿BASELINE_PLAN.md tiene discrepancias significativas vs estado actual (F4-2 aprobado, P0/P1/P1-R1/P2 completados)?
2. ¿LEEME_INTEGRACION.md duplica FRONTEND/BACKEND/TESTS/AGENTS o aporta valor único?
3. ¿La propuesta A6 revisada refleja fielmente el procedimiento nativo de planning-with-files?

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Separar en fases B1→L1→A6 | Verificación base primero, luego evaluación docs, luego propuesta normativa |
| Modo gated | Requiere aprobación explícita entre fases críticas |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|

## Notes

- Actividad EXCLUSIVAMENTE documental. NO modificar código, tests, config, plugins, skills.
- Preservar cambios preexistentes.
- No commits ni operaciones Git destructivas.