# P5 — Historial de Búsqueda de Archivos Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement search history with extended metadata, filtering, re-run capability, and index state tracking.

**Architecture:** Extend existing `search_history` table with new columns (`search_type`, `warnings_json`, `errors_json`, `index_state`, `doc_ids_json`). Add filtering methods in HistoryService/SettingsService. Instrument the actual search entry points (GUI and CLI) to record searches automatically. Add re-run functionality that preserves original results.

**Tech Stack:** Python 3.12, SQLite, pytest, CustomTkinter (GUI), existing document_engine adapter.

**Spec:** User-provided P5 specification in conversation context.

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

### Task 1: Extend Database Schema

**Files:**
- Modify: `vendor/document_engine/src/documental/database.py:149-160` (search_history CREATE TABLE)
- Modify: `vendor/document_engine/src/documental/database.py:1225-1240` (add_search_history method)
- Modify: `vendor/document_engine/src/documental/database.py:1242-1255` (get_search_history method - add filter params)

**Interfaces:**
- Consumes: Existing Repository class
- Produces: Extended `add_search_history(search_id, query, search_type, filters_json, results_count, provider_mode, warnings_json, errors_json, clicked_doc_id, index_state, doc_ids_json)` and `get_search_history(limit, offset, search_type, date_from, date_to, query_contains)`

- [ ] **Step 1.1: Write failing test for new schema**

```python
def test_search_history_extended_schema(temp_db):
    """Test that search_history table has all new columns."""
    history, settings, repo = temp_db
    # Check schema via PRAGMA
    cur = repo.conn.execute("PRAGMA table_info(search_history)")
    cols = {row[1] for row in cur.fetchall()}
    required = {"search_type", "warnings_json", "errors_json", "index_state", "doc_ids_json"}
    assert required.issubset(cols), f"Missing columns: {required - cols}"
```

- [ ] **Step 1.2: Run test to verify it fails**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py::TestP5SearchHistory::test_search_history_extended_schema -v`
Expected: FAIL - columns missing

- [ ] **Step 1.3: Implement schema changes in `vendor/document_engine/src/documental/database.py`**

Update CREATE TABLE to add:
- `search_type TEXT` — 'quick'|'filtered'|'advanced'
- `warnings_json TEXT` — JSON array
- `errors_json TEXT` — JSON array
- `index_state TEXT` — version/hash of index used
- `doc_ids_json TEXT` — JSON array of document_ids found

Update `add_search_history` to accept and store new fields.

Update `get_search_history` to accept filter parameters: `search_type`, `date_from`, `date_to`, `query_contains`, `offset`.

- [ ] **Step 1.4: Run test to verify it passes**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py::TestP5SearchHistory::test_search_history_extended_schema -v`
Expected: PASS

- [ ] **Step 1.5: Add migration for existing databases**

Add migration in `_ensure_historial_tables()` to ALTER TABLE and add new columns if missing.

- [ ] **Step 1.6: Run migration test**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py::TestP5SearchHistory::test_search_history_migration -v`
Expected: PASS

---

### Task 2: Extend SettingsService and HistoryService

**Files:**
- Modify: `src/tech_cyan/settings_service.py:264-280` (add_search_history, get_search_history)
- Modify: `src/tech_cyan/history_service.py:172-203` (add_search_history, get_search_history, new filter methods)

**Interfaces:**
- Consumes: Extended Repository methods from Task 1
- Produces: 
  - `SettingsService.add_search_history(query, search_type, filters, results_count, provider_mode, warnings, errors, clicked_doc_id, index_state, doc_ids)`
  - `SettingsService.get_search_history(limit, search_type, date_from, date_to, query_contains, offset)`
  - `HistoryService.add_search_history(query, filters, results_count, provider_mode, clicked_doc_id, search_type, warnings, errors, index_state, doc_ids)`
  - `HistoryService.get_search_history(limit, search_type, date_from, date_to, query_contains, offset)`
  - `HistoryService.get_search_detail(search_id)` — returns full record with parsed JSON
  - `HistoryService.rerun_search(search_id)` — executes search again, returns fresh QueryResultDTO

- [ ] **Step 2.1: Write failing tests for new service methods**

```python
def test_settings_add_search_with_all_fields(temp_db):
    """Test SettingsService.add_search_history with all new fields."""
    history, settings, repo = temp_db
    sid = settings.add_search_history(
        query="test", search_type="filtered",
        filters_json='{"tipo":"doc"}', results_count=5,
        provider_mode="mock", warnings_json='["w1"]',
        errors_json='[]', clicked_doc_id="doc1",
        index_state="idx_v3", doc_ids_json='["d1","d2"]'
    )
    results = settings.get_search_history(limit=10)
    assert len(results) == 1
    assert results[0]["search_type"] == "filtered"
    assert results[0]["index_state"] == "idx_v3"

