# P6 — Vista Historial: Interfaz, Integración y Validación Integral

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the complete Historia view with three tabs (Conversaciones, Búsquedas, Operaciones) integrated into the main navigation, using the existing P2-P5 backend services, with proper async patterns, UX polish, and comprehensive test coverage.

**Architecture:** The implementation follows the existing layered architecture: UI (CustomTkinter) → HistoryService → SettingsService → Repository (SQLite). The historial view is already partially implemented in MainWindow with three tabs. This plan completes the missing UI functionality, connects all backend methods, adds proper async patterns, and validates with comprehensive tests.

**Tech Stack:** Python 3.12, CustomTkinter (UI), SQLite (persistence), pytest (testing), threading + queue (async), existing document_engine adapter.

**Spec:** User-provided P6 specification (in conversation context).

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
- Aplicar convenciones CustomTkinter existentes (ModernCard, ModernButton, SidebarButton, StatusIndicator, EmptyState)

## Review Focus

| Input/Failure Mode | Expected Behavior | Test Task |
|--------------------|-------------------|-----------|
| Large history dataset (>1000 items) | Loads incrementally, no UI freeze | Task 4 |
| Rapid tab switching | No race conditions, data consistent | Task 5 |
| Widget destroyed during async load | No crash, no callback on dead widget | Task 5 |
| Window close during operation | Clean shutdown, no resource leaks | Task 5 |
| Search with no results | Shows empty state, no error | Task 3 |
| Delete non-existent item | Returns False, no crash | Task 3 |

---

### Task 1: Complete Tab A — Conversaciones (Preguntas y Conversaciones)

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py:_build_historial_conversaciones` (lines 737-780)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_cargar_conversaciones` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_nuevo_chat` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_abrir_conversacion` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_confirmar_eliminar` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_enviar_mensaje` (implement)
- Test: `scripts/tests/test_p6_historial_gui.py` (new)

**Interfaces:**
- Consumes: `HistoryService.list_sessions()`, `HistoryService.create_session()`, `HistoryService.create_chat()`, `HistoryService.get_chat_context()`, `HistoryService.add_message_with_context()`, `HistoryService.rename_session()`, `HistoryService.delete_session()`, `HistoryService.delete_chat()`
- Produces: Complete conversational UI with session/chat list, message view, input

- [ ] **Step 1.1: Write failing test for conversation list loading**

```python
def test_historial_cargar_conversaciones_loads_sessions(temp_db, mock_main_window):
    """Test that conversation list loads sessions from HistoryService."""
    mock_main_window._historial_cargar_conversaciones()
    # Verify list frame has session cards
    assert len(mock_main_window.historial_conv_list_frame.winfo_children()) >= 1
```

- [ ] **Step 1.2: Implement `_historial_cargar_conversaciones`**
  - Clear list frame
  - Call `self.history.list_sessions(include_archived=False)`
  - For each session, create a ModernCard with title, updated_at, message_count
  - Bind click to `_historial_abrir_conversacion(session)`
  - Show EmptyState if no sessions

- [ ] **Step 1.3: Write failing test for new chat creation**

```python
def test_historial_nuevo_chat_creates_session_and_chat(temp_db, mock_main_window):
    """Test Nuevo chat creates session + chat and opens it."""
    mock_main_window._historial_nuevo_chat()
    # Verify session created and chat opened in view
    assert mock_main_window._current_conversation_session_id is not None
```

- [ ] **Step 1.4: Implement `_historial_nuevo_chat`**
  - Call `self.history.create_session("Nuevo chat", provider_mode)`
  - Get provider_mode from `self.provider_var.get()`
  - Create a default chat within session via `self.history.create_chat(session_id, "Chat 1")`
  - Refresh list and auto-open the new chat

- [ ] **Step 1.5: Write failing test for opening conversation**

```python
def test_historial_abrir_conversacion_shows_messages(temp_db, mock_main_window):
    """Test opening a session loads its messages."""
    mock_main_window._historial_abrir_conversacion({"session_id": "sid", "title": "Test"})
    assert mock_main_window.historial_chat_title.cget("text") == "Test"
    # Verify messages loaded
```

