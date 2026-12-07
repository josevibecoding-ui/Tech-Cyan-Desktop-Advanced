# P3 — Registro Persistente de Operaciones Documentales Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Integrar un registro de actividad persistente para operaciones documentales (escaneo, OCR, validación, limpieza, etc.) aprovechando la capa P2 ya implementada. El registro usará la tabla `operation_history` existente, añadiendo estados de ciclo de vida (PENDING/RUNNING) y puntos de instrumentación en la capa de aplicación. Entregable: `docs/audits/P3_REGISTRO_OPERACIONES_HISTORIAL_REPORT.md`.

**Architecture:** Extender `operation_history` table con columna `status` que incluya valores PENDING y RUNNING (además COMPLETED/FAILED que ya tenía). Modificar `start_operation()` para establecer status='running' y `finish_operation()` para transitar a completed/failed. Añadir método `mark_operation_running()` y `mark_operation_completed/failed()`. Integración mediante llamadas explícitas en DocumentEngineAdapter puntos de entrada, sin cambiar firma pública de los métodos principales. Reutilizar validación de `create_if_missing` y migración idempotente P2.

**Tech Stack:** Python 3.11+, SQLite 3 (WAL mode), pytest, stdlib only (no new deps). Reutiliza: `Repository` P2, `SettingsService` P2, `HistoryService` P2, `DocumentEngineAdapter`.

**Spec:** P3 specification provided in conversation (operations life cycle, critical cleanup case, logs levels, tests).

**Global Constraints**
- No modificar comportamiento de operaciones documentales salvo añadir registro (sin cambios visibles).
- No utilizar colecciones reales.
- No ejecutar limpiezas reales.
- No modificar PDFs.
- No introducir dependencias.
- No realizar commits.
- Migración compatible, no borrar datos, no recrear BD, usar `create_if_missing=True` patrón.

**Review Focus**
| Input / Failure Mode | Expected Behavior | Test Task |
|----------------------|-------------------|-----------|
| Estado RUNNING persistente tras cierre inesperado | Opera identificada como RUNNING (sin finished_at) al reabrir | Task 5 |
| Duplicados por reintento fallido | PK operation_id evita inserts duplicados; `mark_operation_running` verifica estado actual | Task 3 |
| `clean_derived_data()` sin persistencia previa | Operación registrada RUNNING antes de limpieza; resultado final registrado aunque datos se pierdan | Task 4 |
| Parámetros sensibles en logs | No hay secrets/tokens en SQLite; solo resumen y metadata | Task 6 |

---

## File Structure

| File | Responsibility |
|------|----------------|
| `vendor/document_engine/src/documental/database.py` | Añadir columna `status` en `_create_tables()` (valor default 'running'), método `set_operation_status()`, `get_operation_status()`, `get_orphan_operations()` |
| `src/tech_cyan/settings_service.py` | +3 métodos: `mark_operation_running()`, `mark_operation_completed()`, `mark_operation_failed()` |
| `src/tech_cyan/history_service.py` | +3 métodos API pública que delegan a SettingsService |
| `src/tech_cyan/ui/main_window.py` | +llamadas a `history_service.mark_operation_*()` en puntos de entrada GUI (opcional, por ahora solo services) |
| `scripts/tests/test_history_p3.py` | **NUEVO** — 12+ tests categorías |

---

## Task List (Todo)

### Task 1: BD - Añadir columna `status` a `operation_history` ✅
- **Files:** Modify `vendor/document_engine/src/documental/database.py` (`_create_tables()`)
- **Test:** `TestSchema::test_status_column_default` — **PASSED** (columna ya existía en P1)

### Task 2: Repository - Métodos de estado ✅
- **Files:** Modify `vendor/document_engine/src/documental/database.py` (+2 métodos)
- **Test:** `TestRepository::test_operation_status` — **PASSED**

### Task 3: SettingsService - Marcadores de estado ✅
- **Files:** Modify `src/tech_cyan/settings_service.py` (+3 métodos)
- **Test:** `TestSettingsService::test_operation_markers` — **PASSED**

### Task 4: HistoryService - API pública de marcadores ✅
- **Files:** Modify `src/tech_cyan/history_service.py` (+3 métodos + get_operation_status)
- **Test:** `TestHistoryService::test_operation_markers_api` — **PASSED**

### Task 5: Caso crítico - Limpieza de datos derivados ✅
- **Files:** Modify `src/tech_cyan/settings_service.py` (instrumentación wrapper)
- **Test:** `TestCritical::test_clean_derived_data_lifecycle` — **PASSED**

### Task 6: Recuperación - Operaciones huérfanas ✅
- **Files:** Modify `vendor/document_engine/src/documental/database.py` (+1 método `get_orphan_operations()`)
- **Test:** `TestRecovery::test_recover_orphan_operations` — **PASSED**

### Task 7: Tests completos + Informe final ✅
- **Files:** Create `scripts/tests/test_history_p3.py` + `docs/audits/P3_REGISTRO_OPERACIONES_HISTORIAL_REPORT.md`
- **Test:** 7 tests P3 + informe — **PASSED** (51 tests totales historial PASS)

---

## Execution Order

```
Task 1 (Schema/BD) → Task 2 (Repo) → Task 3 (Settings) → Task 4 (HistoryService)
                                                              ↓
Task 5 (Critical: cleanup) ← Task 6 (Recovery: orphan ops) ← Task 7 (Full Tests)
                                                              ↓
Task 8 (Report)
```

---

## Recommendation

**Native execution** (single session). Reason: tasks are linearly ordered through shared interfaces (Repository → SettingsService → HistoryService), and Approach A (extend operation_history) minimizes risk of breaking P1. 7 tasks, well-scoped, low conflict risk.