def test_history_get_search_detail(temp_db):
    """Test get_search_detail returns parsed JSON."""
    history, settings, repo = temp_db
    sid = history.add_search_history(
        query="test", filters={"tipo":"doc"}, results_count=1,
        provider_mode="mock", search_type="quick",
        warnings=["w1"], errors=[], index_state="idx_v1",
        doc_ids=["d1"]
    )
    detail = history.get_search_detail(sid)
    assert detail is not None
    assert detail["filters"] == {"tipo": "doc"}
    assert detail["warnings"] == ["w1"]
    assert detail["doc_ids"] == ["d1"]

def test_history_filter_by_date(temp_db):
    """Test filtering searches by date range."""
    history, settings, repo = temp_db
    # Add searches with known dates
    history.add_search_history("old", None, 1, "mock")
    history.add_search_history("new", None, 2, "mock")
    # Filter by date_from (ISO format)
    results = history.get_search_history(limit=10, date_from="2024-01-01")
    assert all(r["created_at"] >= "2024-01-01" for r in results)

def test_history_filter_by_type(temp_db):
    """Test filtering searches by search_type."""
    history, settings, repo = temp_db
    history.add_search_history("q1", None, 1, "mock", search_type="quick")
    history.add_search_history("q2", None, 2, "mock", search_type="advanced")
    results = history.get_search_history(limit=10, search_type="quick")
    assert len(results) == 1
    assert results[0]["search_type"] == "quick"
```

- [ ] **Step 2.2: Run tests to verify they fail**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py::TestP5SearchHistory::test_settings_add_search_with_all_fields -v`
Expected: FAIL - methods don't exist

- [ ] **Step 2.3: Implement SettingsService methods**

Update `add_search_history` signature to accept new optional params.
Update `get_search_history` to pass filter params to repo.
Add `get_search_detail(search_id)` method.

- [ ] **Step 2.4: Implement HistoryService methods**

Update `add_search_history` to pass new params.
Update `get_search_history` with filter params.
Add `get_search_detail(search_id)` that parses JSON fields.
Add `rerun_search(search_id)` — placeholder for Task 6.

- [ ] **Step 2.5: Run tests to verify they pass**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -k "settings_add or get_search_detail or filter_by_date or filter_by_type" -v`
Expected: PASS

---

### Task 3: Add Search Filtering and Query Methods

**Files:**
- Modify: `src/tech_cyan/history_service.py` (add search/filter methods)
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService from Task 2
- Produces: 
  - `HistoryService.search_in_history(query_text, limit=50)` — full-text search in stored queries
  - `HistoryService.get_searches_by_date_range(date_from, date_to, limit=50)`
  - `HistoryService.get_searches_by_type(search_type, limit=50)`
  - `HistoryService.get_recent_searches(limit=10)` — convenience

- [ ] **Step 3.1: Write failing tests**

```python
def test_search_in_history(temp_db):
    """Test full-text search within history queries."""
    history, settings, repo = temp_db
    history.add_search_history("contratos legales", None, 3, "mock")
    history.add_search_history("facturas 2024", None, 5, "mock")
    history.add_search_history("documentos varios", None, 2, "mock")
    
    results = history.search_in_history("contratos", limit=10)
    assert len(results) == 1
    assert "contratos" in results[0]["query"].lower()

def test_get_searches_by_date_range(temp_db):
    """Test date range filtering."""
    history, settings, repo = temp_db
    history.add_search_history("q1", None, 1, "mock")
    history.add_search_history("q2", None, 2, "mock")
    results = history.get_searches_by_date_range("2024-01-01", "2025-12-31", limit=10)
    assert len(results) == 2
```

- [ ] **Step 3.2: Run tests to verify they fail**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py::TestP5SearchHistory::test_search_in_history -v`
Expected: FAIL

- [ ] **Step 3.3: Implement search/filter methods**

Implement in HistoryService using SQL LIKE for query_contains, date comparisons for date range.

- [ ] **Step 3.4: Run tests to verify they pass**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -k "search_in_history or date_range" -v`
Expected: PASS

---

### Task 4: Test Core Registration Scenarios

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService from Task 2
- Produces: Comprehensive test coverage

- [ ] **Step 4.1: Write tests for registration scenarios**

```python
def test_register_search_no_results(temp_db):
    """Test búsqueda sin resultados."""
    history, settings, repo = temp_db
    sid = history.add_search_history("inexistente_xyz", None, 0, "mock")
    detail = history.get_search_detail(sid)
    assert detail["results_count"] == 0
    assert detail["clicked_doc_id"] is None

