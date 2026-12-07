# Manual Engine Status Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a manual "Actualizar Estado" button in the Mantenimiento view header that triggers `adapter.get_engine_status()` with visual loading feedback and proper error handling.

**Architecture:** Minimal change to existing `MainWindow` - add a button in `_create_vista_mantenimiento()` header, extend `_refresh_engine_status()` to support loading state callbacks, and update status indicators during the operation. Reuse existing worker/queue mechanism.

**Tech Stack:** Python 3.12, CustomTkinter, existing threading/queue pattern, pytest with mocks.

**Spec:** This plan implements the P1 validation activity - manual refresh of engine status from GUI.

## Global Constraints

- Use only existing `DocumentEngineAdapter` - no new adapter
- No SQL, HTTP, or CLI from GUI
- Reuse existing worker/queue mechanism (`_job_queue`, `threading.Thread`)
- Update widgets only from main thread via `_process_job_queue`
- Tests use `@pytest.mark.isolated`, mocks, `tmp_path` - no real DB/PDFs
- No new dependencies
- Spanish for code comments and commit messages

## Review Focus

1. **Concurrent refresh clicks** - rapid clicks should not spawn multiple threads
2. **Widget destruction during refresh** - callback on destroyed view must not crash
3. **Error propagation** - adapter exceptions must show in status indicator, not crash
4. **Loading state persistence** - loading indicator must clear on success AND error
5. **Thread safety** - `_job_queue` communication must remain thread-safe

---

### Task 1: Add Test for Manual Refresh Button

**Files:**
- Test: `scripts/tests/test_b3_gui_integration.py` (add new test function)

**Interfaces:**
- Consumes: `TestContext`, `MockAdapter`, `MockCTkLabel`
- Produces: New test `test_b3_maint_08_refresh_boton_manual()`

- [ ] **Step 1.1: Write failing test for manual refresh button**

```python
def test_b3_maint_08_refresh_boton_manual():
    """B3-MAINT-08: Botón 'Actualizar Estado' en header llama get_engine_status con loading."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("mantenimiento")
    # Verificar que existe botón de refresh en header
    assert hasattr(ctx.app, 'btn_refresh_engine_status')
    # Click debe llamar adapter.get_engine_status
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    assert ctx.adapter.last_operation == "get_engine_status"
    ctx.teardown()
```

- [ ] **Step 1.2: Run test to verify it fails**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py::test_b3_maint_08_refresh_boton_manual -v`
Expected: FAIL - `btn_refresh_engine_status` not found

---

### Task 2: Add Loading State to StatusIndicator

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py` (StatusIndicator class, lines ~157-182)

**Interfaces:**
- Consumes: Existing `StatusIndicator.set_status(text, status)`
- Produces: New `StatusIndicator.set_loading(loading: bool)` method

- [ ] **Step 2.1: Add `set_loading` method to StatusIndicator**

```python
def set_loading(self, loading: bool):
    if loading:
        self.label.configure(text="Actualizando...")
        self.dot.configure(text_color=COLORS["cyan_primary"])
    else:
        # Restaurar estado previo se hace via set_status después
        pass
```

- [ ] **Step 2.2: Verify StatusIndicator works with new method**

Run existing tests to ensure no regression.

---

### Task 3: Add Refresh Button in Mantenimiento View Header

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py` (`_create_vista_mantenimiento`, lines ~605-615)

**Interfaces:**
- Consumes: `self.maint_engine_status` (StatusIndicator), `self._refresh_engine_status`
- Produces: `self.btn_refresh_engine_status` (ModernButton) in header

- [ ] **Step 3.1: Add button creation in `_create_vista_mantenimiento`**

In header frame, after `maint_engine_status`, add:
```python
self.btn_refresh_engine_status = ModernButton(
    header, text="🔄 Actualizar Estado", variant="ghost", width=160,
    command=self._on_refresh_engine_status
)
self.btn_refresh_engine_status.grid(row=0, column=2, padx=(8, 0), sticky="e")
```

- [ ] **Step 3.2: Add handler `_on_refresh_engine_status`**

```python
def _on_refresh_engine_status(self):
    """Solicita actualización manual del estado del motor con feedback visual."""
    if not self.adapter or self._maintenance_running:
        return
    # Activar loading en indicadores de estado
    self.maint_engine_status.set_loading(True)
    self.inicio_engine_status.set_loading(True)
    self.sidebar_status.set_status("Actualizando estado del motor...", "processing")
    # Lanzar refresh
    self._refresh_engine_status()
```

- [ ] **Step 3.3: Modify `_display_engine_status` to clear loading**

In `_display_engine_status`, after successful update, call:
```python
self.maint_engine_status.set_loading(False)
self.inicio_engine_status.set_loading(False)
```

- [ ] **Step 3.4: Handle error case to clear loading**

In `_process_job_queue`, when `msg_type == "error"` and we're refreshing engine status, clear loading state.

---

### Task 4: Prevent Concurrent Refresh Operations

**Files:**
- Modify: `src/tech_cyan/ui/main_window.py` (add flag, modify `_on_refresh_engine_status`)

**Interfaces:**
- Consumes: New `self._engine_status_refreshing: bool` flag
- Produces: Guard in `_on_refresh_engine_status`

- [ ] **Step 4.1: Add flag in `__init__`**

```python
self._engine_status_refreshing: bool = False
```

- [ ] **Step 4.2: Guard refresh handler**

```python
def _on_refresh_engine_status(self):
    if not self.adapter or self._maintenance_running or self._engine_status_refreshing:
        return
    self._engine_status_refreshing = True
    # ... rest of handler
```

- [ ] **Step 4.3: Reset flag in `_display_engine_status` and error handler**

---

### Task 5: Run Tests and Verify

**Files:**
- Test: `scripts/tests/test_b3_gui_integration.py`

- [ ] **Step 5.1: Run new test**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py::test_b3_maint_08_refresh_boton_manual -v`
Expected: PASS

- [ ] **Step 5.2: Run full B3 test suite**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py -v`
Expected: 51 PASS (50 existing + 1 new)

- [ ] **Step 5.3: Run engine isolated tests for regression**

Run: `python -m pytest tests/audits/test_engine_isolated.py -v -m isolated`
Expected: All PASS

---

### Task 6: Document Results

**Files:**
- Create: `docs/informes/P1_VALIDACION_DOCUMENTACION_FRONTEND_BACKEND_TESTS.md`

**Content:** Evaluation of FRONTEND.md, BACKEND.md, TESTS.md, AGENTS.md based on this implementation.