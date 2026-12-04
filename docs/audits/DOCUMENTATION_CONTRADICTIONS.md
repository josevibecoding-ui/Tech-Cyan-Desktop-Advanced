# DOCUMENTATION_CONTRADICTIONS.md — Tech Cyan Desktop Advanced

**Fecha:** 2026-12-03  
**Rama:** main  
**HEAD:** 684dfd0  
**Objetivo:** Documentar contradicciones detectadas entre documentos del repositorio

---

## 1. Contradicciones Detectadas

### C-01: TEST-COUNT — Cifras de pruebas contradictorias

| Documento | Afirmación | Cifra |
|---|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` | "Todas las pruebas (310) pasan" | 310 |
| `PROJECT_CLEANUP_REPORT.md` | "Total recolectados (raw): 310" / "Total tests únicos: 279" | 310 / 279 |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` | "Total recolectados (raw): 310" / "Total tests únicos: 279" / "Suite completa: 340/340 PASS" | 310 / 279 / 340 |
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (matriz) | "180 tests PASS" | 180 |
| `QUALITY_AND_TESTING.md` | "10 casos críticos" | N/A |

**Contradicción:** Cuatro cifras distintas (180, 279, 310, 340) sin reconciliación verificable.

**Evidencia disponible:**
- `pytest --collect-only` reporta 329 tests únicos (excluyendo tech_test.py con error)
- 340 tests ejecutados PASS (excluyendo tech_test.py con error preexistente)
- 310 tests recolectados raw (incluye duplicados)
- 279 tests únicos (excluyendo 31 duplicados de test_f4_1_integration_logic.py)

**Resolución propuesta:**
1. Documentar que la cifra canónica es **340 tests ejecutados PASS** (excluyendo tech_test.py con error preexistente)
2. Documentar que **329 tests únicos recolectados** (excluyendo tech_test.py)
3. Documentar que **31 tests son duplicados exactos** entre test_f4_1_gui_integration.py y test_f4_1_integration_logic.py
4. Actualizar PROJECT_STATUS.md con la reconciliación matemática completa

**Acción requerida:** Actualizar PROJECT_STATUS.md y BASELINE_PLAN.md con la reconciliación verificada.

---

### C-02: RA-01 — Cancelación cooperativa incompleta

| Documento | Afirmación |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (matriz) | "Checkpoints en process_pending_ocr (loop por páginas), checkpoints en reindex_collection (tras cada etapa: FTS5, OCR, validación)" |
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (fase 3) | "Checkpoints en clean_derived_data (sección crítica transaccional) - PENDIENTE por complejidad" |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` (dictamen) | "RA-01 (parcial): Checkpoints en process_pending_ocr y reindex_collection. Pendiente en clean_derived_data" |
| `QUALITY_AND_TESTING.md` | No menciona checkpoints específicos |

**Contradicción:** Se afirma que RA-01 está "parcialmente completado" pero no se especifica claramente qué operaciones tienen checkpoints y cuáles no. La documentación no distingue entre:
- Cancelación ANTES de sección crítica
- Cancelación DURANTE sección crítica (no implementada)
- Cancelación DESPUÉS de sección crítica

**Resolución propuesta:**
1. Documentar explícitamente: checkpoints implementados en `process_pending_ocr` (loop páginas) y `reindex_collection` (3 etapas)
2. Documentar explícitamente: NO hay checkpoints DURANTE la sección crítica transaccional de `clean_derived_data` (por seguridad BD)
3. Documentar que la cancelación ANTES y DESPUÉS de la sección crítica SÍ está implementada
4. No declarar RA-01 como "completo" hasta que se documente claramente el alcance

**Acción requerida:** Actualizar PROJECT_STATUS.md y F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md con clarificación explícita.

---

### C-03: A4 — Fuente única collection_root

| Documento | Afirmación |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (fase 2) | "Política única documentada en _detect_collection_root() docstring: SettingsService > meta > env (constructor solo para instancias aisladas)" |
| `document_engine_adapter.py` (_detect_collection_root docstring) | "1. Parámetro constructor (tests) 2. SettingsService (fuente persistente canónica) 3. Migración histórica repo.meta 4. Variable TCDA_COLLECTION_SOURCE (fallback)" |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` | "Política única documentada... migración idempotente... precedencia eliminada" |
| `PROJECT_CLEANUP_REPORT.md` (matriz) | "Eliminada precedencia ambigua: SettingsService > meta > env" |