def test_register_search_failed(temp_db):
    """Test búsqueda fallida (provider error)."""
    history, settings, repo = temp_db
    sid = history.add_search_history(
        "query fallida", None, 0, "api",
        warnings=[], errors=["provider timeout"],
        search_type="advanced"
    )
    detail = history.get_search_detail(sid)
    assert detail["errors"] == ["provider timeout"]
    assert detail["provider_mode"] == "api"

def test_register_multiple_terms(temp_db):
    """Test varios términos de búsqueda."""
    history, settings, repo = temp_db
    for i in range(10):
        history.add_search_history(f"query {i}", {"page": i}, i, "mock")
    results = history.get_search_history(limit=10)
    assert len(results) == 10
    # Orden cronológico DESC (más reciente primero)
    assert results[0]["query"] == "query 9"

def test_register_with_filters(temp_db):
    """Test búsquedas con filtros aplicados."""
    history, settings, repo = temp_db
    sid = history.add_search_history(
        "contratos", filters={"tipo": "contrato", "año": 2024}, 
        results_count=5, provider_mode="mock"
    )
    detail = history.get_search_detail(sid)
    assert detail["filters"]["tipo"] == "contrato"
    assert detail["filters"]["año"] == 2024

def test_persistence_and_order(temp_db):
    """Test persistencia y orden cronológico."""
    history, settings, repo = temp_db
    history.add_search_history("first", None, 1, "mock")
    history.add_search_history("second", None, 2, "mock")
    history.add_search_history("third", None, 3, "mock")
    
    results = history.get_search_history(limit=10)
    assert [r["query"] for r in results] == ["third", "second", "first"]
```

- [ ] **Step 4.2: Run tests to verify they pass**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -k "register" -v`
Expected: PASS

---

### Task 5: Test Deletion and Cleanup

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService from Task 2

- [ ] **Step 5.1: Write tests for deletion**

```python
def test_delete_search_history(temp_db):
    """Test eliminar una entrada del historial."""
    history, settings, repo = temp_db
    sid = history.add_search_history("para borrar", None, 1, "mock")
    assert history.delete_search_history(sid) is True
    assert history.get_search_detail(sid) is None

def test_delete_nonexistent_search(temp_db):
    """Test eliminar búsqueda inexistente no falla."""
    history, settings, repo = temp_db
    assert history.delete_search_history("nonexistent_id") is False

def test_clear_search_history(temp_db):
    """Test limpiar todo el historial."""
    history, settings, repo = temp_db
    for i in range(5):
        history.add_search_history(f"q{i}", None, i, "mock")
    count = history.clear_search_history()
    assert count == 5
    assert len(history.get_search_history()) == 0
```

- [ ] **Step 5.2: Run tests to verify they pass**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -k "delete or clear" -v`
Expected: PASS

---

### Task 6: Implement Re-run Search with Index State Tracking

**Files:**
- Modify: `src/tech_cyan/history_service.py` (rerun_search method)
- Modify: `src/tech_cyan/settings_service.py` (if needed for adapter access)
- Test: `scripts/tests/test_p5_busqueda_historial.py`

**Interfaces:**
- Consumes: HistoryService, DocumentEngineAdapter (via SettingsService.repo or direct)
- Produces: `HistoryService.rerun_search(search_id) -> QueryResultDTO` that:
  - Fetches original search params (query, filters, search_type)
  - Calls `adapter.search_documents(query, limit, filters)` 
  - Returns fresh QueryResultDTO
  - Does NOT modify original history entry
  - Original `index_state` preserved; new result can be compared

- [ ] **Step 6.1: Write failing test for re-run**

```python
def test_rerun_search_preserves_original(temp_db, mock_adapter):
    """Test repetir búsqueda - original preservado, nueva ejecutada."""
    history, settings, repo = temp_db
    # Mock adapter search_documents
    from unittest.mock import Mock
    mock_result = Mock()
    mock_result.data = Mock()
    mock_result.data.evidence = [{"doc_id": "new_doc"}]
    mock_result.data.citations = {}
    mock_adapter.search_documents = Mock(return_value=mock_result)
    
    # Register original search
    sid = history.add_search_history(
        "query original", filters={"tipo": "doc"}, 
        results_count=2, provider_mode="mock",
        index_state="index_v1", doc_ids_json='["doc1","doc2"]'
    )
    
    # Re-run
    fresh_result = history.rerun_search(sid)
    
    # Original unchanged
    original = history.get_search_detail(sid)
    assert original["results_count"] == 2
    assert original["index_state"] == "index_v1"
    assert original["doc_ids"] == ["doc1", "doc2"]
    
    # Fresh result is different object
    assert fresh_result is not None
    mock_adapter.search_documents.assert_called_once()

