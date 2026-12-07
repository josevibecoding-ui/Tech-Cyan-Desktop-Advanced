# Findings & Decisions — DOC-1-A6-BASELINE-LEEME

## Requirements

- Verificar BASELINE_PLAN.md (B1/B2) vs estado actual F4-2/PROJECT_STATUS/informes
- Evaluar LEEME_INTEGRACION.md (L1) vs docs especializadas (FRONTEND, BACKEND, TESTS, AGENTS)
- Propuesta A6 revisada: integración planning-with-files en AGENTS.md verificando comandos/argumentos/procedimientos reales, sin fases fijas, respetando 3 archivos operativos
- Generar informe final consolidado

## Research Findings

### Contexto: Estado actual post-DOC-1

- F4-2: APROBADO (04/12/2026) — 257 tests PASS, 3 runs 0% variabilidad
- P0: APPROVED WITH OBSERVATIONS (integración AGENTS+Superpowers)
- P1: APPROVED WITH OBSERVATIONS (validación FRONTEND/BACKEND/TESTS + botón refresh)
- P1-R1: APPROVED (auditoría correctiva)
- P2: Ejecutada headless — 94 tests PASS, APPROVED WITH OBSERVATIONS (T3 PARTIAL, T4 NOT_RUN)
- DOC-1: 6 cambios autorizados + 7 factuales aplicados; A6 RECHAZADA

### Documentos a Verificar

| Documento | Ubicación | Estado |
|-----------|-----------|--------|
| BASELINE_PLAN.md | `docs/development/BASELINE_PLAN.md` | Canónico (13/11/2026) — no inspeccionado en detalle |
| LEEME_INTEGRACION.md | `LEEME_INTEGRACION.md` (raíz) | Untracked, posible duplicado |
| F4-2_INFORME_MAESTRO.md | `docs/informes/F4-2_INFORME_MAESTRO.md` | Índice maestro, todos bloques APPROVED |
| PROJECT_STATUS.md | `docs/PROJECT_STATUS.md` | Actualizado DOC-1 (P0/P1/P1-R1/P2 en tabla) |
| Informes P0, P1, P1-R1, P2 | `docs/informes/`, `docs/audits/` | Dictámenes documentados |

### Skills planning-with-files — Comandos Reales a Verificar

Desde `.opencode/skills/planning-with-files/`:
- `scripts/init-session.sh` / `init-session.ps1` — Inicializar planificación
- `scripts/check-complete.sh` / `check-complete.ps1` — Validar formato (`--validate`)
- `scripts/set-active-plan.sh` / `set-active-plan.ps1` — Listar (`--list`), archivar (`--archive`), restaurar (`--restore`)
- `scripts/resolve-plan-dir.sh` / `resolve-plan-dir.ps1` — Resolver directorio plan
- `scripts/session-catchup.py` — Recuperación sesión (`--metadata`, `--replay`)
- `scripts/gate-stop.sh` — Modo gated
- `scripts/inject-plan.py` / `inject-plan.sh` — Inyección plan
- `scripts/ledger-summary.sh` — Resumen ledger
- `scripts/skill-hook.sh` — Hooks (ignorado por OpenCode, plugin nativo maneja)

### Herramientas OpenCode Nativas (Plugin)

- `pwf_init` (name, mode=gated/autonomous) — Crea plan en `.planning/YYYY-MM-DD-<slug>/`
- `pwf_status` — Resume plan activo
- `pwf_check` — Verifica completitud fases

### Archivos Operativos Obligatorios (Skill)

1. `task_plan.md` — Fases con checkboxes, Status, Goal, Next Step, Key Questions, Decisions, Errors
2. `findings.md` — Research Findings, Technical Decisions, Issues, Resources
3. `progress.md` — Log sesión, Test Results, Error Log, 5-Question Reboot Check

### Procedimiento Nativo (Resumido de SKILL.md)