- [ ] **Step 1.6: Implement `_historial_abrir_conversacion`**
  - Set `self._current_conversation_session_id`
  - Update `historial_chat_title` with session title
  - Call `self.history.get_conversation_messages(session_id)`
  - Render messages in `historial_chat_messages` (user/assistant bubbles with evidence)
  - Clear input field

- [ ] **Step 1.7: Write failing test for delete with confirmation**

```python
def test_historial_confirmar_eliminar_deletes_session(temp_db, mock_main_window):
    """Test delete shows confirmation and deletes on yes."""
    with patch('tkinter.messagebox.askyesno', return_value=True):
        mock_main_window._historial_confirmar_eliminar({"session_id": "sid", "title": "Test"})
    # Verify session deleted
```

- [ ] **Step 1.8: Implement `_historial_confirmar_eliminar`**
  - Show `tkinter.messagebox.askyesno` with session title
  - If yes: call `self.history.delete_session(session_id, hard=False)`
  - Refresh list
  - If current session deleted, clear chat view

- [ ] **Step 1.9: Implement `_historial_enviar_mensaje`**
  - Get text from `historial_chat_input`
  - Add user message via `self.history.add_conversation_message()` or `add_message_with_context()`
  - Show "Pensando..." placeholder
  - Call adapter.ask_document_question in worker thread
  - On result: replace placeholder with actual response

- [ ] **Step 1.10: Add search/filter in conversation list**
  - Add search entry in toolbar
  - Filter list by query text (client-side)
  - Add filter by provider_mode, date range

---

### Task 2: Complete Tab B — Historial de Búsqueda de Archivos

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py:_build_historial_busquedas` (lines 782-793)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_cargar_busquedas` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_repetir_busqueda` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_abrir_resultado` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_limpiar_busquedas` (implement)
- Test: `scripts/tests/test_p6_historial_gui.py`

**Interfaces:**
- Consumes: `HistoryService.get_search_history()`, `HistoryService.get_search_detail()`, `HistoryService.rerun_search()`, `HistoryService.delete_search_history()`, `HistoryService.clear_search_history()`
- Produces: Search history list with filter, repeat, open, delete actions

- [ ] **Step 2.1: Write failing test for search history loading**

```python
def test_historial_cargar_busquedas_shows_items(temp_db, mock_main_window):
    """Test search history list loads with query, date, results count."""
    mock_main_window._historial_cargar_busquedas()
    children = mock_main_window.historial_busquedas_frame.winfo_children()
    assert len(children) >= 1  # At least one search item
```

- [ ] **Step 2.2: Implement `_historial_cargar_busquedas`**
  - Call `self.history.get_search_history(limit=100)` with filters
  - For each item, create ModernCard with: query, date, results_count, search_type, provider_mode
  - Add buttons: **Repetir** (calls `_historial_repetir_busqueda`), **Abrir** (opens document), **Eliminar**
  - Show EmptyState if no searches

- [ ] **Step 2.3: Add filter controls in toolbar**
  - Search entry (filters by query text via `search_in_history`)
  - Date range pickers (date_from, date_to)
  - Search type combo (quick, filtered, advanced)
  - Apply button triggers reload

- [ ] **Step 2.4: Implement `_historial_repetir_busqueda`**
  - Get search_detail for search_id
  - Switch to "busqueda" view
  - Populate search_entry with query
  - Call `_on_search()` to execute fresh search
  - Show both original and fresh results comparison

- [ ] **Step 2.5: Implement `_historial_abrir_resultado`**
  - Get clicked_doc_id from search item
  - Switch to "documentos" view
  - Highlight/select the document in list

- [ ] **Step 2.6: Implement `_historial_limpiar_busquedas` with confirmation**
  - Show `tkinter.messagebox.askyesno`
  - Call `self.history.clear_search_history()`
  - Refresh list

---

### Task 3: Complete Tab C — Registro de Operaciones

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py:_build_historial_operaciones` (lines 795-812)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_cargar_operaciones` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_mostrar_detalle_operacion` (implement)
- Modify: `src/tech_cyan/ui/main_window.py:_historial_exportar_operaciones` (implement)
- Test: `scripts/tests/test_p6_historial_gui.py`

**Interfaces:**
- Consumes: `HistoryService.get_operation_history()`, `HistoryService.get_operation_detail()`, `HistoryService.delete_operation_history()`
- Produces: Operations list with type filter, detail dialog, CSV export

