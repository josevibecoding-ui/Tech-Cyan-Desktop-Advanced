# DOC-1 — Actualización Documental Controlada

## 1. Resumen Ejecutivo

**Objetivo:** Aplicar las actualizaciones documentales preparadas en P0-DOC-R1: 10 cambios factuales/menores (sin autorización) + 8 cambios con autorización explícita. Verificar BASELINE_PLAN.md y evaluar LEEME_INTEGRACION.md.

**Actividad:** Exclusivamente documental. No se modificó código, tests, configuración, plugins ni skills.

**Dictamen Final:** **APPROVED WITH OBSERVATIONS**

Se aplicaron **6 de 7 cambios autorizados** + **7 cambios factuales/menores** (10 previstos - 3 ya en Phase 1). **1 cambio rechazado (A6)** pendiente de propuesta revisada.

---

## 2. Estado Git

### Archivos Modificados en DOC-1

| Archivo | Cambios | Tipo |
|---------|---------|------|
| **AGENTS.md** | A1 (tabla skills), A2 (límite unificado), A4 (compatibilidad Ponytail+planning) | Normativo |
| **FRONTEND.md** | F1 (patrón set_loading), F2 (lista estados), F3 (ref TESTS.md) | Contrato visual |
| **TESTS.md** | T1 (clasificación GUI headless + HEADLESS_MOCK), T2 (template widget destruido), T3 (estado HEADLESS_MOCK) | Contrato tests |
| **OPENCODE_BUILD_WORKFLOW.md** | O1 (prompt base límite skills), O2 (paso 0 pwf_init) | Protocolo build |
| **README.md** | R1 (reescritura estado real) | Público |
| **PROJECT_STATUS.md** | P1/P2/P3 (ya en Phase 1: tabla fases, estado global, próximos pasos) | Seguimiento |

### Archivos Preexistentes (sin cambios DOC-1)

| Archivo | Origen | Nota |
|---------|--------|------|
| `scripts/tests/test_b3_gui_integration.py` | P1/P1-R1/P2 | 265 líneas añadidas en fases previas |
| `src/tech_cyan/ui/main_window.py` | P1/P1-R1 | 41 líneas añadidas en fases previas |

### Archivos No Rastreados (documentación)

`.opencode/`, `.planning/`, `BACKEND.md`, `FRONTEND.md` (original), `LEEME_INTEGRACION.md`, `TESTS.md` (original), `docs/audits/`, `docs/development/OPENCODE_BUILD_WORKFLOW.md` (original), `docs/informes/`, `docs/superpowers/`

---

## 3. Cambios Aplicados por ID

### A1 — AGENTS.md: Eliminar tabla skills + referencia breve ✅ APLICADO

**Sección:** §134-143 → §134-141

**Antes:** Tabla de 7 skills project-specific con columnas "Skill | Cuándo cargarlo | Contrato específico"

**Después:** Texto narrativo:
- Skills de proyecto (9 listadas) → invocan via `skill` tool desde `.opencode/skills/`, cada una define su contrato
- Skills de Superpowers (8 listadas) → invocan via plugin MCP/OpenCode
- **Máximo 2 skills TOTALES por tarea** (proyecto + Superpowers combinadas)

**Justificación:** C2 OBSOLETE — tabla confundía skills internos vs Superpowers reales.

---

### A2 — AGENTS.md: Límite unificado "máx 2 skills TOTALES" ✅ APLICADO

**Sección:** Nueva nota tras §181 (antes de "Compatibilidad con Ponytail")

**Texto añadido:**
> **Límite unificado de skills:** El límite de "máximo 2 skills por tarea" (AGENTS.md §134) aplica a la **suma total** de skills de proyecto (`.opencode/skills/`) y skills de Superpowers (plugin MCP). No se pueden cargar 2 de proyecto + 2 de Superpowers = 4; el total combinado no debe exceder 2.

**Justificación:** C21 CONFLICT — resuelve AGENTS.md §134 vs prompt base 5 skills.

---

### F1 — FRONTEND.md: Patrón StatusIndicator.set_loading(bool) ✅ APLICADO

**Sección:** Nueva subsección **7.x Loading en Componentes Compuestos** (tras §7, antes de §8)

**Contrato implementado:**
```python
def set_loading(self, loading: bool):
    if loading:
        # Guardar estado previo para restauración
        self._prev_text = self.label.cget("text")
        self._prev_dot_color = self.dot.cget("text_color")
        self.label.configure(text="Actualizando...")
        self.dot.configure(text_color=COLORS["cyan_primary"])
    else:
        # Restaurar estado previo
        if hasattr(self, '_prev_text'):
            self.label.configure(text=self._prev_text)
        if hasattr(self, '_prev_dot_color'):
            self.dot.configure(text_color=self._prev_dot_color)
```