**Contradicción aparente:** Se afirma "precedencia eliminada" pero el código implementa una precedencia de 4 niveles. No es que no haya precedencia, sino que está **documentada y es intencional**.

**Resolución:** Clarificar que "precedencia eliminada" significa "precedencia ambigua eliminada y reemplazada por política única documentada de 4 niveles con SettingsService como fuente canónica persistente".

**Acción requerida:** Actualizar PROJECT_STATUS.md y PROJECT_CLEANUP_REPORT.md para clarificar terminología.

---

### C-04: E2E — Nivel de integración verificada

| Documento | Afirmación |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (fase 5) | "18 tests E2E PASS - flujos A-F completos, aislamiento verificado" |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` | "18 tests E2E PASS - flujos A-F completos, aislamiento verificado" |
| `test_6c_e2e_integration.py` | Tests usan Adapter real + SQLite temporal + MockProvider |

**Contradicción:** Se etiqueta como "E2E" pero los tests usan MockProvider (no proveedor API real) y no prueban la GUI real (CustomTkinter). Es E2E a nivel Adapter+BD, no E2E completo con GUI real.

**Resolución:** Renombrar a "E2E_ADAPTER_BD" o "INTEGRACION_ADAPTER_BD" y documentar explícitamente:
- Qué se prueba: Adapter real + SQLite temporal + MockProvider
- Qué NO se prueba: GUI real (CustomTkinter), proveedor API real, credenciales reales
- Nivel de integración: Adapter + BD, no GUI completa

**Acción requerida:** Renombrar test file y actualizar documentación.

---

### C-05: A8 — Backend keyring verificado

| Documento | Afirmación |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (matriz) | "Backend keyring, fallback, revocación, aislamiento" = PASS |
| `test_6c_d1_a7_a8.py` | Tests verifican keyring backend, fallback env, revocación, aislamiento |
| `QUALITY_AND_TESTING.md` | No especifica verificación backend Windows real |

**Contradicción:** Los tests usan `CredentialService` que internamente usa `keyring`, pero no se verifica que el backend Windows Credential Manager real funcione (los tests pueden usar mocks o el backend por defecto de keyring que puede no ser Windows Credential Manager).

**Resolución:** Documentar que:
- Tests verifican la API de CredentialService (set/get/delete)
- NO se ha verificado el backend Windows Credential Manager real
- El fallback a variables de entorno SÍ está verificado

**Acción requerida:** Actualizar documentación para distinguir verificación API vs backend real.

---

### C-06: Estado F4-1 — COMPLETED vs COMPLETED_WITH_CONDITIONS

| Documento | Dictamen |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` | `COMPLETED_WITH_CONDITIONS` |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` | `RECONCILIATION_COMPLETED` |
| `PROJECT_CLEANUP_REPORT.md` | No especifica dictamen F4-1 |

**Contradicción:** Un documento dice `COMPLETED_WITH_CONDITIONS` (condiciones pendientes: RA-01 parcial, tests deterministas pendientes, suite duplicada) y otro dice `RECONCILIATION_COMPLETED` (sin condiciones).

**Resolución:** El dictamen correcto es `COMPLETED_WITH_CONDITIONS` para F4-1. La reconciliación del repo está `COMPLETED` pero F4-1 tiene condiciones pendientes documentadas.

**Acción requerida:** Unificar terminología en PROJECT_STATUS.md y reportes.

---

### C-07: A9 — Autorización API en CLI

| Documento | Afirmación |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (fase 1) | "CLI: Flag explícita --api-authorized añadida (separada de --yes)" |
| `cli.py` (código) | Flag `--api-authorized` implementada, `--yes` ya no autoriza API |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` | "Flag --api-authorized añadida, fix get_ai_provider → get_config().ai_provider" |

