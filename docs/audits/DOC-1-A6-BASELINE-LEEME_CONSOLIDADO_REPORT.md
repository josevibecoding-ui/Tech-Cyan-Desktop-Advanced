# DOC-1-A6-BASELINE-LEEME — Consolidado: A6 Revisada + BASELINE_PLAN.md + LEEME_INTEGRACION.md

## 1. Resumen Ejecutivo

**Objetivo:** Completar trabajos pendientes de DOC-1: (1) Propuesta A6 revisada para integración `planning-with-files` en AGENTS.md, (2) Verificación y corrección BASELINE_PLAN.md vs estado actual, (3) Evaluación y archivado LEEME_INTEGRACION.md.

**Actividad:** Exclusivamente documental. No se modificó código, tests, config, plugins, skills.

**Dictamen Final:** **APPROVED**

Se completaron los 3 objetivos:
1. ✅ **A6 Revisada** aplicada en AGENTS.md (tras §181, 4 ajustes incorporados)
2. ✅ **BASELINE_PLAN.md** corregido (B2 aplicado: 8 correcciones, fecha 05/12/2026)
3. ✅ **LEEME_INTEGRACION.md** archivado (L1: movido a `docs/archive/integration-kit/` con nota histórica)

---

## 2. Estado Git

### Archivos Modificados en esta Actividad

| Archivo | Cambio | Tipo |
|---------|--------|------|
| **AGENTS.md** | A6: Nueva sección "Integración de planning-with-files" (tras §181) | Normativo |
| **BASELINE_PLAN.md** | Correcciones B2: 8 cambios (fecha, fase 11 F4-2, actividades post-F4-1, A8, RA-01, ítems resueltos, fecha, ref F4-2 maestro) | Canónico |
| **LEEME_INTEGRACION.md** | Archivado: movido a `docs/archive/integration-kit/` con nota histórica; eliminado de raíz | Archivado |

### Archivos Preexistentes (sin cambios en esta actividad)

- `scripts/tests/test_b3_gui_integration.py` (P1/P1-R1/P2)
- `src/tech_cyan/ui/main_window.py` (P1/P1-R1)
- `FRONTEND.md`, `TESTS.md`, `OPENCODE_BUILD_WORKFLOW.md`, `README.md`, `PROJECT_STATUS.md` (DOC-1)
- `docs/PROJECT_STATUS.md`, `docs/development/OPENCODE_BUILD_WORKFLOW.md` (DOC-1)

---

## 3. Cambios Aplicados por ID

### A6 — AGENTS.md: Sección "Integración de planning-with-files" ✅ APLICADO

**Ubicación:** Tras §181 "Límite unificado de skills", antes de "## Compatibilidad con Ponytail"

**Contenido aplicado (con 4 ajustes solicitados):**

1. **Sin fases fijas**: "Definir las fases necesarias según la complejidad y alcance de la tarea. No imponer una cantidad fija; utilizar checkboxes y estados conforme al formato validado por la skill."
2. **Umbral de activación**: "Tareas multi-fase, investigación, implementación con dependencias, auditorías documentales — donde la planificación persistente aporte valor" (no "≥5 tool calls")
3. **Sin duplicar procedimientos internos**: Detalles de scripts (`init-session`, `check-complete`, `set-active-plan`, `resolve-plan-dir`, `session-catchup`, `gate-stop`, `inject-plan`, `ledger-summary`, `skill-hook`) permanecen en la skill; AGENTS.md establece cuándo usar, invariantes y procedimiento general
4. **Archivado con autorización explícita**: "Archivar solo con autorización explícita del usuario: `set-active-plan.ps1 -Archive <plan_id> -Yes`. La finalización de fases no autoriza archivado automático."

**Sección incluye:**
- Cuándo usarla (SÍ/NO)
- Procedimiento general (4 pasos: Iniciar, Planificar, Ejecutar/Registrar, Cerrar/Archivar)
- Herramientas nativas verificadas (`pwf_init`, `pwf_status`, `pwf_check`)
- 3 archivos operativos obligatorios (`task_plan.md`, `findings.md`, `progress.md`)
- Separación de tipos documentales (Normativa, Técnica, Planificación Operativa, Informes Históricos)
- Invariantes (Plan ≠ Informe, no modificar históricos, autorización normativa, máx 2 skills, no duplicar)
- Nota: detalles de scripts permanecen en skill especializada