- [ ] **Step 3.1: Write failing test for operations loading**

```python
def test_historial_cargar_operaciones_shows_ops(temp_db, mock_main_window):
    """Test operations list loads with type, status, date, duration."""
    mock_main_window._historial_cargar_operaciones()
    children = mock_main_window.historial_ops_frame.winfo_children()
    assert len(children) >= 1
```

- [ ] **Step 3.2: Implement `_historial_cargar_operaciones`**
  - Get filter from `historial_ops_tipo_filtro`
  - Call `self.history.get_operation_history(operation_type=tipo, limit=100)`
  - For each op, create ModernCard with: display_name, type badge, status badge, date, duration, items_processed
  - Add **Detalle** button (opens dialog) and **Eliminar** button

- [ ] **Step 3.3: Implement `_historial_mostrar_detalle_operacion`**
  - Call `self.history.get_operation_detail(operation_id)`
  - Create CTkToplevel dialog with scrollable text
  - Show: ID, tipo, nombre, estado, inicio, fin, duración, items, OCR, resumen, warnings, errors, error_code
  - Make dialog modal (grab_set)

- [ ] **Step 3.3: Implement `_historial_exportar_operaciones`**
  - Call `self.history.get_operation_history(limit=10000)`
  - Use `filedialog.asksaveasfilename` for CSV path
  - Write CSV with columns: ID, Tipo, Nombre, Inicio, Fin, Duración(s), Estado, Items, OCR, Avisos, Errores, Código Error
  - Show success toast

- [ ] **Step 3.4: Add pagination for large datasets**
  - Add "Cargar más" button at bottom of each list
  - Use offset/limit in service calls
  - Track current page per tab

---

### Task 4: UX Polish — Empty States, Loading, Errors, Responsive Design

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py` (various methods)
- Test: `scripts/tests/test_p6_historial_gui.py`

**Interfaces:**
- Consumes: Existing UI components (EmptyState, ModernCard, StatusIndicator)
- Produces: Polished UX across all three tabs

- [ ] **Step 4.1: Add EmptyState to all three tabs**
  - Conversaciones: "Sin conversaciones aún" with "➕ Nuevo chat" action
  - Búsquedas: "Sin búsquedas aún" (no action needed)
  - Operaciones: "Sin operaciones aún" (no action needed)

- [ ] **Step 4.2: Add loading indicators**
  - Show spinner/status in tab while loading data
  - Disable buttons during async operations
  - Use `StatusIndicator` with "processing" state

- [ ] **Step 4.3: Add error handling with user-friendly messages**
  - Wrap all async callbacks in try/except
  - Show `_show_error()` with actionable message
  - Log technical details, show user-friendly text

- [ ] **Step 4.4: Responsive design**
  - Ensure frames use `grid_columnconfigure/rowconfigure` weights
  - Test with window sizes: 1000x700 (min), 1200x800 (default), 1600x1000
  - Scrollable frames for all lists

- [ ] **Step 4.5: Add tooltips/help text**
  - Hover tooltips on icon buttons
  - Status bar hints for keyboard shortcuts

---

### Task 5: Async Integration — Workers, Cancellation, Cleanup

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py` (worker methods, _process_job_queue)
- Test: `scripts/tests/test_p6_historial_gui.py`

**Interfaces:**
- Consumes: Existing `_job_queue`, threading, `_shutdown_*` flags
- Produces: Safe async patterns with cancellation and cleanup

- [ ] **Step 5.1: Add mutual exclusion for concurrent operations**
  - Track `_historial_loading` flag per tab
  - Prevent double-click triggering duplicate loads
  - Show "Cargando..." while busy

- [ ] **Step 5.2: Implement cooperative cancellation**
  - Add `_historial_cancel_token` per tab
  - Check token in long-running loops
  - Cancel pending worker on tab switch or window close

- [ ] **Step 5.3: Protect against destroyed widgets**
  - Wrap all UI callbacks in `try/except TclError`
  - Check `widget.winfo_exists()` before updating
  - Cancel pending jobs on view switch (`_switch_view`)