**Contradicción aparente:** El informe dice "fix get_ai_provider → get_config().ai_provider" pero el código original tenía `get_ai_provider()` que no existía. El fix fue cambiar a `get_config().ai_provider`.

**Resolución:** Documentar que el bug era que `get_ai_provider()` no existía y se corrigió a `get_config().ai_provider`.

**Acción requerida:** Clarificar en documentación técnica.

---

### C-08: D1 — Contratos DTO (11 métodos)

| Documento | Afirmación |
|---|---|
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` (matriz) | "11 métodos públicos verificados" |
| `test_6c_verification.py` | Lista 11 métodos + close = 12 |
| `document_engine_adapter.py` | 12 métodos públicos (11 + close) |

**Contradicción:** El informe dice "11 métodos" pero enumera 11 + close = 12 métodos públicos. El contrato D1 especifica 12 métodos contractuales.

**Resolución:** El Adapter tiene 12 métodos públicos (11 contractuales + close). El informe debe decir "12 métodos públicos (11 contractuales + close)".

**Acción requerida:** Corregir en PROJECT_STATUS.md y reportes.

---

### C-09: Duplicados exactos en inventario

| Documento | Problema |
|---|---|
| `DOCUMENTATION_INVENTORY.md` | Múltiples entradas duplicadas (IDs 33-89 repiten entradas de F4-1) |
| `docs/audits/` | Múltiples archivos con nombres muy similares (F4_1_BLOCK_6C_FINAL_CLOSURE_REPORT.md aparece 3 veces con diferentes IDs) |

**Contradicción:** El inventario tiene entradas duplicadas masivas (IDs 33-89 son repeticiones).

**Resolución:** El inventario fue generado con un bug que repitió entradas. Debe regenerarse.

---

## 2. Resumen de Contradicciones

| ID | Tema | Severidad | Estado |
|---|---|---|---|
| C-01 | TEST-COUNT (4 cifras) | ALTA | Pendiente resolución |
| C-02 | RA-01 alcance | MEDIA | Documentado parcialmente |
| C-03 | A4 terminología | BAJA | Clarificación necesaria |
| C-04 | E2E nivel | MEDIA | Renombrar/clarificar |
| C-05 | A8 backend real | MEDIA | Documentar limitación |
| C-06 | Estado F4-1 | ALTA | Unificar terminología |
| C-07 | A9 bug fix | BAJA | Documentar |
| C-08 | D1 conteo métodos | BAJA | Corregir |
| C-09 | Inventario duplicado | ALTA | Regenerar inventario |

---

## 3. Resolución Propuesta por Prioridad

1. **Regenerar DOCUMENTATION_INVENTORY.md** sin duplicados
2. **Actualizar PROJECT_STATUS.md** con:
   - Reconciliación TEST-COUNT (340 PASS, 329 únicos, 31 duplicados)
   - Dictamen F4-1: COMPLETED_WITH_CONDITIONS
   - RA-01 alcance explícito
   - E2E renombrado a INTEGRACION_ADAPTER_BD
   - D1: 12 métodos (11 contractuales + close)
3. **Actualizar PROJECT_STATUS.md, BASELINE_PLAN.md, QUALITY_AND_TESTING.md**
3. **Regenerar DOCUMENTATION_INVENTORY.md** limpio
4. **Crear DOCUMENTATION_REORGANIZATION_LOG.md** con movimientos
5. **Generar DOCUMENTATION_FINAL_AUDIT.md**

---

*Generado: 2026-12-03 | HEAD: 684dfd0*