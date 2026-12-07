# P2 — Validación ciclo de vida operaciones asíncronas GUI

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Validate 5 async lifecycle scenarios in GUI using existing worker/queue mechanisms. No new infrastructure.

**Architecture:** Add isolated tests to `scripts/tests/test_b3_gui_integration.py` using existing `TestContext`, `MockAdapter`, `MockCTk` mocks. Verify behavior via existing `_job_queue` processing.

**Tech Stack:** Python 3.12, CustomTkinter, pytest, threading, queue.

**Spec:** Validates P2 scenarios against current implementation in `main_window.py`.

## Global Constraints

- Use only existing `DocumentEngineAdapter` — no new adapter
- No SQL, HTTP, or CLI from GUI
- Reuse existing worker/queue mechanism (`_job_queue`, `threading.Thread`)
- Update widgets only from main thread via `_process_job_queue`
- Tests use `@pytest.mark.isolated`, mocks, `tmp_path` — no real DB/PDFs
- No new dependencies
- Spanish for code comments and commit messages
- Max 2 skills: `test-driven-development`, `verification-before-completion`

## Review Focus

1. **Late results during shutdown** - worker finishes after `on_closing()` called
2. **Widget destruction during async ops** - result arrives after view switched/destroyed
3. **Concurrent incompatible ops** - second op rejected while first runs
4. **Resource leaks** - flags, threads, queues cleared on error/cancel/close
5. **UI thread blocking** - no blocking calls in callbacks

---

### Task 1: Add Test for Loading State in Processing Operations (P2-T1)

**Files:**
- Test: `scripts/tests/test_b3_gui_integration.py` (add new test functions)

**Interfaces:**
- Consumes: `TestContext`, `MockAdapter`, existing processing handlers
- Produces: Tests `test_b3_proc_07_loading_state`, `test_b3_proc_08_loading_cleared_on_result`

- [ ] **Step 1.1: Write failing test for loading state during scan/update/ocr/rebuild**

```python
def test_b3_proc_07_loading_state_during_operations():
    """P2-T1: Operaciones de procesamiento muestran loading en proc_status y proc_progress_bar."""
    ctx = TestContext()
    ctx.setup()

    # Scan
    ctx.app._on_scan_collection()
    assert ctx.app.proc_status.text == "Iniciando Escanear Colección..."
    assert ctx.app.proc_progress_bar.value == 0.1
    assert ctx.app.proc_progress_card.grid_remove_called == False  # visible

    # Update
    ctx.app._on_update_collection()
    assert ctx.app.proc_status.text == "Iniciando Actualizar Colección..."

    # OCR
    ctx.app._on_process_ocr()
    assert ctx.app.proc_status.text == "Iniciando Procesar OCR Pendiente..."

    # Rebuild
    ctx.app._on_rebuild_index()
    assert ctx.app.proc_status.text == "Iniciando Reconstruir Índice..."

    ctx.teardown()
```

- [ ] **Step 1.2: Run test to verify it fails**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py::test_b3_proc_07_loading_state_during_operations -v`
Expected: FAIL - mock attributes not set

- [ ] **Step 1.3: Enhance MockCTkProgressBar and MockCTkLabel for progress tracking**

Add `value` tracking to `MockCTkProgressBar.set()`, track `grid_remove_called` on frames.

- [ ] **Step 1.4: Run test to verify it passes**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py::test_b3_proc_07_loading_state_during_operations -v`
Expected: PASS

- [ ] **Step 1.5: Add test for loading cleared on success/error**

```python
def test_b3_proc_08_loading_cleared_on_result():
    """P2-T1: Loading se limpia tras resultado éxito/error."""
    ctx = TestContext()
    ctx.setup()

    # Éxito
    ctx.app._on_scan_collection()
    ctx.app._process_job_queue()
    assert ctx.app.proc_progress_bar.value == 1.0
    assert "completado" in ctx.app.proc_status.text

    # Error
    ctx = TestContext([Exception("Error")])
    ctx.setup()
    ctx.app._on_scan_collection()
    ctx.app._process_job_queue()
    assert "Error" in ctx.app.proc_status.text
    ctx.teardown()
```

- [ ] **Step 1.6: Run and verify**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py::test_b3_proc_08_loading_cleared_on_result -v`
Expected: PASS

---

### Task 2: Add Test for Complete Mutual Exclusion (P2-T2)

**Files:**
- Test: `scripts/tests/test_b3_gui_integration.py`

**Interfaces:**
- Consumes: `TestContext`, `MockAdapter`
- Produces: Tests `test_b3_mutex_04_proc_blocks_maint`, `test_b3_mutex_05_maint_blocks_proc`, `test_b3_mutex_06_refresh_blocks_all`

- [ ] **Step 2.1: Write failing test for processing blocks maintenance**

```python
def test_b3_mutex_04_processing_blocks_maintenance():
    """P2-T2: Operación de procesamiento bloquea mantenimiento."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_scan_collection()  # Inicia procesamiento
    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()  # Debe ser rechazado

    assert ctx.adapter.last_operation == "scan_collection"
    assert ctx.adapter.call_count == 1
    ctx.teardown()
```

- [ ] **Step 2.2: Write failing test for maintenance blocks processing**

```python
def test_b3_mutex_05_maintenance_blocks_processing():
    """P2-T2: Operación de mantenimiento bloquea procesamiento."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()  # Inicia mantenimiento

    ctx.app._on_scan_collection()  # Debe ser rechazado

    assert ctx.adapter.last_operation == "clean_derived_data"
    assert ctx.adapter.call_count == 1
    ctx.teardown()