1. `pwf_init --name=<slug> --mode=gated` antes de trabajo sustantivo
2. Completar `task_plan.md` (Goal, Phases 3-7 con checkboxes, Status)
3. Validar: `check-complete.sh --validate .planning/.../task_plan.md`
4. Usar `findings.md` (hallazgos/decisiones) y `progress.md` (log, test results, 5-Question Reboot)
5. Actualizar tras cada fase: checkboxes `[x]`, Status `complete`, Next Step
6. Al cerrar: informe en `docs/audits/`, archivar `set-active-plan --archive <id> -Yes`

## Technical Decisions

| Decision | Rationale |
|----------|-----------|
| Fase 1: BASELINE_PLAN.md primero | Fuente canónica; debe reflejar estado real post-F4-2 |
| Fase 2: LEEME_INTEGRACION.md segundo | Evaluar duplicados antes de decidir consolidar/archivar |
| Fase 3: A6 revisada última | Depende de verificación comandos reales planning-with-files |

## Issues Encountered

| Issue | Resolution |
|-------|------------|

## Resources

- BASELINE_PLAN.md: `docs/development/BASELINE_PLAN.md`
- LEEME_INTEGRACION.md: `LEEME_INTEGRACION.md`
- planning-with-files skill: `.opencode/skills/planning-with-files/`
- F4-2 maestro: `docs/informes/F4-2_INFORME_MAESTRO.md`
- PROJECT_STATUS.md: `docs/PROJECT_STATUS.md` (actualizado DOC-1)

---

## Phase 1: Verificación BASELINE_PLAN.md (B1/B2) — Hallazgos

### B1: Comparación BASELINE_PLAN.md vs Estado Actual (Post-DOC-1)

| Aspecto | BASELINE_PLAN.md (03/12/2026) | Estado Actual Post-DOC-1 (05/12/2026) | Discrepancia |
|---------|-------------------------------|----------------------------------------|--------------|
| **Fecha corte** | 03/12/2026 | 05/12/2026 (post-F4-2, post-DOC-1) | +2 días; F4-2 aprobado 04/12 |
| **F4-2 Validación integral** | "Próximos pasos (F4-2)" §76 — **PENDIENTE** | **COMPLETADO y APROBADO** (04/12/2026) — F4-2_INFORME_MAESTRO.md gate final §279 | **MAYOR** — BASELINE dice pendiente; real = completado |
| **Tests totales** | 340 PASS / 329 únicos / 31 duplicados (§66-67, §70) | 257 PASS suite F4-2; 340 PASS reconciliado histórico (03/12) / 329 únicos | **MENOR** — Contexto diferente: F4-2 suite final = 257; 340 incluye histórico |
| **A8: Credenciales Windows real** | "Backend Windows Credential Manager real **no verificado**" §70 | **VERIFICADO** (keyring + Windows Credential Manager real) — F4-2 maestro §40, §215 | **MAYOR** — BASELINE dice no verificado; real = verificado |
| **RA-01 Cancelación** | **PARCIAL** — "Pendiente: sección crítica `clean_derived_data`" §64, §79 | **IMPLEMENTADO** (checkpoints pre/post commit; no DURANTE transacción por seguridad BD) — F4-2 maestro §34, §168 | **MAYOR** — BASELINE dice pendiente; real = implementado pre/post |
| **Suite duplicada** | "Consolidar suite duplicada `test_f4_1_integration_logic.py`" §78 | **CONSOLIDADA** en F4-2 — F4-2 maestro §45 | **RESUELTA** |
| **E2E renombrado** | "Renombrar E2E a `INTEGRACION_ADAPTER_BD`" §81 | **REALIZADO** — F4-2 maestro §37, §82 | **RESUELTA** |
| **14 tests RA-01/RA-02** | "Implementar 14 tests deterministas" §80 | **IMPLEMENTADOS** (`test_ra01_ra02_deterministic.py`) — F4-2 maestro §44 | **RESUELTA** |
| **Verificar A8 backend real** | "Verificar backend Windows Credential Manager real (A8)" §82 | **VERIFICADO** — F4-2 maestro §40, §215 | **RESUELTA** |
| **P0, P1, P1-R1, P2** | **NO MENCIONADOS** (actividades documentales post-F4-1) | **COMPLETADAS**: P0 (APPROVED WITH OBSERVATIONS), P1 (APPROVED WITH OBSERVATIONS), P1-R1 (APPROVED), P2 headless (APPROVED WITH OBSERVATIONS) | **FALTANTE** — BASELINE no cubre actividades documentales post-F4-1 |
| **README.md** | "README.md actualizado" §9 | Reescrito en DOC-1 (estado real, sin cierre prematuro, P0=APPROVED WITH OBSERVATIONS, P2=94 PASS clarificado) | **ACTUALIZADO** |
| **PROJECT_STATUS.md** | No referenciado directamente | Actualizado DOC-1: tabla fases + P0/P1/P1-R1/P2, estado global, próximos pasos = secuencia Phase 4 | **ACTUALIZADO** |

