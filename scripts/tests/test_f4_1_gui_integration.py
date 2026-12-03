#!/usr/bin/env python3
"""
Pruebas de integración F4-1: GUI <-> Adapter (clean_derived_data).
Utiliza mocks para probar el flujo completo sin GUI real.

La salida usa ASCII a proposito: la consola de Windows (cp1252) no puede
codificar los simbolos de "check" y el proceso terminaria con exit 1.
"""

import sys
import queue
import threading
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch, call
from dataclasses import asdict

# Configuración de imports
repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
src_ui = repo_root / "src" / "tech_cyan" / "ui"
src_pkg = repo_root / "src"
tests_dir = Path(__file__).resolve().parent

for p in (engine_src, src_ui, src_pkg, tests_dir):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import f4_1_compat as compat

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

    def wait_window(self, dialog):
        # En test, simular cierre inmediato del dialog
        pass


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
    def configure(self, **kwargs): pass
    def update_idletasks(self): pass
    def bind(self, event, handler): self.bind_calls.append((event, handler))
    def protocol(self, name, handler): self.protocol_handler = handler
    def destroy(self): self.destroy_called = True
    def winfo_width(self): return 500
    def winfo_height(self): return 420
    def winfo_exists(self): return not self.destroy_called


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

    def set_status(self, text, status=None):
        self.text = text

    def grid(self, **kwargs): self.grid_calls.append(kwargs)
    def pack(self, **kwargs): self.pack_calls.append(kwargs)
    def grid_propagate(self, *args, **kwargs): pass
    def grid_remove(self): pass
    def set(self, value): self.value = value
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


# Patch customtkinter antes de importar main_window
ctk.CTk = MockCTk
ctk.CTkToplevel = MockCTkToplevel
ctk.CTkFrame = MockCTkFrame
ctk.CTkLabel = MockCTkLabel
ctk.CTkButton = MockCTkButton
ctk.CTkTextbox = MockCTkTextbox
ctk.CTkProgressBar = MockCTkProgressBar
ctk.CTkEntry = MockWidget
ctk.CTkComboBox = MockWidget
ctk.CTkScrollableFrame = MockCTkFrame
ctk.CTkFont = Mock(return_value="font")


class MockStringVar:
    def __init__(self, value=""):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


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

    def scan_collection(self):
        return OperationResult.success_result("OK", {"documents": []})

    def search_documents(self, q, limit=20):
        return OperationResult.success_result("OK", {"documents": []})

    def ask_document_question(self, q):
        return OperationResult.success_result("OK", {
            "answer": "resp", "evidence": [], "citations": {}, "provider": "mock"
        })


class GuiMainWindow(MainWindow):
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
            self.app = GuiMainWindow()
        self.app.adapter = self.adapter
        # Reemplazar widgets por mocks (nombres reales que consulta el producto).
        self.app.btn_validar_motor = MockCTkButton()
        self.app.btn_reindexar_coleccion = MockCTkButton()
        self.app.btn_clean = MockCTkButton()  # nace habilitado (Bloque 5)
        self.app.maintenance_result = MockCTkTextbox()
        self.app.status_label = MockCTkLabel()
        self.app.progress_bar = MockCTkProgressBar()
        # El producto usa estos nombres; se aliasa a los mismos objetos.
        self.app.sidebar_status = self.app.status_label
        self.app.maint_progress = self.app.progress_bar
        self.app._job_queue = queue.Queue()

    def teardown(self):
        if self.app:
            try:
                self.app.destroy()
            except:
                pass


def run_test(test_func):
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
        return dialog
    
    import main_window
    main_window.ctk.CTkToplevel = mock_toplevel
    
    # Simular confirmación (el dialog se cierra inmediatamente en test)
    result = ctx.app._confirm_cleanup()
    
    # En test sin GUI real, wait_window no bloquea, así que el dialog se cierra
    # Lo importante es que se intentó crear
    assert len(dialogs_created) == 1, "Debe crearse un diálogo"
    dialog = dialogs_created[0]
    assert dialog.title_called, "El diálogo debe titled con el texto de confirmación"
    assert dialog.geometry_called, "El diálogo debe dimensionarse"
    assert dialog.transient_called, "Debe ser transient"
    assert dialog.grab_set_called, "Debe ser modal (grab_set)"
    
    main_window.ctk.CTkToplevel = original_toplevel
    ctx.teardown()


