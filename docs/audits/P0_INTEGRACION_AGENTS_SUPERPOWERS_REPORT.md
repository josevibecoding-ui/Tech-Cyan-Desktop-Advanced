# P0 — Integración documental de AGENTS.md con FRONTEND.md, BACKEND.md, TESTS.md y Superpowers

## 1. Resumen ejecutivo

**Objetivo:** Integrar en `AGENTS.md` las referencias a la documentación especializada (`FRONTEND.md`, `BACKEND.md`, `TESTS.md`) y regular el uso de skills de Superpowers, corrigiendo la referencia a ADRs y preservando todas las reglas protegidas.

**Alcance:** Modificación quirúrgica de `AGENTS.md` únicamente. Sin cambios en código productivo, tests ni documentos especializados.

**Dictamen: APPROVED** — Integración completa y validada.

---

## 2. Inventario inicial

| Archivo | Ruta verificada | Estado Git | Responsabilidad actual |
|---|---|---|---|
| AGENTS.md | `AGENTS.md` | Modified | Reglas generales, decisiones, flujo |
| FRONTEND.md | `FRONTEND.md` | Untracked | CustomTkinter, vistas, workers UI |
| BACKEND.md | `BACKEND.md` | Untracked | Servicios, adapter, contratos |
| TESTS.md | `TESTS.md` | Untracked | Estrategia de pruebas |
| QUALITY_AND_TESTING.md | `docs/development/QUALITY_AND_TESTING.md` | Untracked | Métricas, 10 casos críticos |
| OPENCODE_BUILD_WORKFLOW.md | `docs/development/OPENCODE_BUILD_WORKFLOW.md` | Untracked | Protocolo agente build |
| ADRs | `docs/decisions/ADR-001..006` | Untracked | Decisiones arquitectónicas |

---

## 3. Análisis documental

### Solapamientos y contradicciones detectadas

| # | Problema | Resolución |
|---|---|---|
| 1 | Ruta ADR incorrecta: `docs/adr/` vs `docs/decisions/` | Corregido en AGENTS.md línea 131 |
| 2 | Skills listadas vs Superpowers reales: 7 skills project-specific no coinciden con skills disponibles | Nueva sección "Integración de Superpowers" regula uso real |
| 3 | Testing en 3 fuentes (AGENTS.md §105-115, TESTS.md, QUALITY_AND_TESTING.md) | Referencia explícita a TESTS.md; QUALITY_AND_TESTING.md bajo "Detalles bajo demanda" |
| 4 | Jerarquía ambigua: FRONTEND.md/BACKEND.md dicen "Consultar TESTS.md" | Establecida precedencia: AGENTS.md > docs especializados |
| 5 | Superpowers no regulado | Nueva sección con 11 reglas específicas |

### Delimitación de responsabilidades

| Documento | Ámbito | Regla clave |
|---|---|---|
| AGENTS.md | Reglas generales, decisiones, flujo, seguridad, autorizaciones | Prevalece sobre especializados |
| FRONTEND.md | CustomTkinter, vistas, componentes, estados visuales, workers UI | Obligatorio para trabajo en UI |
| BACKEND.md | Servicios, adapter, contratos, persistencia, integraciones | Obligatorio para backend |
| TESTS.md | Estrategia, aislamiento, fixtures, evidencia, clasificación | Obligatorio para pruebas |

---

## 4. Superpowers

**Estado de instalación:** Plugin disponible (skills vía `npx skills` / OpenCode MCP)

**Skills realmente disponibles (ejemplos):**
- `brainstorming` — exploración de alternativas
- `writing-plans` — planificación de tareas amplias
- `test-driven-development` — TDD para cambios de comportamiento
- `systematic-debugging` — investigación de fallos
- `verification-before-completion` — verificación antes de declarar completado
- `code-review` — revisión de cambios
- `using-superpowers` — protocolo de uso
- `find-skills` — descubrimiento de skills

**Skills utilizadas en esta tarea:** `using-superpowers` (protocolo), `find-skills` (verificación disponibilidad) — **2 skills**, dentro del límite.

**No se inventaron ni simularon skills no disponibles.**

---

## 5. Cambios realizados

| Archivo | Sección | Descripción | Justificación |
|---|---|---|---|
| AGENTS.md | Línea 131 (ADRs) | `docs/adr/` → `docs/decisions/` | Ruta real de ADRs en repo |
| AGENTS.md | Nueva §148-163 | "Documentación especializada" | Referencia obligatoria a FRONTEND.md, BACKEND.md, TESTS.md; jerarquía; no duplicar; no asumir implementación |
| AGENTS.md | Nueva §164-181 | "Integración de Superpowers" | 11 reglas: verificar disponibilidad, máx 2/tarea, no repetir, TDD, debugging, planning, review, límites, registro, no inventar |