### Resumen Discrepancias

| Nivel | Cuenta | Descripción |
|-------|--------|-------------|
| **MAYOR** (estado fase incorrecto) | 2 | F4-2 como pendiente vs completado; A8 no verificado vs verificado |
| **MAYOR** (criterio RA-01) | 1 | RA-01 PARCIAL pendiente vs implementado pre/post commit |
| **FALTANTE** (actividades no cubiertas) | 1 | P0, P1, P1-R1, P2 no documentados en BASELINE |
| **RESUELTAS** (ítems pendientes ya hechos) | 5 | Suite duplicada, E2E renombrado, 14 tests RA, A8 backend, checkpoints RA-01 |
| **ACTUALIZADOS** (docs ya corregidos) | 2 | README.md, PROJECT_STATUS.md |

---

### B2: Propuesta de Corrección BASELINE_PLAN.md

**Cambios requeridos (autorización condicionada B2):**

1. **Actualizar fecha de corte** → 05/12/2026
2. **Fase 10 → Cambiar a "F4-2 Validación integral"** con estado ✅ **COMPLETADO** (04/12/2026)
3. **Añadir filas para actividades documentales post-F4-1**:
   - P0 Integración AGENTS+Superpowers — APPROVED WITH OBSERVATIONS
   - P1 Validación FRONTEND/BACKEND/TESTS — APPROVED WITH OBSERVATIONS
   - P1-R1 Auditoría Correctiva — APPROVED
   - P2 Validación Ciclo Vida Asíncrono — APPROVED WITH OBSERVATIONS (headless, T3 PARTIAL, T4 NOT_RUN)
4. **Corregir A8** → VERIFICADO (Windows Credential Manager real)
5. **Corregir RA-01** → Checkpoints pre/post commit implementados (no DURANTE transacción por seguridad BD)
6. **Marcar ítems "Próximos pasos F4-2" como RESUELTOS** (suite duplicada, E2E renombrado, 14 tests RA, A8 backend, checkpoints RA-01)
7. **Actualizar nota fecha** → 05/12/2026
8. **Referenciar F4-2_INFORME_MAESTRO.md** como dictamen final F4-2 (gate final §279)

**Autorización requerida:** Usuario debe aprobar B2 antes de aplicar.

---

## Phase 2: Evaluación LEEME_INTEGRACION.md (L1) — Hallazgos

### Análisis de LEEME_INTEGRACION.md

**Naturaleza del documento:** Guía de **instalación/integración** de un "Kit de instrucciones OpenCode" genérico que incluye:
- `AGENTS_INSTRUCCIONES.md` (bloque para integrar en AGENTS.md existente)
- `FRONTEND.md` (contrato CustomTkinter)
- `BACKEND.md` (contrato servicios/lógica/persistencia)
- `TESTS.md` (contrato pruebas/evidencia)
- `OPENCODE_BUILD_WORKFLOW.md` (protocolo agente build + prompt base)