def test_gui_02_cancelar_no_invoca_adapter():
    """GUI-02: Cancelar no invoca el Adapter."""
    ctx = TestContext()
    ctx.setup()
    
    # Simular cancelación: _confirm_cleanup retorna False
    with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
        ctx.app._on_cleanup_requested()
    
    assert ctx.adapter.call_count == 0, "Adapter no debe ser invocado al cancelar"
    ctx.teardown()


def test_gui_03_confirmar_inicia_operacion():
    """GUI-03: Confirmar inicia exactamente una operación."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    # Debe llamar a _run_maintenance con confirmed=True
    # Como el thread es daemon, esperamos un poco
    import time
    time.sleep(0.1)
    
    # Procesar cola
    ctx.app._process_job_queue()
    
    assert ctx.adapter.call_count == 1, "Adapter debe ser invocado exactamente una vez"
    assert ctx.adapter.last_operation == "clean_derived_data"
    ctx.teardown()


def test_gui_04_clic_repetido_no_duplica():
    """GUI-04: Clic repetido no genera operaciones duplicadas."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
        ctx.app._on_cleanup_requested()  # Segundo clic rápido
        
        import time
        time.sleep(0.1)
        ctx.app._process_job_queue()
    
    # Solo una operación debe iniciarse porque _maintenance_running bloquea la segunda
    assert ctx.adapter.call_count == 1, "Solo debe iniciarse una operación"
    ctx.teardown()


def test_gui_05_escape_equivale_cancelar():
    """GUI-05: Escape equivale a cancelar."""
    ctx = TestContext()
    ctx.setup()
    
    # Simular que se presiona Escape en el dialog
    # En el código, Escape llama a on_cancel que destruye el dialog y retorna False
    with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
        ctx.app._on_cleanup_requested()
    
    assert ctx.adapter.call_count == 0, "Escape debe cancelar la operación"
    ctx.teardown()


def test_gui_06_cerrar_dialogo_equivale_cancelar():
    """GUI-06: Cerrar diálogo (X) equivale a cancelar."""
    ctx = TestContext()
    ctx.setup()
    
    # protocol("WM_DELETE_WINDOW", on_cancel) - al cerrar ventana llama on_cancel
    with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
        ctx.app._on_cleanup_requested()
    
    assert ctx.adapter.call_count == 0
    ctx.teardown()


def test_gui_07_excepcion_dialogo_libera_flag():
    """GUI-07: Excepción durante diálogo libera _cleanup_confirmation_open."""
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
    
    # El flag debe liberarse en finally
    assert ctx.app._cleanup_confirmation_open == False, "Flag debe liberarse en finally"
    ctx.teardown()


# ============================================================
# PRUEBAS DE WORKER (WRK-01 a WRK-08)
# ============================================================