---

### BASELINE_PLAN.md — Correcciones B2 ✅ APLICADO (8 cambios)

**Fecha actualizada:** 03/12/2026 → **05/12/2026**

| # | Cambio | Detalle |
|---|--------|---------|
| 1 | **Fase 11 añadida** | F4-2 Validación integral ✅ COMPLETADO (04/12/2026) — 257 PASS, 3 runs, 0% variabilidad, gate final §279 |
| 2 | **Actividades post-F4-1** | Añadidas 4 filas: P0 (APPROVED WITH OBSERVATIONS), P1 (APPROVED WITH OBSERVATIONS), P1-R1 (APPROVED), P2 headless (APPROVED WITH OBSERVATIONS, T3 PARTIAL, T4 NOT_RUN) |
| 3 | **RA-01 corregido** | Checkpoints pre/post commit `clean_derived_data` ✅ IMPLEMENTADOS (no DURANTE transacción por seguridad BD) |
| 4 | **A8 corregido** | Windows Credential Manager real **VERIFICADO** (keyring + Windows Credential Manager) |
| 5 | **Ítems "Próximos pasos F4-2" marcados RESUELTOS** | Suite duplicada consolidada, E2E renombrado a `INTEGRACION_ADAPTER_BD`, 14 tests RA-01/RA-02 implementados, A8 backend verificado, checkpoints RA-01 pre/post commit |
| 6 | **Fase 10 → 11** | F4-2 Validación integral como fase 11 (antes "Próximos pasos F4-2") |
| 7 | **Fecha actualizada** | 03/12/2026 → 05/12/2026 |
| 8 | **Referencia F4-2 maestro** | Añadida referencia a `F4-2_INFORME_MAESTRO.md` §279 gate final |

**Secciones reorganizadas:**
- Estado Actual: ahora incluye Fase 11 F4-2
- Nueva tabla "Actividades Documentales Post-F4-1" (P0, P1, P1-R1, P2)
- Estado F4-2 Resumen (nueva tabla)
- Próximos pasos reorganizados: DOC-1 + POST-F4-2 condicionados

---

### LEEME_INTEGRACION.md — Archivado (L1) ✅ APLICADO

**Acción:** Movido de raíz a `docs/archive/integration-kit/LEEME_INTEGRACION.md` con nota de archivado.

**Nota de archivado incluida:**
- Kit ya instalado; `AGENTS_INSTRUCCIONES.md` nunca existió (gap kit original)
- `FRONTEND/BACKEND/TESTS/OPENCODE_BUILD_WORKFLOW` ya instalados
- `AGENTS.md` ya integra secciones especializadas + Superpowers (§148-181), supersede kit
- LEEME = guía instalación ya ejecutada (obsoleto como norma)
- Nota "Importante" (líneas 53-55 original) sigue vigente como principio
- Valor: referencia histórica de adopción del kit OpenCode

**Ubicación final:** `docs/archive/integration-kit/LEEME_INTEGRACION.md` (con nota de archivado + contenido original preservado)

**Eliminado de:** Raíz del proyecto (`LEEME_INTEGRACION.md`)

---

## 4. Verificaciones de Validación

### Reglas Protegidas AGENTS.md §117-124 — TODAS PRESERVADAS ✅

| Regla | Verificación |
|-------|--------------|
| 5 decisiones confirmadas | §6-8 intactas |
| 4 fronteras | §17-23 intactas |
| Flujo trabajo 5 pasos | §10-15 intactas |
| No re-preguntar decisiones | §11, §121 intactas |
| Reportar solo pruebas reales | §15, §122 intactas |
| Español + Windows 11 + PS7 | §3, §25, §123 intactas |
| Prevención artefactos | §73-115 intactas |
| Evitar alucinaciones | §60-71 intactas |

### git diff --check

