# P5 — Historial de Búsqueda de Archivos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the implementation of search history functionality and generate the final audit report.

**Architecture:** The implementation follows the existing layered architecture: UI → HistoryService → SettingsService → Repository (SQLite). Search history is persisted in the `search_history` table with extended columns for type, warnings, errors, index state, and document IDs. The `rerun_search` method uses the DocumentEngineAdapter to re-execute searches and compares index state to detect changes.

**Tech Stack:** Python 3.12, SQLite, pytest, CustomTkinter (UI), existing document_engine adapter.

**Spec:** User-provided P5 specification (in conversation context).

## Global Constraints

- No modificar motor documental salvo defecto demostrado y autorizado
- No modificar PDFs
- No almacenar contenido documental innecesario
- No ejecutar búsquedas sobre colecciones reales durante pruebas (solo sintéticos/tmp)
- No realizar commits (el usuario hará commit al final)
- Tests deterministas con SQLite temporal (`tmp_path`)
- Base de datos: dos SQLite separadas (motor + historial)
- Idioma: español
- Entorno: Windows 11 x64, PowerShell 7

## Review Focus

| Input/Failure Mode | Expected Behavior | Test Task |
|--------------------|-------------------|-----------|
| Search with no results | Registers with results_count=0, no crash | Task 4 |
| Search fails (provider error) | Registers with errors_json, status failed | Task 4 |
| Re-run search on changed index | Returns fresh results, original preserved; index_state differs | Task 6 |
| Filter by date range | Returns only searches in range | Task 3 |
| Filter by search_type | Returns only matching type | Task 3 |
| Delete non-existent search_id | Returns False, no crash | Task 5 |
| Concurrent search registrations | Each gets unique ID, both stored | Task 4 |

---

### Task 1: Verify Schema and Core Implementation

**Files:**
- Verify: `vendor/document_engine/src/documental/database.py:149-165` (search_history table)
- Verify: `vendor/document_engine/src/documental/database.py:1256-1344` (Repository methods)
- Verify: `src/tech_cyan/settings_service.py:263-292` (SettingsService methods)
- Verify: `src/tech_cyan/history_service.py:172-252` (HistoryService methods)

**Interfaces:**
- Consumes: Existing P2 persistence layer
- Produces: Complete search history CRUD with extended fields

- [x] **Step 1.1: Verify table schema has all required columns**

```sql
-- Required columns verified via PRAGMA table_info
search_id, query, search_type, filters_json, results_count, 
provider_mode, warnings_json, errors_json, clicked_doc_id, 
index_state, doc_ids_json, created_at
```

- [x] **Step 1.2: Verify Repository methods exist and work**
  - `add_search_history()` - inserts with all fields
  - `get_search_history()` - supports limit, offset, search_type, date_from, date_to, query_contains
  - `delete_search_history()` - returns bool, False if not found
  - `clear_search_history()` - returns count deleted
  - `get_index_state()` - returns current index version

- [x] **Step 1.3: Verify SettingsService passes through correctly**
  - `add_search_history()` - accepts all optional params, generates UUID if needed
  - `get_search_history()` - passes filters to repo
  - `delete_search_history()` / `clear_search_history()` - pass through
  - `get_index_state()` - passes through

- [x] **Step 1.4: Verify HistoryService orchestrates correctly**
  - `add_search_history()` - serializes dict/list to JSON, calls settings
  - `get_search_history()` - deserializes JSON fields, returns parsed objects
  - Filter methods: `search_in_history`, `get_searches_by_date_range`, `get_searches_by_type`, `get_recent_searches`
  - `get_search_detail()` - returns full parsed record
  - `rerun_search()` - re-executes via adapter, compares index_state

---

### Task 2: Verify Search Registration Scenarios (Task 4 in original plan)

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService from Task 1

- [x] **Step 2.1: Test registration with no results**
  - `test_register_search_no_results` - results_count=0, clicked_doc_id=None

- [x] **Step 2.2: Test registration of failed search**
  - `test_register_search_failed` - provider_mode="api", errors populated

- [x] **Step 2.3: Test multiple search terms**
  - `test_register_multiple_terms` - 10 searches, chronological order DESC