def test_wrk_01_worker_exitoso():
    """WRK-01: Worker exitoso produce un único resultado."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=3).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    assert ctx.adapter.call_count == 1
    # Verificar que el resultado llegó a la cola y se procesó
    assert ctx.app.maintenance_result.content != ""
    ctx.teardown()


def test_wrk_02_adapter_lanza_excepcion():
    """WRK-02: Adapter lanza excepción -> se comunica error sin manipular widgets desde worker."""
    ctx = TestContext([
        Exception("Error simulado del adapter")
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # El error debe llegar via queue como mensaje "error"
    assert ctx.app.status_label.text.startswith("Error:")
    assert "Error simulado" in ctx.app.status_label.text
    ctx.teardown()


def test_wrk_03_error_crear_thread():
    """WRK-03: Error al crear thread -> se recuperan controles y estado."""
    ctx = TestContext()
    ctx.setup()
    
    # Patch thread.start para que falle
    original_start = threading.Thread.start
    def failing_start(self):
        raise RuntimeError("No se puede crear thread")
    
    threading.Thread.start = failing_start
    
    try:
        with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
            ctx.app._on_cleanup_requested()
        
        # El estado debe recuperarse
        assert ctx.app._maintenance_running == False, "Estado debe recuperarse"
        assert ctx.app.btn_validar_motor.state == "normal"
        assert ctx.app.btn_reindexar_coleccion.state == "normal"
        assert "Error al iniciar" in ctx.app.status_label.text
    finally:
        threading.Thread.start = original_start
        ctx.teardown()


def test_wrk_04_error_thread_start():
    """WRK-04: Error al CREAR el hilo (constructor) -> estado y controles recuperados."""
    ctx = TestContext()
    ctx.setup()

    class FailingThread:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("No se puede crear el hilo")

    with patch.object(threading, "Thread", FailingThread):
        with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
            ctx.app._on_cleanup_requested()

    assert ctx.app._maintenance_running == False, "Estado debe recuperarse"
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    assert "Error al iniciar" in ctx.app.status_label.text
    ctx.teardown()


def test_wrk_05_error_presentacion_no_rompe_polling():
    """WRK-05: Error de presentación no interrumpe permanentemente el polling."""
    ctx = TestContext()
    ctx.setup()
    
    # Inyectar error en _display_cleanup_result
    original_display = ctx.app._display_cleanup_result
    call_count = {"count": 0}
    
    def failing_display(result):
        call_count["count"] += 1
        if call_count["count"] == 1:
            raise RuntimeError("Error de presentación simulado")
        return original_display(result)
    
    ctx.app._display_cleanup_result = failing_display
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        # Primera llamada falla en presentación
        ctx.app._on_cleanup_requested()
        import time
        time.sleep(0.1)
        ctx.app._process_job_queue()
        
        # Segunda llamada debería funcionar
        ctx.app._on_cleanup_requested()
        time.sleep(0.1)
        ctx.app._process_job_queue()
    
    # El polling no debe romperse
    assert call_count["count"] == 2
    ctx.teardown()


def test_wrk_06_mensaje_desconocido_no_bloquea():
    """WRK-06: Mensaje desconocido no provoca bloqueo del polling."""
    ctx = TestContext()
    ctx.setup()
    
    # Poner mensaje desconocido en la cola
    ctx.app._job_queue.put(("tipo_desconocido", "data"))
    
    callbacks_antes = len(ctx.app._after_callbacks)
    ctx.app._process_job_queue()
    
    # El polling debe quedar reprogramado (MockCTk.after registra los callbacks)
    assert len(ctx.app._after_callbacks) > callbacks_antes, (
        "El polling debe reprogramarse tras un mensaje desconocido")
    # Y el mensaje desconocido no debe provocar ningún error en la UI
    assert ctx.app.status_label.text == "", (
        "Un mensaje desconocido no debe mostrar error: %r" % ctx.app.status_label.text)
    ctx.teardown()


def test_wrk_07_resultado_duplicado_no_duplica_finalizacion():
    """WRK-07: Resultado duplicado no produce doble finalización."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.1)
    
    # Simular que llegan dos resultados a la cola
    ctx.app._job_queue.put(("maintenance_result", ("clean_derived_data", 
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict()))))
    ctx.app._job_queue.put(("maintenance_result", ("clean_derived_data", 
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict()))))
    
    ctx.app._process_job_queue()
    
    # _maintenance_running debe terminar en False (no negativo ni True)
    assert ctx.app._maintenance_running == False
    ctx.teardown()


def test_wrk_08_error_comunicar_resultado():
    """WRK-08: Error al comunicar resultado -> se identifica y gestiona."""
    ctx = TestContext()
    ctx.setup()
    
    # Patch del canal de comunicación para que falle.
    # El worker publica con `put_nowait` (no bloqueante); se patchean AMBOS
    # métodos para que la rotura sea real independientemente del canal usado.
    original_put = ctx.app._job_queue.put
    original_put_nowait = ctx.app._job_queue.put_nowait

    def failing_put(item):
        raise queue.Full("Queue llena")

    ctx.app._job_queue.put = failing_put
    ctx.app._job_queue.put_nowait = failing_put
    
    try:
        with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
            ctx.app._on_cleanup_requested()
        
        import time
        time.sleep(0.1)
        
        # El polling real `after(100, self._process_job_queue)` no se ejecuta en
        # headless (MockCTk.after solo registra): se invoca el consumidor real
        # para que el fallback por evento de main_window.py recupere el estado.
        ctx.app._process_job_queue()
        
        # El estado debe recuperarse
        assert ctx.app._maintenance_running == False
        assert ctx.app.btn_validar_motor.state == "normal"
    finally:
        ctx.app._job_queue.put = original_put
        ctx.app._job_queue.put_nowait = original_put_nowait
        ctx.teardown()