**Regla obligatoria:** El código que invoca `set_loading(False)` **debe** llamar a `set_status()` inmediatamente después para reflejar éxito, error o advertencia según el resultado.

**Justificación:** C7 AMBIGUOUS — P1 implementó sin patrón documentado; observación requería restauración estado previo + tratamiento éxito/error.

---

### T1 — TESTS.md: Clasificación GUI headless + HEADLESS_MOCK ✅ APLICADO

**Sección:** §4.6 (Clasificación) — nueva entrada entre "GUI" y "Regresión"

**Texto añadido:**
> - GUI headless (mocks): válida para comportamiento observable — callbacks, colas, flags, exclusión mutua, loading. NO válida para fidelidad visual Windows, destrucción real de widgets, ni TclError tras destroy(). Reportar como `HEADLESS_MOCK` en evidencia.
> - Windows: validación específica del sistema operativo (requiere display interactivo, CustomTkinter real).

**Sección §10 (Estados permitidos):** Estado `HEADLESS_MOCK` ya existía (Phase 1/T3).

**Justificación:** C13 AMBIGUOUS, C14 INSTRUCTION_MISSING — no definía cuándo test headless = válido vs requiere manual Windows.

---

### T2 — TESTS.md: Template test widget destruido ✅ APLICADO

**Sección:** Nueva subsección al final de **§6.7** "Template: Test Ausencia Actualización Widget Destruido"

**Template incluye:**
- Captura de `TclError` (línea 93: "no excepción TclError")
- Verificación no actualización widget destruido (`winfo_exists() == False`)
- Verificación liberación estado operación (`_operation_running == False`)
- Nota: requiere infraestructura mock que simule `winfo_exists() == False` / captura `TclError`
- **Nota explícita:** "No declarar P2-T4 completado sin validación en GUI real Windows"

**Justificación:** C14 INSTRUCTION_MISSING — no había template; observación requería TclError, no actualización, liberación estado.

---

### O1 — OPENCODE_BUILD_WORKFLOW.md: Prompt base con límite skills ✅ APLICADO

**Sección:** §13 "Prompt base para una tarea" — tras Paso 0

**Texto añadido:**
> **Límite skills:** Máximo 2 skills TOTALES por tarea (AGENTS.md §134). Seleccionar las 2 más relevantes según el tipo de tarea (ejemplos, no obligatorios):
> - `brainstorming` + `writing-plans` para planificación
> - `test-driven-development` + `verification-before-completion` para implementación TDD
> - `systematic-debugging` + `code-review` para investigación de fallos
> - `planning-with-files` + una skill de dominio para tareas documentales complejas

**Nota:** "ejemplos, no obligatorios" — no impone combinaciones fijas.

**Justificación:** C21 CONFLICT — alinea prompt base con AGENTS.md §134.

---

### R1 — README.md: Reescritura estado real ✅ APLICADO

**Cambios clave:**
- Estado: "validated" (no "completed"); badge "F4-2 Approved" (no "Completed")
- Separación clara: Fases ingeniería (F0-F4-2) vs Actividades documentales (P0, P1, P1-R1) vs P2 (headless con limitaciones) vs Deudas (condicionadas)
- **P0:** "APPROVED WITH OBSERVATIONS" (dictamen real conservado)
- **P2:** "Suite combinada: 94 tests PASS (61 B3 GUI + 33 engine isolated), de los cuales 9 son tests P2 específicos (8 nuevos + 1 existente shutdown_03)"
- P2-T3 = PARTIAL, P2-T4 = NOT_RUN explícitos
- Deudas listadas como "condicionadas a autorización" (no "próximos pasos automáticos")
- Nota final: semántica "completado = validado con evidencia", "condicionado = requiere autorización"

**Justificación:** C29 OBSOLETE + correcciones usuario (P0 dictamen real, P2 conteo clarificado, sin cierre prematuro).

---

### Cambios Factuales/Menores (Phase 1) ✅ APLICADOS

| ID | Documento | Sección | Cambio |
|----|-----------|---------|--------|
| P1 | PROJECT_STATUS.md | Tabla fases | Añadidas filas P0, P1, P1-R1, P2 |
| P2 | PROJECT_STATUS.md | §75 | Estado global actualizado con P0/P1/P1-R1/P2 |
| P3 | PROJECT_STATUS.md | §79 | Próximos pasos = secuencia Phase 4 (DOC-1 → POST-F4-2) |
| F2 | FRONTEND.md | §8 | Añadido "loading" a lista estados visuales |
| F3 | FRONTEND.md | §10 | Referencia TESTS.md §6.7 widget destruido |
| T3 | TESTS.md | §10 | Estado HEADLESS_MOCK en tabla (ya en Phase 1) |
| O2 | OPENCODE_BUILD_WORKFLOW.md | §3-8 | Paso 0: pwf_init si ≥5 tool calls |
| A4 | AGENTS.md | §183-187 | Nota compatibilidad Ponytail + planning-with-files |