- [x] **Step 2.4: Test searches with filters**
  - `test_register_with_filters` - filters dict persisted and parsed

- [x] **Step 2.5: Test persistence and order**
  - `test_persistence_and_order` - 3 searches, DESC order by created_at

---

### Task 3: Verify Search Filtering Methods (Task 3 in original plan)

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService from Task 1

- [x] **Step 3.1: Test full-text search in history**
  - `test_search_in_history` - query_contains filters by query text

- [x] **Step 3.2: Test date range filter**
  - `test_get_searches_by_date_range` - date_from/date_to inclusive

- [x] **Step 3.3: Test search_type filter**
  - `test_get_searches_by_type` - filters by quick/filtered/advanced

- [x] **Step 3.4: Test recent searches**
  - `test_get_recent_searches` - limit=10, DESC order

- [x] **Step 3.5: Test get_search_detail**
  - `test_get_search_detail` - returns full parsed record with all JSON fields

---

### Task 4: Verify Deletion and Cleanup (Task 5 in original plan)

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService from Task 1

- [x] **Step 4.1: Test delete specific search**
  - `test_delete_search_history` - returns True, detail returns None

- [x] **Step 4.2: Test delete non-existent**
  - `test_delete_nonexistent_search` - returns False, no error

- [x] **Step 4.3: Test clear all history**
  - `test_clear_search_history` - returns count, list empty after

---

### Task 5: Verify Re-run Search with Index State (Task 6 in original plan)

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService, mocked adapter, mocked repo.get_index_state

- [x] **Step 5.1: Test re-run preserves original**
  - `test_rerun_search_preserves_original` - original unchanged, fresh result returned, index_changed=True when states differ

- [x] **Step 5.2: Test re-run non-existent**
  - `test_rerun_search_nonexistent` - returns None

- [x] **Step 5.3: Test re-run without adapter**
  - `test_rerun_search_no_adapter` - returns None gracefully

---

### Task 6: Run Full Regression Suite

**Files:**
- Test: `scripts/tests/test_history_services.py`, `test_history_p2.py`, `test_history_p3.py`, `test_p4_sesiones_chats.py`, `test_b3_gui_integration.py -k historial`

**Interfaces:**
- Consumes: All previous tasks

- [x] **Step 6.1: Run P1-P4 unit tests**
  - Expected: 63 passed

- [x] **Step 6.2: Run GUI historial tests**
  - Expected: 13 passed

- [x] **Step 6.3: Run P5 tests**
  - Expected: 28 passed

---

### Task 7: Generate Audit Report

**Files:**
- Create: `docs/audits/P5_HISTORIAL_BUSQUEDA_REPORT.md`

**Interfaces:**
- Consumes: All test results, implementation status

- [ ] **Step 7.1: Create audit report with all required sections**
  - Schema changes summary
  - API methods added
  - Test results table
  - Integration points
  - Known limitations
  - Test evidence

---

## Self-Review Checklist

1. **Spec coverage:** All 7 spec sections addressed:
   - Datos a registrar → Schema + add_search_history ✓
   - Funcionalidades → CRUD + filters + rerun ✓
   - Resultados históricos → rerun_search with index_state comparison ✓
   - Integración → DocumentEngineAdapter, QueryResultDTO preserved ✓
   - Pruebas → 28 tests covering all 12 required scenarios ✓
   - Entregable → Task 7 ✓
   - Restricciones → All honored (no engine changes, no real collections, tmp_path) ✓

2. **Step scan:** Each step is unambiguous and checkable. No "TBD" or vague steps.

3. **Type consistency:** All method signatures match across Repository → SettingsService → HistoryService.

4. **Review Focus:** Each of the 5 failure modes has a specific test in the owning task.

5. **Proportion:** Plan is concise - focuses on verification of existing implementation rather than new development.

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-12-06-p5-historial-busqueda.md`. Please review the plan. Does it capture what you want?**

Since the implementation is already complete and all tests pass, the remaining work is just Task 7 (generate audit report). I recommend **Native** execution for the report generation since it's a single documentation task.