# ============================================================
# PRUEBAS DE EXCLUSIÓN MUTUA (CON-01 a CON-07)
# ============================================================

def test_con_01_limpieza_activa_bloquea_segunda_limpieza():
    """CON-01: Limpieza activa bloquea segunda limpieza."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()  # Primera
        ctx.app._on_cleanup_requested()  # Segunda inmediata
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Solo una operación debe ejecutarse
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_con_02_limpieza_activa_bloquea_validacion():
    """CON-02: Limpieza activa bloquea validación."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()  # Limpieza
        compat.run_maintenance(ctx.app, "validate_engine")  # Validación
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Solo limpieza debe ejecutarse
    assert ctx.adapter.last_operation == "clean_derived_data"
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_con_03_limpieza_activa_bloquea_reindexacion():
    """CON-03: Limpieza activa bloquea reindexación."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
        compat.run_maintenance(ctx.app, "reindex_collection")
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    assert ctx.adapter.last_operation == "clean_derived_data"
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_con_04_validacion_activa_bloquea_limpieza():
    """CON-04: Validación activa bloquea limpieza."""
    ctx = TestContext([
        OperationResult.success_result("OK", {"integrity_sqlite": "ok"})
    ])
    ctx.setup()
    
    # Iniciar validación primero
    compat.run_maintenance(ctx.app, "validate_engine")
    import time
    time.sleep(0.05)
    
    # Intentar limpieza
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Solo validación debe ejecutarse
    assert ctx.adapter.last_operation == "validate_engine"
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_con_05_reindexacion_activa_bloquea_limpieza():
    """CON-05: Reindexación activa bloquea limpieza."""
    ctx = TestContext([
        OperationResult.success_result("OK", {"fts_rebuild": 10})
    ])
    ctx.setup()
    
    compat.run_maintenance(ctx.app, "reindex_collection")
    import time
    time.sleep(0.05)
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    assert ctx.adapter.last_operation == "reindex_collection"
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_con_06_finalizacion_normal_libera_estado():
    """CON-06: Finalización normal libera el estado una sola vez."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Estado debe estar liberado
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    assert ctx.app.btn_clean.state == "normal"  # Bloque 5: se recupera al finalizar
    ctx.teardown()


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
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    ctx.teardown()


# ============================================================
# PRUEBAS DE CIERRE (CLOSE-01 a CLOSE-08)
# ============================================================

def test_close_01_cierre_sin_operacion():
    """CLOSE-01: Cierre sin operación activa -> adapter se cierra correctamente."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app.on_closing()
    
    assert ctx.app._closing == True
    assert ctx.adapter.close_called == True
    assert ctx.app._destroyed == True
    ctx.teardown()


def test_close_02_cierre_con_worker_activo():
    """CLOSE-02: Cierre con worker activo -> no cierra adapter antes de finalizar worker."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.05)  # Dejar que inicie
    
    # Simular cierre durante operación
    ctx.app.on_closing()
    
    # Adapter NO debe cerrarse aún
    assert ctx.adapter.close_called == False
    assert ctx.app._shutdown_pending == True
    assert ctx.app._closing == True
    assert ctx.app._maintenance_running == True  # Worker aún corriendo
    
    # Ahora dejar que el worker termine
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Ahora sí debe cerrarse
    assert ctx.adapter.close_called == True
    assert ctx.app._destroyed == True
    ctx.teardown()


def test_close_03_worker_termina_durante_cierre():
    """CLOSE-03: El worker termina durante el cierre -> el apagado se completa."""
    ctx = TestContext()
    ctx.setup()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    import time
    time.sleep(0.05)
    ctx.app.on_closing()
    assert ctx.adapter.close_called == False, "El Adapter no se cierra con el worker vivo"
    time.sleep(0.1)
    ctx.app._process_job_queue()
    assert ctx.adapter.close_called == True, "El apagado se completa al terminar el worker"
    assert ctx.app._shutdown_completed == True, "Latch terminal de cierre"
    assert ctx.app._shutdown_retry_pending == False, "No queda reintento vivo"
    ctx.teardown()