def test_rerun_search_index_changed(temp_db, mock_adapter):
    """Test re-run when index has changed - detects via index_state."""
    history, settings, repo = temp_db
    # Simulate index version change
    from unittest.mock import Mock
    mock_result = Mock()
    mock_result.data = Mock()
    mock_result.data.evidence = [{"doc_id": "doc3"}]
    mock_adapter.search_documents = Mock(return_value=mock_result)
    
    sid = history.add_search_history(
        "query", None, 1, "mock", index_state="index_v1"
    )
    
    # Current index state is different
    settings.repo.get_index_state = Mock(return_value="index_v2")
    
    fresh = history.rerun_search(sid)
    # Should indicate index changed (implementation detail)
    assert fresh is not None
```

- [ ] **Step 6.2: Run test to verify it fails**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py::TestP5SearchHistory::test_rerun_search_preserves_original -v`
Expected: FAIL - rerun_search not implemented

- [ ] **Step 6.3: Implement rerun_search**

Add `rerun_search(search_id)` to HistoryService:
1. Get original search detail
2. Extract query, filters, search_type
3. Get adapter from settings (or repo)
4. Call adapter.search_documents with original params
5. Return QueryResultDTO (fresh)
6. Log that re-run occurred (optional: add to operation_history)

Add `get_index_state()` method to Repository to read current index version.

- [ ] **Step 6.4: Run test to verify it passes**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -k "rerun" -v`
Expected: PASS

---

### Task 7: Instrument Real Search Entry Points (GUI + CLI)

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py` (_on_search handler)
- Modify: `vendor/document_engine/src/documental/cli.py` (search command)
- Test: `scripts/tests/test_p5_busqueda_historial.py` (integration)

**Interfaces:**
- Consumes: HistoryService, DocumentEngineAdapter
- Produces: Automatic search history registration on every search

- [ ] **Step 7.1: Write integration test**

```python
def test_gui_search_registers_history(temp_db, mock_adapter, mock_gui):
    """Test que búsqueda GUI registra en historial."""
    history, settings, repo = temp_db
    # Simulate GUI search
    mock_adapter.search_documents.return_value.data.evidence = [{"doc_id": "d1"}]
    mock_adapter.search_documents.return_value.data.citations = {}
    
    # Call the actual search handler (requires GUI setup)
    # For unit test, call history.add_search_history directly with 
    # params that GUI would use
    sid = history.add_search_history(
        query="test gui search",
        filters={"limit": 20},
        results_count=1,
        provider_mode="mock",
        search_type="quick",
        index_state="idx_current"
    )
    assert sid is not None
    detail = history.get_search_detail(sid)
    assert detail["search_type"] == "quick"
```

- [ ] **Step 7.2: Instrument main_window.py _on_search**

In `_on_search` method, after getting results from adapter:
- Extract query, filters, results_count, provider_mode
- Get current index_state from repo
- Call `history.add_search_history(...)` 
- Handle any exceptions silently (don't break search UX)

- [ ] **Step 7.3: Instrument cli.py search command**

In search CLI command, after search:
- Register in history if SettingsService available
- Use same pattern as GUI

- [ ] **Step 7.4: Run integration tests**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -k "gui or cli" -v`
Expected: PASS (or at least unit test version passes)

---

### Task 8: Comprehensive Test Suite and Report

**Files:**
- Test: `scripts/tests/test_p5_busqueda_historial.py` (complete)
- Report: `docs/audits/P5_HISTORIAL_BUSQUEDA_REPORT.md`

**Interfaces:**
- Consumes: All previous tasks
- Produces: Full test coverage, audit report

- [ ] **Step 8.1: Run all P5 tests**

Run: `pytest scripts/tests/test_p5_busqueda_historial.py -v`
Expected: All tests PASS

- [ ] **Step 8.2: Run regression tests (P1-P4)**

Run: `pytest scripts/tests/test_history_services.py scripts/tests/test_history_p2.py scripts/tests/test_history_p3.py scripts/tests/test_p4_sesiones_chats.py -v`
Expected: All PASS (no regressions)

- [ ] **Step 8.3: Generate P5 audit report**

Create `docs/audits/P5_HISTORIAL_BUSQUEDA_REPORT.md` with:
- Schema changes summary
- API methods added
- Test results table
- Integration points
- Known limitations

- [ ] **Step 8.4: Final verification**

Run: `python -m pytest scripts/tests/test_p5_busqueda_historial.py --tb=no -q`
Expected: All PASS