**Estado actual del kit en el repo:**

| Componente del Kit | Existe en Repo | Estado | Notas |
|-------------------|----------------|--------|-------|
| `AGENTS_INSTRUCCIONES.md` | ❌ **NO EXISTE** | Referenciado en LEEME línea 5 | Nunca se copió/integró |
| `FRONTEND.md` | ✅ Existe (raíz) | Untracked | Contrato actual del proyecto |
| `BACKEND.md` | ✅ Existe (raíz) | Untracked | Contrato actual del proyecto |
| `TESTS.md` | ✅ Existe (raíz) | Untracked | Contrato actual del proyecto |
| `OPENCODE_BUILD_WORKFLOW.md` | ✅ Existe (`docs/development/`) | Untracked | Protocolo actual del proyecto |
| `AGENTS.md` | ✅ Existe | Modified (P0 + DOC-1) | Ya integra secciones especializadas + Superpowers |

### Evaluación: Duplicados, Obsoletos, Solapamientos, Gaps

| Aspecto | Hallazgo | Clasificación |
|---------|----------|---------------|
| **FRONTEND.md, BACKEND.md, TESTS.md** | Existen en raíz como contratos del proyecto; LEEME dice "copiar a raíz" — **ya hecho** | **YA INTEGRADO** (no duplicado) |
| **OPENCODE_BUILD_WORKFLOW.md** | Existe en `docs/development/`; LEEME dice copiar ahí — **ya hecho** | **YA INTEGRADO** |
| **AGENTS_INSTRUCCIONES.md** | **NO EXISTE** en repo; LEEME línea 5 dice "integrar en AGENTS.md existente" | **GAP** — Falta componente del kit original |
| **AGENTS.md actual** | Ya integra secciones "Documentación especializada" (§148-163) y "Integración de Superpowers" (§164-181) que cubren lo que el kit pretendía | **SUPERSEDIDO** — AGENTS.md ya tiene las instrucciones integradas |
| **Instrucciones de instalación** (líneas 11-38) | Procedimiento genérico "copiar 4 docs a raíz" — **ya ejecutado** en el pasado | **OBSOLETO** — Procedimiento ya completado |
| **Orden de integración** (líneas 28-38) | Pasos genéricos para adoptar el kit — **ya ejecutados** | **OBSOLETO** |
| **Primera prueba** (líneas 39-52) | Prompt de validación para agente `build` — útil como referencia histórica | **VALOR HISTÓRICO** |
| **Nota "Importante"** (líneas 53-55) | Advertencia: "base genérica conservadora, comparar con arquitectura real, ajustar sin eliminar protecciones" — **VÁLIDA** como principio | **VIGENTE** |

### Conclusión L1: Decisión sobre LEEME_INTEGRACION.md

| Opción | Evaluación |
|--------|------------|
| **Consolidar en docs especializadas** | No aplica — LEEME no tiene contenido técnico duplicado; es guía de instalación |
| **Archivar** | **RECOMENDADO** — Cumplió su propósito (instalación del kit). AGENTS_INSTRUCCIONES.md nunca existió; instalación ya completada. Valor: referencia histórica de cómo se adoptó el kit. |
| **Mantener en raíz** | No necesario — No es contrato técnico ni normativa; confunde si se deja junto a FRONTEND/BACKEND/TESTS |

**Recomendación L1:** **ARCHIVAR** LEEME_INTEGRACION.md en `docs/archive/integration-kit/` con nota explicativa. El kit ya se instaló; AGENTS.md ya integra lo pertinente; AGENTS_INSTRUCCIONES.md nunca existió. Conservar como evidencia histórica de la adopción del kit OpenCode.

**Autorización requerida:** Usuario debe aprobar archivado.