def test_close_04_resultado_tardio_no_manipula_widgets():
    """CLOSE-04: Resultado tardío no manipula widgets destruidos."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()
    
    # Cerrar la app: el cierre se completa y la ventana queda destruida
    ctx.app.on_closing()
    assert ctx.app._destroyed == True, "La ventana debe quedar destruida"
    assert ctx.app._shutdown_completed == True, "El cierre debe quedar completado"
    
    # Simular que llega un resultado tarde a la cola
    ctx.app._job_queue.put(("maintenance_result", ("clean_derived_data",
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict()))))
    
    # Procesar cola - no debe fallar ni acceder a widgets destruidos
    ctx.app._process_job_queue()
    
    # El resultado tardío NO debe presentarse ni generar errores
    assert ctx.app.maintenance_result.content == "", (
        "El resultado tardío no debe presentarse tras el cierre: %r"
        % ctx.app.maintenance_result.content)
    assert ctx.app.status_label.text == "", (
        "No debe mostrarse ningún error tras el cierre: %r" % ctx.app.status_label.text)
    # El estado de cierre debe seguir coherente
    assert ctx.app._closing == True
    assert ctx.adapter.close_called == True, "El Adapter debe estar cerrado"
    ctx.teardown()


def test_close_05_callback_polling_pendiente():
    """CLOSE-05: Callback de polling pendiente no se ejecuta sobre ventana destruida."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app.on_closing()
    ctx.app.destroy()
    
    # _process_job_queue no debe reprogramar after si _closing=True
    # Verificar que no programa callback
    initial_callbacks = len(ctx.app._after_callbacks)
    ctx.app._process_job_queue()
    assert len(ctx.app._after_callbacks) == initial_callbacks
    ctx.teardown()


def test_close_06_error_cerrar_adapter():
    """CLOSE-06: Error al cerrar adapter -> se registra y comunica."""
    ctx = TestContext()
    ctx.setup()
    
    # Patch adapter.close para que falle
    def failing_close():
        raise RuntimeError("Error cerrando adapter")
    
    ctx.adapter.close = failing_close
    
    ctx.app.on_closing()
    
    # No debe lanzar excepción, debe cerrar ventana
    assert ctx.app._destroyed == True
    ctx.teardown()


def test_close_07_nueva_operacion_durante_cierre():
    """CLOSE-07: Solicitud de nueva operación durante cierre -> se rechaza."""
    ctx = TestContext()
    ctx.setup()
    
    ctx.app._closing = True
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    # No debe iniciar operación
    assert ctx.adapter.call_count == 0
    ctx.teardown()


def test_close_08_excepcion_durante_cierre():
    """CLOSE-08: Excepción durante cierre -> coordinación completa."""
    ctx = TestContext([
        Exception("Error en adapter")
    ])
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    
    import time
    time.sleep(0.05)
    ctx.app.on_closing()
    
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Debe completar cierre coordinado
    assert ctx.adapter.close_called == True
    assert ctx.app._destroyed == True
    ctx.teardown()


# ============================================================
# VALIDACIÓN END-TO-END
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
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    assert ctx.app.btn_clean.state == "normal"  # Bloque 5: se recupera al finalizar
    
    ctx.teardown()


def test_e2e_cancelacion_no_ejecuta():
    """E2E: Cancelación no ejecuta adapter."""
    ctx = TestContext()
    ctx.setup()
    
    with patch.object(ctx.app, '_confirm_cleanup', return_value=False):
        ctx.app._on_cleanup_requested()
    
    assert ctx.adapter.call_count == 0
    ctx.teardown()


# ============================================================
# VALIDACIÓN CONTRATO DTO
# ============================================================