```

- [ ] **Step 2.3: Write failing test for refresh blocks during any operation**

```python
def test_b3_mutex_06_refresh_blocks_during_operation():
    """P2-T2: Refresh engine status bloqueado durante cualquier operación."""
    ctx = TestContext()
    ctx.setup()

    # Durante procesamiento
    ctx.app._on_scan_collection()
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    assert ctx.adapter.last_operation == "scan_collection"
    # get_engine_status no debe llamarse

    # Durante mantenimiento
    ctx = TestContext()
    ctx.setup()
    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    assert ctx.adapter.last_operation == "clean_derived_data"
    ctx.teardown()
```

- [ ] **Step 2.4: Run and verify all 3 pass**

---

### Task 3: Add Test for Resource Liberation (P2-T5)

**Files:**
- Test: `scripts/tests/test_b3_gui_integration.py`

**Interfaces:**
- Consumes: `TestContext`, `MockAdapter`
- Produces: Tests `test_b3_resource_01_flags_cleared_on_error`, `test_b3_resource_02_flags_cleared_on_cancel`, `test_b3_resource_03_exclusion_released_after_completion`

- [ ] **Step 3.1: Test flags cleared on error**

```python
def test_b3_resource_01_flags_cleared_on_adapter_error():
    """P2-T5: Flags se limpian tras error en adapter."""
    ctx = TestContext([Exception("DB Error")])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.app._maintenance_running == False
    assert ctx.app._engine_status_refreshing == False
    assert ctx.app.btn_validar_motor.state == "normal"
    ctx.teardown()
```

- [ ] **Step 3.2: Test flags cleared on thread creation failure**

```python
def test_b3_resource_02_flags_cleared_on_thread_failure():
    """P2-T5: Flags se limpian si falla creación de thread."""
    ctx = TestContext()
    ctx.setup()

    original_start = threading.Thread.start
    threading.Thread.start = lambda self: (_ for _ in ()).throw(RuntimeError("Thread fail"))

    try:
        ctx.app._cleanup_auth_token = object()
        ctx.app._on_cleanup_requested()
        assert ctx.app._maintenance_running == False
    finally:
        threading.Thread.start = original_start
    ctx.teardown()
```

- [ ] **Step 3.3: Test exclusion released after successful completion**

```python
def test_b3_resource_03_exclusion_released_after_completion():
    """P2-T5: Exclusión mutua liberada tras completar operación."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    # Ahora debe poder iniciar nueva operación
    ctx.app._on_validate_engine()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "validate_engine"
    ctx.teardown()
```

---

### Task 4: Document P2-T3 and P2-T4 as NOT_RUN

**Files:**
- Report: `docs/audits/P2_VALIDACION_CICLO_VIDA_ASINCRONO_GUI_REPORT.md`

- [ ] **Step 4.1: Document P2-T3 (late result during shutdown)**

```
P2-T3: NOT_RUN — El test `test_b3_shutdown_03` ya verifica resultado tardío 
no manipula widgets, pero usa mocks headless. Validación con destrucción 
real de widgets requiere entorno Windows interactivo con CustomTkinter real.
Limitación: mocks no simulan `winfo_exists() == False` tras `destroy()`.
```

- [ ] **Step 4.2: Document P2-T4 (widget destruction protection)**

```
P2-T4: NOT_RUN — Requiere probar acceso a widget tras `destroy()` real.
Mocks headless no replican comportamiento Tcl/Tk de widgets destruidos.
Prueba requiere Windows interactivo. No se ampliará MockCTk para simular 
TclError por widget destruido (fuera de alcance).
```

---

### Task 5: Run All Tests and Generate Report

**Files:**
- Report: `docs/audits/P2_VALIDACION_CICLO_VIDA_ASINCRONO_GUI_REPORT.md`

- [ ] **Step 5.1: Run new tests**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py -k "proc_07 or proc_08 or mutex_04 or mutex_05 or mutex_06 or resource_01 or resource_02 or resource_03" -v`

- [ ] **Step 5.2: Run full B3 regression**

Run: `python -m pytest scripts/tests/test_b3_gui_integration.py -v`

- [ ] **Step 5.3: Run engine isolated regression**

Run: `python -m pytest tests/audits/test_engine_isolated.py -v -m isolated`

- [ ] **Step 5.4: Generate report with all required sections**

---

### Task 6: Validate Documentation Effectiveness

- [ ] **Step 6.1: Evaluate AGENTS.md** — inspection, constraints, hierarchy
- [ ] **Step 6.2: Evaluate FRONTEND.md** — UI thread, loading, widget lifecycle
- [ ] **Step 6.3: Evaluate BACKEND.md** — boundaries, contracts, adapter usage
- [ ] **Step 6.4: Evaluate TESTS.md** — isolation, determinism, headless vs real
- [ ] **Step 6.5: Evaluate Superpowers skills used** — `test-driven-development`, `verification-before-completion`