---

## 4. Cambios NO Aplicados

| ID | Documento | Estado | Motivo |
|----|-----------|--------|--------|
| **A6** | AGENTS.md | **RECHAZADO** | Usuario: preparar propuesta revisada que verifique comandos/argumentos/procedimientos reales de `planning-with-files`, sin imponer fases fijas, respetando sus 3 archivos operativos |

---

## 5. Verificaciones de Validación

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
warning: LF will be replaced by CRLF (preexistente en test_b3_gui_integration.py, main_window.py, PROJECT_STATUS.md, README.md)
scripts/tests/test_b3_gui_integration.py:1612: trailing whitespace (preexistente P1/P2)
```
**No errores de sintaxis en cambios DOC-1.**

### Archivos Modificados en DOC-1

```
M AGENTS.md
M FRONTEND.md
M TESTS.md
M docs/development/OPENCODE_BUILD_WORKFLOW.md
M README.md
M docs/PROJECT_STATUS.md
```
(6 archivos modificados; 2 preexistentes sin cambios DOC-1: test_b3_gui_integration.py, main_window.py)

---

## 6. Resultados por Cambio

| ID | Estado | Validación |
|----|--------|------------|
| A1 | ✅ APLICADO | Tabla eliminada, referencia breve añadida |
| A2 | ✅ APLICADO | Límite unificado documentado |
| F1 | ✅ APLICADO | Patrón set_loading con restauración + set_status() obligatorio |
| T1 | ✅ APLICADO | HEADLESS_MOCK clasificado, limitaciones explícitas |
| T2 | ✅ APLICADO | Template con TclError, no actualización, liberación, nota NO declarar P2-T4 |
| O1 | ✅ APLICADO | Límite 2 TOTALES + ejemplos (no obligatorios) |
| R1 | ✅ APLICADO | Estado real, sin cierre prematuro, dictamenes exactos |
| A6 | ❌ RECHAZADO | Pendiente propuesta revisada |

---

## 7. Verificaciones Condicionadas (Pendientes)

| ID | Documento | Acción | Estado |
|----|-----------|--------|--------|
| B1 | BASELINE_PLAN.md | Leer y comparar vs F4-2/PROJECT_STATUS/informes | Pendiente |
| B2 | BASELINE_PLAN.md | Corregir si discrepancias | Condicionada a B1 |
| L1 | LEEME_INTEGRACION.md | Evaluar duplicado vs docs especializadas | Pendiente |

---

## 8. Dictamen Final

**APPROVED WITH OBSERVATIONS**

### Logros
- ✅ 6 cambios autorizados aplicados correctamente
- ✅ 7 cambios factuales/menores aplicados
- ✅ 1 cambio rechazado (A6) documentado para propuesta revisada
- ✅ Todas las reglas protegidas preservadas
- ✅ Sin modificaciones a código, tests, config, plugins, skills
- ✅ Sin commits ni operaciones Git destructivas

### Observaciones
1. **A6 rechazada** — requiere propuesta revisada que verifique comandos/argumentos reales de `planning-with-files` (`pwf_init`, `pwf_status`, `pwf_check`, `check-complete.sh`, `set-active-plan`, `session-catchup.py`), sin fases fijas, respetando `task_plan.md`, `findings.md`, `progress.md` como únicos archivos operativos.

2. **Verificaciones condicionadas pendientes** — BASELINE_PLAN.md y LEEME_INTEGRACION.md requieren revisión en fase separada.

3. **Preexistentes no tocados** — test_b3_gui_integration.py (265 líneas P1/P1-R1/P2), main_window.py (41 líneas P1/P1-R1) preservados.

---

## 9. Próximos Pasos Recomendados

1. **Propuesta A6 revisada** — usuario aprueba/rechaza nueva versión
2. **Verificación BASELINE_PLAN.md** (B1/B2) — fase condicionada
3. **Evaluación LEEME_INTEGRACION.md** (L1) — fase condicionada
4. **POST-F4-2 individual** — AUD-05, DTO-10, GUI-REAL-WIN, etc. (cada una condicionada a autorización)

---

**Informe guardado en:** `docs/audits/DOC-1_ACTUALIZACION_DOCUMENTAL_REPORT.md`

**Planificación archivada en:** `.planning/2026-12-05-doc-1/` (ejecutar `set-active-plan.ps1 -Archive 2026-12-05-doc-1 -Yes` tras aprobación)

*Fecha: 2026-12-05 | Actividad: DOC-1 | Dictamen: APPROVED WITH OBSERVATIONS*