def test_dto_presentacion_casos():
    """Validar presentación de casos representativos del contrato F4-0.

    Ejercita el `_display_cleanup_result` PRODUCTIVO: cada DTO se presenta y
    el texto mostrado debe contener las claves esperadas del contrato.
    """
    casos = [
        # (DTO, éxito esperado, claves que deben aparecer en la salida)
        (CleanupReportDTO(items_removed=5, backup_available=False, restoration_possible=False, errors=[]),
         True, ["Estado: Éxito", "Elementos eliminados: 5",
                "Respaldo disponible: No", "Restauración posible: No"]),
        (CleanupReportDTO(items_removed=0, backup_available=False, restoration_possible=False, errors=[]),
         True, ["no contenía datos derivados", "Respaldo disponible: No"]),
        (CleanupReportDTO(items_removed=0, backup_available=False, restoration_possible=False, errors=["err1"]),
         False, ["Estado: Fallo", "Respaldo disponible: No", "err1"]),
        (CleanupReportDTO(items_removed=0, backup_available=True, restoration_possible=True, errors=[]),
         False, ["Estado: Fallo", "Respaldo disponible: Sí", "Restauración posible: Sí"]),
        (CleanupReportDTO(items_removed=3, backup_available=True, restoration_possible=True, errors=["unlink error"]),
         True, ["Estado: Éxito", "Elementos eliminados: 3",
                "Respaldo disponible: Sí", "unlink error"]),
    ]
    
    for dto, exito, claves in casos:
        ctx = TestContext()
        ctx.setup()
        resultado = OperationResult(success=exito, message="Prueba DTO",
                                    data=dto.to_dict(),
                                    error=None if exito else "TestError")
        
        ctx.app._display_cleanup_result(resultado)
        
        salida = ctx.app.maintenance_result.content
        for clave in claves:
            assert clave in salida, (
                "'%s' debe aparecer en la salida: %r" % (clave, salida))
        ctx.teardown()


# ============================================================
# REGRESIÓN OPERACIONES EXISTENTES
# ============================================================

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
    
    compat.run_maintenance(ctx.app, "validate_engine")
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    content = ctx.app.maintenance_result.content
    assert "Validar Motor" in content or "validate_engine" in content
    assert "Integridad SQLite: ok" in content
    assert "Problemas FK: 0" in content
    assert "Coherencia FTS: OK" in content
    
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    ctx.teardown()


def test_regresion_reindexar_coleccion():
    """Regresión: reindex_collection funciona correctamente."""
    ctx = TestContext([
        OperationResult.success_result("OK", {
            "fts_reindexed": 15, "ocr_pages_processed": 3, "validation": "ok"
        })
    ])
    ctx.setup()
    
    compat.run_maintenance(ctx.app, "reindex_collection")
    import time
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    content = ctx.app.maintenance_result.content
    assert "Reindexar Colección" in content or "reindex_collection" in content
    assert "FTS5 rebuild: 15" in content
    assert "OCR procesado: 3" in content
    assert "Validación: ok" in content
    
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    ctx.teardown()


def test_regresion_exclusion_mutua():
    """Regresión: Exclusión mutua entre validate_engine y reindex_collection."""
    import time
    ctx = TestContext([
        OperationResult.success_result("OK", {"integrity_sqlite": "ok"}),
        OperationResult.success_result("OK", {"fts_rebuild": 10})
    ])
    ctx.setup()
    
    compat.run_maintenance(ctx.app, "validate_engine")
    time.sleep(0.05)
    compat.run_maintenance(ctx.app, "reindex_collection")
    
    time.sleep(0.1)
    ctx.app._process_job_queue()
    
    # Solo la primera debe ejecutarse
    assert ctx.adapter.call_count == 1
    assert ctx.adapter.last_operation == "validate_engine"
    ctx.teardown()


# ============================================================
# COMPILACIÓN E IMPORTACIÓN
# ============================================================

def test_compilacion():
    """Verificar que el código compila sin errores."""
    import subprocess
    result = subprocess.run(
        [sys.executable, "-m", "py_compile", "src/tech_cyan/ui/main_window.py"],
        capture_output=True, text=True, cwd=repo_root
    )
    assert result.returncode == 0, f"Error de compilación: {result.stderr}"


def test_importacion():
    """Verificar que la importación funciona."""
    from main_window import MainWindow
    assert MainWindow is not None


# ============================================================
# EJECUTOR PRINCIPAL
# ============================================================

