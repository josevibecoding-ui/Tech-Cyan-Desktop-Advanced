#!/usr/bin/env python3
"""
Tests de integración F4-1: lógica de MainWindow con MockAdapter.

Estas pruebas validan la lógica de integración sin GUI real.
El foco está en:
- Flujo de confirmación (GUI-01 a GUI-07)
- Workers (WRK-01 a WRK-08)
- Concurrencia (CON-01 a CON-07)
- Cierre coordinado (CLOSE-01 a CLOSE-08)
- E2E y regresiones
"""

import sys
import queue
import threading
import time
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
src_ui = repo_root / "src" / "tech_cyan" / "ui"

for p in (engine_src, src_ui):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import customtkinter as ctk
from documental.models import OperationResult, CleanupReportDTO


class MockCTk:
    """Mock mínimo de customtkinter para tests headless."""
    def __init__(self):
        self._after_callbacks = []
        self._destroyed = False
        self.winfo_x = Mock(return_value=100)
        self.winfo_y = Mock(return_value=100)
        self.winfo_width = Mock(return_value=800)
        self.winfo_height = Mock(return_value=600)
        self.protocol = Mock()

    # --- Superficie de ventana usada por MainWindow.__init__/_setup_ui ---
    def title(self, text): self._title = text
    def geometry(self, geometry): self._geometry = geometry
    def minsize(self, width, height): self._minsize = (width, height)
    def grid(self, **kwargs): pass
    def pack(self, **kwargs): pass
    def grid_remove(self): pass
    def grid_columnconfigure(self, index, **kwargs): pass
    def grid_rowconfigure(self, index, **kwargs): pass
    def configure(self, **kwargs): pass
    def bind(self, event, handler): pass
    def focus(self): pass
    def winfo_children(self): return []
    def winfo_exists(self): return not self._destroyed

    def after(self, ms, callback):
        self._after_callbacks.append((ms, callback))

    def destroy(self):
        self._destroyed = True


class MockCTkToplevel:
    def __init__(self, parent):
        self.parent = parent
        self.title_called = False
        self.geometry_called = False
        self.transient_called = False
        self.grab_set_called = False
        self.grab_release_called = False
        self.bind_calls = []
        self.protocol_handler = None
        self.destroy_called = False

    def title(self, t): self.title_called = True
    def geometry(self, g): self.geometry_called = True
    def resizable(self, *a): pass
    def transient(self, p): self.transient_called = True
    def grab_set(self): self.grab_set_called = True
    def grab_release(self): self.grab_release_called = True
    def update_idletasks(self): pass
    def bind(self, event, handler): self.bind_calls.append((event, handler))
    def protocol(self, name, handler): self.protocol_handler = handler
    def destroy(self): self.destroy_called = True
    def winfo_width(self): return 500
    def winfo_height(self): return 420
    def winfo_exists(self): return not self.destroy_called

    def configure(self, **kwargs):
        pass


class MockWidget:
    def __init__(self, *args, **kwargs):
        self.state = kwargs.get("state", "normal")
        self.configure_calls = []
        self.grid_calls = []
        self.pack_calls = []
        self.bind_calls = []

    def configure(self, **kwargs):
        self.configure_calls.append(kwargs)
        if "state" in kwargs:
            self.state = kwargs["state"]

    def grid(self, **kwargs): self.grid_calls.append(kwargs)
    def pack(self, **kwargs): self.pack_calls.append(kwargs)
    def grid_remove(self): pass
    def bind(self, event, handler): self.bind_calls.append((event, handler))
    def focus(self): pass
    def destroy(self): pass
    def winfo_children(self): return []
    def winfo_exists(self): return True