---

## 6. Preservación de reglas protegidas

| Regla protegida | Confirmación |
|---|---|
| Las cinco decisiones confirmadas | ✅ Presentes (línea 6-8) |
| Las cuatro fronteras | ✅ Presentes (línea 17-23) |
| El flujo de trabajo de 5 pasos | ✅ Presentes (línea 10-15) |
| La regla "no re-preguntar decisiones confirmadas" | ✅ Presentes (línea 11, 121) |
| La regla "reporta solo pruebas realmente ejecutadas" | ✅ Presentes (línea 15, 122) |
| Idioma español y Windows 11 x64 + PowerShell 7 | ✅ Presentes (línea 3, 25, 123) |
| `## Prevención de artefactos innecesarios` | ✅ Presentes (línea 73) |
| `## Evitar alucinaciones` | ✅ Presentes (línea 60) |

---

## 7. Validaciones

| ID | Comando / Procedimiento | Resultado observado | Estado |
|---|---|---|---|
| V1 | `git diff --check` | Solo warnings de CRLF en archivos ajenos (test_b3, main_window) | PASS |
| V2 | `git diff -- AGENTS.md` | Diff limpio: 1 corrección + 2 secciones nuevas (41 líneas netas) | PASS |
| V3 | Verificación reglas protegidas (Select-String) | 16 coincidencias — todas las reglas presentes | PASS |
| V4 | Verificación secciones nuevas | "Documentación especializada" (148), "Integración de Superpowers" (164) | PASS |
| V5 | Referencias a rutas reales | `docs/decisions/` existe; FRONTEND/BACKEND/TESTS.md existen | PASS |
| V6 | `git status --short` | Solo AGENTS.md modificado (otros cambios preexistentes P1/P1-R1) | PASS |

---

## 8. Archivos modificados

**Propios (esta tarea):**
- `AGENTS.md` — 2 ediciones quirúrgicas (1 corrección + 2 secciones nuevas)

**Preexistentes (P1/P1-R1, no tocados):**
- `scripts/tests/test_b3_gui_integration.py` — Tests B3-MAINT-08/09/10 + mock
- `src/tech_cyan/ui/main_window.py` — Botón refresh engine status

**Documentación generada en P1/P1-R1 (untracked):**
- `docs/informes/P1_VALIDACION_DOCUMENTACION_FRONTEND_BACKEND_TESTS.md`
- `docs/informes/P1_R1_AUDITORIA_CORRECTIVA.md`

---

## 9. Hallazgos y deuda

| Hallazgo | Estado | Comentario |
|---|---|---|
| Skills project-specific en tabla AGENTS.md (§135-143) no coinciden con Superpowers reales | DOCUMENTADO | Tabla preservada (skills internos del proyecto); nueva sección Superpowers regula skills externas |
| `QUALITY_AND_TESTING.md` referenciado en "Detalles bajo demanda" pero no en flujo principal | INTENCIONAL | Evita duplicidad con TESTS.md |
| `docs/adr/` no existe; ADRs en `docs/decisions/` | CORREGIDO | Referencia actualizada |
| FRONTEND.md, BACKEND.md, TESTS.md untracked | CONOCIDO | Documentación especializada no versionada; decisión del proyecto |

---

## 10. Dictamen final

**APPROVED**

La integración es completa y validada:

- ✅ AGENTS.md conserva todas las 8 reglas protegidas
- ✅ 3 documentos especializados referenciados correctamente con rutas reales
- ✅ Responsabilidades delimitadas (UI → FRONTEND, backend → BACKEND, tests → TESTS)
- ✅ Jerarquía clara: AGENTS.md > especializados; contradicciones → detener y decidir
- ✅ Superpowers regulado: 11 reglas operativas, máx 2 skills/tarea, sin inventar capacidades
- ✅ Sin duplicidades nuevas (reglas especializadas no copiadas a AGENTS.md)
- ✅ Sin modificaciones fuera del alcance (solo AGENTS.md)
- ✅ Diff pequeño y revisable (41 líneas netas)
- ✅ Informe guardado en `docs/audits/`
- ✅ Validaciones V1-V6 todas PASS

---

## 11. Confirmación expresa

**No se modificó:**
- Código productivo (`src/tech_cyan/ui/main_window.py` — cambios P1 preservados)
- Tests existentes (`scripts/tests/test_b3_gui_integration.py` — cambios P1-R1 preservados)
- Documentos especializados (`FRONTEND.md`, `BACKEND.md`, `TESTS.md` — sin tocar)
- ADRs ni otros documentos canónicos
- Dependencias, configuraciones, plugins, credenciales
- No operaciones Git destructivas ni commits

---

## 12. Ruta del informe

`docs/audits/P0_INTEGRACION_AGENTS_SUPERPOWERS_REPORT.md`