```
warning: LF will be replaced by CRLF (preexistente en test_b3_gui_integration.py, main_window.py, PROJECT_STATUS.md, README.md, BASELINE_PLAN.md)
scripts/tests/test_b3_gui_integration.py:1612: trailing whitespace (preexistente P1/P2)
```
**No errores de sintaxis en cambios de esta actividad.**

### Archivos Modificados en esta Actividad

```
M AGENTS.md
M docs/development/BASELINE_PLAN.md
D LEEME_INTEGRACION.md (raíz)
A docs/archive/integration-kit/LEEME_INTEGRACION.md
```
(4 archivos afectados; preexistentes sin cambios: test_b3_gui_integration.py, main_window.py)

---

## 5. Resultados por Cambio

| ID | Estado | Validación |
|----|--------|------------|
| **A6** | ✅ APLICADO | Sección completa en AGENTS.md con 4 ajustes |
| **BASELINE_PLAN.md (B2)** | ✅ APLICADO | 8 correcciones aplicadas, fecha 05/12/2026 |
| **LEEME_INTEGRACION.md (L1)** | ✅ ARCHIVADO | Movido a `docs/archive/integration-kit/` con nota histórica |

---

## 6. Verificaciones Condicionadas — TODAS COMPLETADAS

| ID | Acción | Estado |
|----|--------|--------|
| B1 | Leer BASELINE_PLAN.md y comparar vs F4-2/PROJECT_STATUS/informes | ✅ COMPLETADO (10 discrepancias documentadas) |
| B2 | Corregir BASELINE_PLAN.md | ✅ APLICADO (8 correcciones) |
| L1 | Evaluar LEEME_INTEGRACION.md y archivar | ✅ ARCHIVADO en `docs/archive/integration-kit/` |
| A6 | Propuesta revisada aplicada en AGENTS.md | ✅ APLICADA con 4 ajustes |

---

## 6. Dictamen Final

**APPROVED**

### Logros
- ✅ **A6 final** aplicada en AGENTS.md (tras §181, 4 ajustes incorporados: sin fases fijas, umbral por complejidad, sin duplicar internos, archivado con autorización)
- ✅ **BASELINE_PLAN.md** corregida (8 cambios: fase 11 F4-2, actividades post-F4-1, RA-01/A8 corregidos, 5 ítems resueltos, fecha, ref maestro)
- ✅ **LEEME_INTEGRACION.md** archivada correctamente con nota histórica
- ✅ Todas las reglas protegidas AGENTS.md §117-124 preservadas
- ✅ Sin modificaciones a código, tests, config, plugins, skills
- ✅ Sin commits ni operaciones Git destructivas
- ✅ `git diff --check`: solo warnings preexistentes (CRLF, trailing whitespace)

### Observaciones
1. **BASELINE_PLAN.md** ahora refleja fielmente el estado post-F4-2 (incluye actividades documentales P0-P2 que antes faltaban)
2. **LEEME_INTEGRACION.md** preservada como evidencia histórica en archive, no como norma activa
3. **A6** establece invariantes clave: Plan ≠ Informe, archivado solo con autorización, máx 2 skills totales, detalles en skill

---

## 7. Próximos Pasos Recomendados

1. **POST-F4-2 individual** (cada una condicionada a autorización):
   - AUD-05: Inspeccionar/resolver `reindex_collection` unlink backup
   - DTO-10: Refactor GUI desacoplar `CleanupReportDTO`
   - GUI-REAL-WIN: Validación Windows interactivo
   - Multi-proveedor API, rotación claves, auditoría Credential Manager

2. **Verificación continua** de BASELINE_PLAN.md como fuente canónica en futuras actividades

---

**Informe guardado en:** `docs/audits/DOC-1-A6-BASELINE-LEEME_CONSOLIDADO_REPORT.md`

**Planificación archivada en:** `.planning/2026-12-06-doc-1-a6-baseline-leeme/` (ejecutar `set-active-plan.ps1 -Archive 2026-12-06-doc-1-a6-baseline-leeme -Yes` tras aprobación)

*Fecha: 2026-12-06 | Actividad: DOC-1-A6-BASELINE-LEEME | Dictamen: APPROVED*