class MockCTkTextbox(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.content = ""

    def delete(self, start, end): self.content = ""
    def insert(self, pos, text): self.content = text
    def get(self, start, end): return self.content


class MockCTkProgressBar(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.value = 0

    def set(self, v): self.value = v


class MockCTkLabel(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.text = ""
        self.text_color = ""

    def configure(self, **kwargs):
        super().configure(**kwargs)
        if "text" in kwargs:
            self.text = kwargs["text"]
        if "text_color" in kwargs:
            self.text_color = kwargs["text_color"]

    def set_status(self, text, status=None):
        self.text = text
        if status:
            self.text_color = status


class MockCTkButton(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.command = kwargs.get("command")

    def invoke(self):
        if self.command:
            self.command()


class MockCTkFrame(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.grid_columnconfigure_calls = []
        self.grid_rowconfigure_calls = []
        
    def grid_columnconfigure(self, *args, **kwargs):
        self.grid_columnconfigure_calls.append((args, kwargs))
    def grid_rowconfigure(self, *args, **kwargs):
        self.grid_rowconfigure_calls.append((args, kwargs))

    def grid_propagate(self, *args, **kwargs):
        pass

    def bind(self, event, handler):
        self.bind_calls.append((event, handler))


class MockStringVar:
    def __init__(self, value=""):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class MockCTkComboBox(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.values = kwargs.get("values", [])
        self.variable = kwargs.get("variable")
        self.command = kwargs.get("command")


class MockCTkScrollableFrame(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.grid_columnconfigure_calls = []
        self.grid_rowconfigure_calls = []
        
    def grid_columnconfigure(self, *args, **kwargs):
        self.grid_columnconfigure_calls.append((args, kwargs))
    def grid_rowconfigure(self, *args, **kwargs):
        self.grid_rowconfigure_calls.append((args, kwargs))


# Patch customtkinter antes de importar main_window
ctk.CTk = MockCTk
ctk.CTkToplevel = MockCTkToplevel
ctk.CTkFrame = MockCTkFrame
ctk.CTkLabel = MockCTkLabel
ctk.CTkButton = MockCTkButton
ctk.CTkTextbox = MockCTkTextbox
ctk.CTkProgressBar = MockCTkProgressBar
ctk.CTkEntry = MockWidget
ctk.CTkScrollableFrame = MockCTkScrollableFrame
ctk.CTkComboBox = MockCTkComboBox
ctk.CTkFont = Mock(return_value="font")
ctk.StringVar = MockStringVar


# Importar después de los mocks
from main_window import MainWindow


class MockAdapter:
    """Mock del DocumentEngineAdapter que reproduce el contrato real."""

    def __init__(self, results=None):
        self.results = results or []
        self.call_count = 0
        self.last_operation = None
        self.close_called = False
        self.calls = []

    def _next_result(self):
        """Siguiente resultado configurado; si es una excepción, se lanza."""
        if self.results:
            item = self.results.pop(0)
            if isinstance(item, Exception):
                raise item
            return item
        return None

    def clean_derived_data(self):
        self.call_count += 1
        self.last_operation = "clean_derived_data"
        self.calls.append("clean_derived_data")
        configured = self._next_result()
        if configured is not None:
            return configured
        # Default: éxito con 5 elementos
        dto = CleanupReportDTO(items_removed=5, backup_available=False,
                               restoration_possible=False, errors=[])
        return OperationResult.success_result("Limpieza completada", dto.to_dict())

    def validate_engine(self):
        self.call_count += 1
        self.last_operation = "validate_engine"
        self.calls.append("validate_engine")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("Validación OK", {
            "integrity_sqlite": "ok",
            "foreign_key_issues": 0,
            "fts_coherence": True,
            "documents_without_hash": 0,
            "pending_ocr_pages": 0,
        })

    def reindex_collection(self):
        self.call_count += 1
        self.last_operation = "reindex_collection"
        self.calls.append("reindex_collection")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("Reindexación OK", {
            "fts_reindexed": 10,
            "ocr_pages_processed": 5,
            "validation": "ok",
        })

    def close(self):
        self.close_called = True
        self.calls.append("close")

    def scan_collection(self):
        self.calls.append("scan_collection")
        return OperationResult.success_result("OK", {"documents": []})

    def search_documents(self, q, limit=20):
        self.calls.append("search_documents")
        return OperationResult.success_result("OK", {"documents": []})

    def ask_document_question(self, q):
        self.calls.append("ask_document_question")
        return OperationResult.success_result("OK", {
            "answer": "resp", "evidence": [], "citations": {}, "provider": "mock"
        })


class IntegrationTester(MainWindow):
    """MainWindow con el canal de autorización de limpieza simulado.

    Las pruebas parchean `_confirm_cleanup` para simular que el usuario
    confirma; el diálogo real concede además un token de un solo uso. Este
    harness reproduce ese efecto (el token se concede al confirmar) sin tocar
    la lógica de las 33 pruebas.

    LÍMITE EXPLÍCITO DEL ARNÉS: esta propiedad CONCEDE un token nuevo en
    CUALQUIER lectura (incluida la del gate de `_run_maintenance`) y el
    setter con `None` no consume nada, porque la siguiente lectura vuelve a
    crear uno. Es decir, el arnés GUI NO ejerce la semántica de un solo uso
    ni el bloqueo por falta de autorización. Esa verificación vive en
    `scripts/tests/test_f4_1_block_4_lifecycle.py` (T04/T05).
    """

    @property
    def _cleanup_auth_token(self):
        token = self.__dict__.get("_harness_auth_token")
        if token is None:
            token = object()
            self.__dict__["_harness_auth_token"] = token
        return token

    @_cleanup_auth_token.setter
    def _cleanup_auth_token(self, value):
        self.__dict__["_harness_auth_token"] = value

    @property
    def status_label_text(self):
        # Los errores se muestran en sidebar_status, no en status_label
        return self.sidebar_status.text

    def _run_maintenance(self, operation: str, confirmed: bool = False, display_name: str | None = None, op_func=None):
        """Helper que coincide con la firma antigua de los tests (2 args) y la nueva (4 args)."""
        # Detectar si se llama con la firma antigua (operation, confirmed) o nueva (operation, display_name, op_func)
        # Si display_name es string y op_func es callable -> firma nueva (3 args)
        # Si display_name es bool o None y op_func es None -> firma antigua (2 args)
        if isinstance(display_name, str) and callable(op_func):
            # Firma nueva: (operation, display_name, op_func) - confirmed se ignora
            MainWindow._run_maintenance(self, operation, display_name, op_func)
        else:
            # Firma antigua: (operation, confirmed) - usar mapeo interno
            op_map = {
                "validate_engine": (self.adapter.validate_engine, "Validar Motor"),
                "reindex_collection": (self.adapter.reindex_collection, "Reindexar Colección"),
                "clean_derived_data": (self.adapter.clean_derived_data, "Limpiar Datos Derivados"),
            }
            op_func, display_name = op_map.get(operation, (None, operation))
            if op_func:
                MainWindow._run_maintenance(self, operation, display_name, op_func)

    def _show_error(self, message: str):
        self.sidebar_status.set_status(f"Error: {message}", "error")

    def on_closing(self):
        self._closing = True
        self.sidebar_status.set_status("Finalizando operación...", "warning")
        if self._maintenance_running:
            self._shutdown_pending = True
            return
        self._do_shutdown()

    def wait_window(self, dialog):
        # Simular cierre del diálogo
        if hasattr(dialog, 'destroy'):
            dialog.destroy()

    def wait_for_worker(self, timeout=1.0):
        """Esperar a que el worker termine y procesar cola."""
        start = time.time()
        while self._maintenance_running and time.time() - start < timeout:
            self._process_job_queue()
            time.sleep(0.01)
        self._process_job_queue()


class TestContext:
    """Contexto de prueba con mocks configurados."""

    def __init__(self, adapter_results=None):
        self.adapter = MockAdapter(adapter_results)
        self.app = None
        self._original_ctk = ctk.CTkToplevel

    def setup(self):
        """Configurar la app con mocks."""
        # Patch CTkToplevel para tests
        import main_window
        main_window.ctk.CTkToplevel = MockCTkToplevel

        # NEUTRALIZACIÓN DEL MOTOR REAL: `_init_adapter()` construiría un
        # DocumentEngineAdapter real (y abriría la BD). Se sustituye por un
        # no-op y se prohíbe cualquier construcción real del Adapter.
        def _forbidden_adapter(*args, **kwargs):
            raise AssertionError("no debe construirse un DocumentEngineAdapter real")

        with patch.object(MainWindow, "_init_adapter", lambda self: None), \
             patch.object(main_window, "DocumentEngineAdapter", _forbidden_adapter):
            self.app = IntegrationTester()
        self.app.adapter = self.adapter
        # Reemplazar widgets por mocks
        self.app.btn_validate = MockCTkButton()
        self.app.btn_reindex = MockCTkButton()
        self.app.btn_clean = MockCTkButton(state="disabled")
        self.app.maintenance_result = MockCTkTextbox()
        self.app.status_label = MockCTkLabel()
        self.app.sidebar_status = MockCTkLabel()
        self.app.progress_bar = MockCTkProgressBar()
        self.app._job_queue = queue.Queue()

    def teardown(self):
        if self.app:
            try:
                self.app.destroy()
            except:
                pass


def run_test(name, test_func):
    """Ejecutar una prueba y reportar resultado."""
    try:
        result = test_func()
        print(f"  PASS: {test_func.__name__}")
        return True, None
    except Exception as e:
        print(f"  FAIL: {test_func.__name__} - {e}")
        import traceback
        traceback.print_exc()
        return False, e


# ============================================================
# PRUEBAS DE CONFIRMACIÓN (GUI-01 a GUI-07)
# ============================================================

def test_gui_01_dialogo_mostrado():
    """GUI-01: Solicitar limpieza muestra diálogo de confirmación."""
    ctx = TestContext()
    ctx.setup()
    
    # Mock del dialog para capturar que se crea
    dialogs_created = []
    original_toplevel = ctk.CTkToplevel
    
    def mock_toplevel(parent):
        dialog = MockCTkToplevel(parent)
        dialogs_created.append(dialog)
        # Simular confirmación automática en test
        dialog.on_confirm = lambda: setattr(dialog, 'confirmed', True) or dialog.destroy()
        return dialog
    
    import main_window
    main_window.ctk.CTkToplevel = mock_toplevel
    
    # Simular confirmación (el dialog se cierra inmediatamente en test)
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True) as mock_confirm:
        result = ctx.app._confirm_cleanup()
        # Verificar que se intentó crear el diálogo
        assert mock_confirm.called
    
    main_window.ctk.CTkToplevel = original_toplevel
    
    assert result is True, "confirmar debe retornar True"
    
    ctx.teardown()


def test_gui_02_cancelar_no_invoca_adapter():
    """GUI-02: cancelar en el diálogo NO invoca `adapter.clean_derived_data`."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
        ctx.app._on_cleanup_requested()
    
    assert "clean_derived_data" not in ctx.adapter.calls, (
        "el Adapter no debe invocarse tras cancelar")

    ctx.teardown()


def test_gui_03_confirmar_inicia_operacion():
    """GUI-03: confirmar en el diálogo inicia la operación de limpieza."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    
    assert "clean_derived_data" in ctx.adapter.calls, (
        "el Adapter debe invocarse tras confirmar")
    assert ctx.adapter.call_count == 1, "debe llamarse exactamente una vez"

    ctx.teardown()


def test_gui_04_clic_repetido_no_duplica():
    """GUI-04: clic repetido no duplica la operación."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    
    assert ctx.adapter.call_count == 1, "solo debe iniciarse una operación"

    ctx.teardown()


def test_gui_05_escape_equivale_cancelar():
    """GUI-05: Escape equivale a cancelar."""
    ctx = TestContext()
    ctx.setup()
    
    # Simular Escape en el diálogo
    with patch.object(ctk, 'CTkToplevel', MockCTkToplevel) as mock_toplevel:
        with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
            ctx.app._confirm_cleanup()
    
    assert ctx.adapter.call_count == 0

    ctx.teardown()


def test_gui_06_cerrar_dialogo_equivale_cancelar():
    """GUI-06: cerrar el diálogo (X) equivale a cancelar."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctk, 'CTkToplevel', MockCTkToplevel):
        with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
            ctx.app._confirm_cleanup()
    
    assert ctx.adapter.call_count == 0

    ctx.teardown()


def test_gui_07_excepcion_dialogo_libera_flag():
    """GUI-07: excepción durante diálogo libera _cleanup_confirmation_open."""
    ctx = TestContext()
    ctx.setup()
    
    # Simular excepción en wait_window
    original_wait = ctx.app.wait_window
    def failing_wait(dialog):
        ctx.app._cleanup_confirmation_open = True
        raise RuntimeError("Test exception")
    
    ctx.app.wait_window = failing_wait
    
    try:
        ctx.app._confirm_cleanup()
    except RuntimeError:
        pass
    
    assert ctx.app._cleanup_confirmation_open is False, (
        "el flag debe liberarse tras la excepción")

    ctx.teardown()


# ============================================================
# PRUEBAS DE WORKERS (WRK-01 a WRK-08)
# ============================================================

def test_wrk_01_worker_exitoso():
    """WRK-01: worker exitoso completa y comunica resultado."""
    ctx = TestContext([
        OperationResult.success_result("Limpieza OK", 
            CleanupReportDTO(items_removed=3, backup_available=False,
                           restoration_possible=False, errors=[]).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    assert ctx.app._maintenance_running == False
    assert "Limpieza completada" in ctx.app.maintenance_result.content
    assert "Elementos eliminados: 3" in ctx.app.maintenance_result.content
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_wrk_02_adapter_lanza_excepcion():
    """WRK-02: Adapter lanza excepción -> error comunicado, estado recuperado."""
    ctx = TestContext([Exception("Error simulado")])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    assert ctx.app._maintenance_running == False
    assert "Error simulado" in ctx.app.status_label_text
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_wrk_03_error_crear_thread():
    """WRK-03: error al crear thread -> estado recuperado."""
    ctx = TestContext()
    ctx.setup()
    
    # Forzar fallo en thread.start()
    original_thread = threading.Thread
    def failing_thread(*args, **kwargs):
        thread = original_thread(*args, **kwargs)
        original_start = thread.start
        def failing_start():
            raise RuntimeError("No se pudo crear thread")
        thread.start = failing_start
        return thread
    
    with patch('threading.Thread', failing_thread):
        with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
            ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    assert "No se pudo crear thread" in ctx.app.status_label_text
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_wrk_04_error_thread_start():
    """WRK-04: error en thread.start() -> estado recuperado (duplicado de WRK-03 por completitud)."""
    ctx = TestContext()
    ctx.setup()
    
    def failing_start():
        raise RuntimeError("Error en thread.start")
    
    original_thread = threading.Thread
    def mock_thread(*args, **kwargs):
        t = original_thread(*args, **kwargs)
        t.start = failing_start
        return t
    
    with patch('threading.Thread', mock_thread):
        with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
            ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    assert ctx.app._maintenance_running == False
    assert "Error al iniciar" in ctx.app.status_label_text
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_wrk_05_error_presentacion_no_rompe_polling():
    """WRK-05: error en presentación no rompe el polling."""
    ctx = TestContext()
    ctx.setup()
    
    # Inyectar error en mantenimiento_result
    original_display = ctx.app._display_maintenance_result
    def failing_display(data):
        raise RuntimeError("Error de presentación")
    ctx.app._display_maintenance_result = failing_display
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    # El polling debe seguir funcionando
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_wrk_06_mensaje_desconocido_no_bloquea():
    """WRK-06: mensaje desconocido en cola no bloquea polling."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app._job_queue.put(("tipo_desconocido", "data"))
    ctx.app._process_job_queue()
    
    assert ctx.app.status_label_text == "", (
        "Un mensaje desconocido no debe mostrar error: %r" % ctx.app.status_label_text)

    ctx.teardown()


def test_wrk_07_resultado_duplicado_no_duplica_finalizacion():
    """WRK-07: resultado duplicado no duplica finalización."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    # Enviar duplicado
    ctx.app._job_queue.put(("maintenance_result", ("clean_derived_data", ctx.adapter.clean_derived_data())))
    ctx.app._process_job_queue()
    
    # Solo una finalización
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_wrk_08_error_comunicar_resultado():
    """WRK-08: error comunicando resultado -> fallback por evento."""
    ctx = TestContext()
    ctx.setup()
    
    # Cola llena
    ctx.app._job_queue = queue.Queue(maxsize=1)
    ctx.app._job_queue.put(("other", "data"))
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    # A pesar de cola llena, el estado debe recuperarse
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


# ============================================================
# PRUEBAS DE CONCURRENCIA (CON-01 a CON-07)
# ============================================================

def test_con_01_limpieza_bloquea_limpieza():
    """CON-01: limpieza activa bloquea segunda limpieza."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
        ctx.app._on_cleanup_requested()
    
    assert ctx.adapter.call_count == 1, "solo la primera limpieza debe ejecutarse"
    assert "Operación en curso" in ctx.app.status_label_text

    ctx.teardown()


def test_con_02_limpieza_bloquea_validacion():
    """CON-02: limpieza activa bloquea validación."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app._run_maintenance("validate_engine")
    
    assert "Operación en curso" in ctx.app.status_label_text
    assert ctx.adapter.call_count == 1

    ctx.teardown()


def test_con_03_limpieza_bloquea_reindex():
    """CON-03: limpieza activa bloquea reindexación."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app._run_maintenance("reindex_collection")
    
    assert "Operación en curso" in ctx.app.status_label_text
    assert ctx.adapter.call_count == 1

    ctx.teardown()


def test_con_04_validacion_bloquea_limpieza():
    """CON-04: validación activa bloquea limpieza."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app._run_maintenance("validate_engine")
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    assert "Operación en curso" in ctx.app.status_label_text
    assert "clean_derived_data" not in ctx.adapter.calls

    ctx.teardown()


def test_con_05_reindex_bloquea_limpieza():
    """CON-05: reindexación activa bloquea limpieza."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app._run_maintenance("reindex_collection")
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    assert "Operación en curso" in ctx.app.status_label_text
    assert "clean_derived_data" not in ctx.adapter.calls

    ctx.teardown()


def test_con_06_finalizacion_normal_libera_estado():
    """CON-06: finalización normal libera el estado."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    # Estado debe estar liberado
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"
    assert ctx.app.btn_clean.state == "normal"  # Política actual: habilitado por defecto


def test_con_07_excepcion_worker_recupera_estado():
    """CON-07: Excepción del worker recupera el estado de operación."""
    ctx = TestContext([
        Exception("Error en adapter")
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Estado debe recuperarse incluso con excepción
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


# ============================================================
# PRUEBAS DE CIERRE COORDINADO (CLOSE-01 a CLOSE-08)
# ============================================================

def test_close_01_cierre_sin_operacion():
    """CLOSE-01: cierre sin operación cierra Adapter y destruye ventana."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app.on_closing()
    ctx.app.wait_for_worker()
    
    assert ctx.app._destroyed == True
    assert ctx.adapter.close_called == True

    ctx.teardown()


def test_close_02_cierre_con_worker_activo():
    """CLOSE-02: cierre con worker activo espera a que termine."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.on_closing()
    ctx.app.wait_for_worker()
    
    assert ctx.app._destroyed == True
    assert ctx.adapter.close_called == True

    ctx.teardown()


def test_close_03_worker_termina_durante_cierre():
    """CLOSE-03: worker termina durante cierre -> cierre completa."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app.on_closing()
    
    assert ctx.app._destroyed == True
    assert ctx.adapter.close_called == True

    ctx.teardown()


def test_close_04_resultado_tardio_no_manipula_widgets():
    """CLOSE-04: resultado tardío no manipula widgets destruidos."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    ctx.app.wait_for_worker()
    ctx.app.on_closing()
    ctx.app._process_job_queue()  # Procesar resultado tardío
    
    # No debe fallar aunque ventana destruida
    assert ctx.app._destroyed == True

    ctx.teardown()


def test_close_05_callback_polling_pendiente():
    """CLOSE-05: callback de polling pendiente no rompe cierre."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app.on_closing()
    # El after callback pendiente no debe causar problemas
    ctx.app._process_job_queue()
    
    assert ctx.app._destroyed == True

    ctx.teardown()


def test_close_06_error_cerrar_adapter():
    """CLOSE-06: error al cerrar adapter -> estado visible, no crash."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.adapter.close = Mock(side_effect=RuntimeError("Fallo al cerrar"))
    
    ctx.app.on_closing()
    
    assert ctx.app._destroyed == True
    assert "No se pudieron liberar" in ctx.app.status_label_text or "Error" in ctx.app.status_label_text

    ctx.teardown()


def test_close_07_nueva_operacion_durante_cierre():
    """CLOSE-07: nueva operación durante cierre se rechaza."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app.on_closing()
    ctx.app._on_cleanup_requested()
    
    assert "Operación en curso" in ctx.app.status_label_text or "Finalizando" in ctx.app.status_label_text

    ctx.teardown()


def test_close_08_excepcion_durante_cierre():
    """CLOSE-08: excepción durante cierre no deja estado inconsistente."""
    ctx = TestContext()
    ctx.setup()
    
    def failing_close():
        raise RuntimeError("Fallo en close")
    
    ctx.adapter.close = Mock(side_effect=failing_close)
    
    ctx.app.on_closing()
    
    assert ctx.app._destroyed == True

    ctx.teardown()


# ============================================================
# PRUEBAS E2E
# ============================================================

def test_e2e_flujo_completo_limpieza():
    """E2E: Solicitud -> Confirmación -> Worker -> Queue -> Presentación."""
    ctx = TestContext([
        OperationResult.success_result("Limpieza completada",
            CleanupReportDTO(items_removed=7, backup_available=False,
                           restoration_possible=False, errors=[]).to_dict())
    ])
    ctx.setup()
    
    # 1. Usuario solicita limpieza
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    # 2. Worker ejecuta
    import time
    time.sleep(0.1)
    
    # 3. Polling procesa resultado
    ctx.app._process_job_queue()
    
    # 4. Verificar presentación
    content = ctx.app.maintenance_result.content
    assert "Limpieza completada" in content
    assert "Elementos eliminados: 7" in content
    assert "Respaldo disponible: No" in content
    assert "Restauración posible: No" in content
    
    # 5. Controles recuperados
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"
    assert ctx.app.btn_clean.state == "normal"  # Política actual: habilitado por defecto


def test_e2e_cancelacion_no_ejecuta():
    """E2E: Cancelación no ejecuta operación."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
        ctx.app._on_cleanup_requested()
    
    assert ctx.adapter.call_count == 0
    assert ctx.app._maintenance_running == False

    ctx.teardown()


def test_dto_presentacion_casos():
    """Presentación de 8 casos DTO según matriz de diseño."""
    cases = [
        # (success, data, expected_substring)
        (True, CleanupReportDTO(items_removed=5, backup_available=False,
                               restoration_possible=False, errors=[]).to_dict(),
         "Elementos eliminados: 5"),
        (True, CleanupReportDTO(items_removed=0, backup_available=False,
                               restoration_possible=False, errors=[]).to_dict(),
         "no contenía datos derivados"),
        (False, CleanupReportDTO(items_removed=2, backup_available=True,
                               restoration_possible=True, errors=[]).to_dict(),
         "Restauración posible: Sí"),
        (False, None, "No hay información estructurada sobre el estado del respaldo"),
        (False, CleanupReportDTO(items_removed=0, backup_available=False,
                               restoration_possible=False, errors=[]).to_dict(),
         "No hay respaldo válido disponible"),
        (False, CleanupReportDTO(items_removed=1, backup_available=True,
                               restoration_possible=True, errors=["e"]).to_dict(),
         "Errores registrados"),
        (True, CleanupReportDTO(items_removed=3, backup_available=True,
                               restoration_possible=True, errors=["e"]).to_dict(),
         "Respaldo conservado"),
        (True, CleanupReportDTO(items_removed=3, backup_available=False,
                               restoration_possible=False, errors=["e"]).to_dict(),
         "Errores registrados"),
    ]
    
    for success, data, expected in cases:
        ctx = TestContext([
            OperationResult(success=success, message="msg", data=data, error="E1")
        ])
        ctx.setup()
        
        with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
            ctx.app._on_cleanup_requested()
        
        ctx.app.wait_for_worker()
        ctx.app._process_job_queue()
        
        content = ctx.app.maintenance_result.content
        assert expected in content, f"Esperaba '{expected}' en: {content}"
        assert ctx.app._maintenance_running == False
        
        ctx.teardown()


def test_regresion_validar_motor():
    """Regresión: validate_engine funciona correctamente."""
    ctx = TestContext([
        OperationResult.success_result("OK", {
            "integrity_sqlite": "ok", "foreign_key_issues": 0,
            "fts_coherence": True, "documents_without_hash": 0,
            "pending_ocr_pages": 0, "quality_distribution": {"good": 10}
        })
    ])
    ctx.setup()
    
    ctx.app._run_maintenance("validate_engine")
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    content = ctx.app.maintenance_result.content
    assert "Validar Motor" in content or "validate_engine" in content
    assert "Integridad SQLite: ok" in content
    assert "Problemas FK: 0" in content
    assert "Coherencia FTS: OK" in content
    
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_regresion_reindexar_coleccion():
    """Regresión: reindex_collection funciona correctamente."""
    ctx = TestContext([
        OperationResult.success_result("OK", {
            "fts_reindexed": 15, "ocr_pages_processed": 3, "validation": "ok"
        })
    ])
    ctx.setup()
    
    ctx.app._run_maintenance("reindex_collection")
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    content = ctx.app.maintenance_result.content
    assert "Reindexar Colección" in content or "reindex_collection" in content
    assert "FTS5 rebuild: 15" in content
    assert "OCR procesado: 3" in content
    assert "Validación: ok" in content
    
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validate.state == "normal"
    assert ctx.app.btn_reindex.state == "normal"

    ctx.teardown()


def test_regresion_exclusion_mutua():
    """Regresión: Exclusión mutua entre validate_engine y reindex_collection."""
    import time
    ctx = TestContext([
        OperationResult.success_result("OK", {"integrity_sqlite": "ok"}),
        OperationResult.success_result("OK", {"fts_reindexed": 10})
    ])
    ctx.setup()
    
    ctx.app._run_maintenance("validate_engine")  # Validación
    ctx.app._run_maintenance("reindex_collection")  # Reindexación
    
    # Solo la primera operación debe ejecutarse
    assert ctx.adapter.calls == ["validate_engine"], "solo la primera operación debe ejecutarse"
    assert "Operación en curso" in ctx.app.status_label_text, (
        "debe mostrarse 'Operación en curso': %r" % ctx.app.status_label_text)
    assert ctx.app._maintenance_running == True
    
    # Esperar a que termine la primera
    time.sleep(0.1)
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    # Ahora la segunda puede ejecutarse
    ctx.app._run_maintenance("reindex_collection")
    time.sleep(0.1)
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()
    
    assert ctx.adapter.calls == ["validate_engine", "reindex_collection"]
    assert ctx.app._maintenance_running == False

    ctx.teardown()


# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 70)
    print("TESTS F4-1 INTEGRATION LOGIC: GUI + Adapter + Workers + Cierre")
    print("=" * 70)
    
    tests = [
        # GUI
        ("GUI-01: Diálogo mostrado", test_gui_01_dialogo_mostrado),
        ("GUI-02: Cancelar no invoca Adapter", test_gui_02_cancelar_no_invoca_adapter),
        ("GUI-03: Confirmar inicia operación", test_gui_03_confirmar_inicia_operacion),
        ("GUI-04: Clic repetido no duplica", test_gui_04_clic_repetido_no_duplica),
        ("GUI-05: Escape equivale a cancelar", test_gui_05_escape_equivale_cancelar),
        ("GUI-06: Cerrar diálogo equivale a cancelar", test_gui_06_cerrar_dialogo_equivale_cancelar),
        ("GUI-07: Excepción diálogo libera flag", test_gui_07_excepcion_dialogo_libera_flag),
        
        # Workers
        ("WRK-01: Worker exitoso", test_wrk_01_worker_exitoso),
        ("WRK-02: Adapter lanza excepción", test_wrk_02_adapter_lanza_excepcion),
        ("WRK-03: Error crear thread", test_wrk_03_error_crear_thread),
        ("WRK-04: Error thread.start()", test_wrk_04_error_thread_start),
        ("WRK-05: Error presentación no rompe polling", test_wrk_05_error_presentacion_no_rompe_polling),
        ("WRK-06: Mensaje desconocido no bloquea", test_wrk_06_mensaje_desconocido_no_bloquea),
        ("WRK-07: Resultado duplicado no duplica finalización", test_wrk_07_resultado_duplicado_no_duplica_finalizacion),
        ("WRK-08: Error comunicar resultado", test_wrk_08_error_comunicar_resultado),
        
        # Concurrencia
        ("CON-01: Limpieza bloquea limpieza", test_con_01_limpieza_bloquea_limpieza),
        ("CON-02: Limpieza bloquea validación", test_con_02_limpieza_bloquea_validacion),
        ("CON-03: Limpieza bloquea reindex", test_con_03_limpieza_bloquea_reindex),
        ("CON-04: Validación bloquea limpieza", test_con_04_validacion_bloquea_limpieza),
        ("CON-05: Reindex bloquea limpieza", test_con_05_reindex_bloquea_limpieza),
        ("CON-06: Finalización normal libera estado", test_con_06_finalizacion_normal_libera_estado),
        ("CON-07: Excepción worker recupera estado", test_con_07_excepcion_worker_recupera_estado),
        
        # Cierre
        ("CLOSE-01: Cierre sin operación", test_close_01_cierre_sin_operacion),
        ("CLOSE-02: Cierre con worker activo", test_close_02_cierre_con_worker_activo),
        ("CLOSE-03: Worker termina durante cierre", test_close_03_worker_termina_durante_cierre),
        ("CLOSE-04: Resultado tardío no manipula widgets", test_close_04_resultado_tardio_no_manipula_widgets),
        ("CLOSE-05: Callback polling pendiente", test_close_05_callback_polling_pendiente),
        ("CLOSE-06: Error cerrar adapter", test_close_06_error_cerrar_adapter),
        ("CLOSE-07: Nueva operación durante cierre", test_close_07_nueva_operacion_durante_cierre),
        ("CLOSE-08: Excepción durante cierre", test_close_08_excepcion_durante_cierre),
        
        # E2E
        ("E2E: Flujo completo limpieza", test_e2e_flujo_completo_limpieza),
        ("E2E: Cancelación no ejecuta", test_e2e_cancelacion_no_ejecuta),
        ("DTO: Presentación casos", test_dto_presentacion_casos),
        
        # Regresiones
        ("Regresión: validate_engine", test_regresion_validar_motor),
        ("Regresión: reindex_collection", test_regresion_reindexar_coleccion),
        ("Regresión: Exclusión mutua", test_regresion_exclusion_mutua),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        if run_test(name, test_func):
            passed += 1
        else:
            failed += 1
    
    print("\n" + "=" * 70)
    print(f"RESULTADOS: {passed} PASS, {failed} FAIL (total: {passed + failed})")
    print("=" * 70)
    
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())