- [ ] **Step 5.4: Handle window close gracefully**
  - Override `on_closing` / `protocol("WM_DELETE_WINDOW")`
  - Wait for `_worker_finished_event` with timeout
  - Cancel all pending historial jobs
  - Close DB connections

- [ ] **Step 5.5: Resource cleanup verification**
  - No orphan threads after close
  - No DB connection leaks
  - No queued jobs after shutdown

---

### Task 6: Comprehensive Test Suite

**Files:**
- Create: `scripts/tests/test_p6_historial_gui.py` (new)
- Modify: `scripts/tests/test_b3_gui_integration.py` (extend)

**Interfaces:**
- Consumes: All historial UI + backend services
- Produces: Full test coverage per spec section 6

- [ ] **Step 6.1: Conversación tests**
  - `test_abrir_chat` - Open existing chat
  - `test_crear_chat` - New chat button
  - `test_crear_sesion` - Create session
  - `test_continuar_conversacion` - Add messages, get context
  - `test_separacion_contextos` - Independent chats
  - `test_recuperacion_mensajes` - Messages persist

- [ ] **Step 6.2: Búsqueda tests**
  - `test_registrar_busqueda` - Record search
  - `test_consultar_busquedas` - List with filters
  - `test_repetir_busqueda` - Rerun preserves original
  - `test_abrir_documento` - Open doc from results
  - `test_mostrar_resultados_historicos` - Original vs fresh

- [ ] **Step 6.3: Operaciones tests**
  - `test_mostrar_exitosas` - Completed ops
  - `test_mostrar_fallidas` - Failed ops
  - `test_mostrar_canceladas` - Cancelled ops
  - `test_mostrar_interrumpidas` - Interrupted ops
  - `test_consultar_detalles` - Detail dialog

- [ ] **Step 6.4: Interfaz tests**
  - `test_navegacion` - Tab switching, view switching
  - `test_estados_vacios` - Empty states show correctly
  - `test_carga` - Loading states
  - `test_error` - Error messages
  - `test_eliminacion_confirmada` - Confirm dialogs
  - `test_widgets_destruidos` - No crash on widget destroy
  - `test_cierre_durante_operaciones` - Close during load
  - `test_recuperacion_reinicio` - App restart

- [ ] **Step 6.5: Run full regression**
  - P1-P5 unit tests
  - GUI integration tests
  - All historial tests

---

### Task 7: Generate Audit Report

**Files:**
- Create: `docs/audits/P6_VISTA_HISTORIAL_INTEGRACION_REPORT.md`

**Interfaces:**
- Consumes: All implementation artifacts, test results
- Produces: Final audit report

- [ ] **Step 7.1: Document views and components implemented**
- [ ] **Step 7.2: Document architecture final**
- [ ] **Step 7.3: Document migrations (none new)**
- [ ] **Step 7.4: Document services and contracts**
- [ ] **Step 7.5: Document tests executed with exact results**
- [ ] **Step 7.6: Document GUI evidence (screenshots/test output)**
- [ ] **Step 7.7: Document headless limitations**
- [ ] **Step 7.8: Document pending risks**
- [ ] **Step 7.9: Document Git state (initial/final)**
- [ ] **Step 7.10: Document modified files**
- [ ] **Step 7.11: Document technical debt**

---

## Self-Review Checklist

1. **Spec coverage:** All 9 spec sections addressed across 7 tasks ✓
2. **Step scan:** Each step is one checkable action ✓
3. **Type consistency:** Signatures match existing services ✓
4. **Review Focus:** 6 failure modes each pinned to a task ✓
5. **Proportion:** Plan is detailed but not a transcript ✓

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-12-06-p6-vista-historial-integracion.md`. Please review the plan. Which execution approach would you prefer?**

- **Subagent-driven** - A fresh subagent implements each task and a fresh reviewer checks it before the next one starts, then a whole-branch review at the end. Most thorough; costs a fresh context per task and per review.
- **Native** - I implement every task myself in this session, the way this harness runs work, then one fresh reviewer on the most capable model checks the whole branch. Cheapest and fastest; no independent review until the end. Runs well with a mid-tier session model, since the plan carries the design.

**For this plan I recommend Native, because the tasks are highly sequential (UI builds on backend, tests build on UI) and the codebase patterns are well-established. Does the plan capture what you want, and which approach should we use?**