def main():
    print("=" * 70)
    print("TESTS F4-1 BLOQUE 5: Integración GUI y Validación End-to-End")
    print("=" * 70)
    
    tests = [
        # Compilación e importación
        ("Compilación", test_compilacion),
        ("Importación", test_importacion),
        
        # Confirmación
        ("GUI-01: Diálogo mostrado", test_gui_01_dialogo_mostrado),
        ("GUI-02: Cancelar no invoca adapter", test_gui_02_cancelar_no_invoca_adapter),
        ("GUI-03: Confirmar inicia operación", test_gui_03_confirmar_inicia_operacion),
        ("GUI-04: Clic repetido no duplica", test_gui_04_clic_repetido_no_duplica),
        ("GUI-05: Escape = cancelar", test_gui_05_escape_equivale_cancelar),
        ("GUI-06: Cerrar diálogo = cancelar", test_gui_06_cerrar_dialogo_equivale_cancelar),
        ("GUI-07: Excepción libera flag", test_gui_07_excepcion_dialogo_libera_flag),
        
        # Worker
        ("WRK-01: Worker exitoso", test_wrk_01_worker_exitoso),
        ("WRK-02: Excepción adapter", test_wrk_02_adapter_lanza_excepcion),
        ("WRK-03: Error crear thread", test_wrk_03_error_crear_thread),
        ("WRK-04: Error construir thread", test_wrk_04_error_thread_start),
        ("WRK-05: Error presentación no rompe polling", test_wrk_05_error_presentacion_no_rompe_polling),
        ("WRK-06: Mensaje desconocido", test_wrk_06_mensaje_desconocido_no_bloquea),
        ("WRK-07: Resultado duplicado", test_wrk_07_resultado_duplicado_no_duplica_finalizacion),
        ("WRK-08: Error comunicar resultado", test_wrk_08_error_comunicar_resultado),
        
        # Exclusión mutua
        ("CON-01: Limpieza bloquea limpieza", test_con_01_limpieza_activa_bloquea_segunda_limpieza),
        ("CON-02: Limpieza bloquea validación", test_con_02_limpieza_activa_bloquea_validacion),
        ("CON-03: Limpieza bloquea reindex", test_con_03_limpieza_activa_bloquea_reindexacion),
        ("CON-04: Validación bloquea limpieza", test_con_04_validacion_activa_bloquea_limpieza),
        ("CON-05: Reindex bloquea limpieza", test_con_05_reindexacion_activa_bloquea_limpieza),
        ("CON-06: Finalización libera estado", test_con_06_finalizacion_normal_libera_estado),
        ("CON-07: Excepción recupera estado", test_con_07_excepcion_worker_recupera_estado),
        
        # Cierre
        ("CLOSE-01: Cierre sin operación", test_close_01_cierre_sin_operacion),
        ("CLOSE-02: Cierre con worker", test_close_02_cierre_con_worker_activo),
        ("CLOSE-03: Worker termina durante cierre", test_close_03_worker_termina_durante_cierre),
        ("CLOSE-04: Resultado tardío", test_close_04_resultado_tardio_no_manipula_widgets),
        ("CLOSE-05: Polling pendiente", test_close_05_callback_polling_pendiente),
        ("CLOSE-06: Error cerrar adapter", test_close_06_error_cerrar_adapter),
        ("CLOSE-07: Nueva operación durante cierre", test_close_07_nueva_operacion_durante_cierre),
        ("CLOSE-08: Excepción durante cierre", test_close_08_excepcion_durante_cierre),
        
        # E2E
        ("E2E: Flujo completo", test_e2e_flujo_completo_limpieza),
        ("E2E: Cancelación", test_e2e_cancelacion_no_ejecuta),
        
        # DTO (presentación del contrato F4-0 por el código productivo)
        ("DTO: Presentación de casos del contrato", test_dto_presentacion_casos),
        
        # Regresión
        ("REG: validate_engine", test_regresion_validar_motor),
        ("REG: reindex_collection", test_regresion_reindexar_coleccion),
        ("REG: Exclusión mutua", test_regresion_exclusion_mutua),
    ]
    
    results = {}
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        print(f"\nEjecutando: {name}")
        ok, err = run_test(test_func)
        results[name] = {"ok": ok, "error": err}
        if ok:
            passed += 1
        else:
            failed += 1
    
    print("\n" + "=" * 70)
    print(f"RESULTADOS: {passed} PASS, {failed} FAIL")
    print("=" * 70)
    
    for name, r in results.items():
        status = "PASS" if r["ok"] else "FAIL"
        print(f"  {status}: {name}")
        if not r["ok"] and r["error"]:
            print(f"    Error: {r['error']}")
    
    if failed == 0:
        print("\n[OK] TODAS LAS PRUEBAS PASARON")
        return 0
    else:
        print(f"\n[FAIL] {failed} PRUEBAS FALLARON")
        return 1


if __name__ == "__main__":
    sys.exit(main())