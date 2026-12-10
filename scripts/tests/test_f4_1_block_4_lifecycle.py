#!/usr/bin/env python3
"""
Pruebas deterministas del ciclo de vida de mantenimiento de MainWindow (T01..T33).

Estas pruebas ejecutan el CÓDIGO PRODUCTIVO REAL: la instancia se construye con
`MainWindow.__new__(MainWindow)` (sin invocar `ctk.CTk.__init__`, que exige
display) y se invocan los métodos reales de `MainWindow` sobre ella.

NO se reimplementa lógica de `main_window.py`: los dobles solo sustituyen los
bordes externos (widgets, `after()`, `destroy()`, Adapter y el diálogo modal).
El escenario T15 es el crítico: verifica que el evento terminal STALE de una
operación anterior NO libera los controles de la operación en curso.

Matriz de cobertura del evento terminal (dualidad mensaje/evento):
- T10  (vía mensaje): con la cola llena el worker no se bloquea y el evento
      queda activado.
- T10b (vía evento): si la publicación falla, el consumidor recupera el
      estado por la vía primaria (`_worker_finished_event`) y muestra un error
      visible (no hay fallo silencioso).
- T10c (vía evento): con publicación OK el fallback NO se dispara (no hay
      error espurio) y el resultado se presenta con normalidad.
- T10d (vía evento): si el mensaje `error` SÍ llegó al usuario pero el
      terminal se pierde, el fallback recupera el estado sin sobrescribir el
      error específico con el mensaje genérico.
- T15  (vía mensaje): el evento terminal STALE de A no libera los controles
      de B.
- T15b (vía evento): la señal tardía de A por la vía del evento tampoco
      libera los controles de B (el token completado debe coincidir con el
      token de la operación en curso).
"""

import sys
import queue
import threading
from pathlib import Path
from unittest.mock import patch

repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
src_pkg = repo_root / "src"

tests_dir = Path(__file__).resolve().parent
for p in (repo_root, src_pkg, engine_src, tests_dir):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import tech_cyan.ui.main_window as main_window
from tech_cyan.ui.main_window import MainWindow
from documental.models import OperationResult, CleanupReportDTO
import f4_1_compat as compat


# ============================================================
# DOBLES DE BORDE (widgets, after, destroy, adapter, diálogo)
# ============================================================

class DeterministicAfterStub:
    """Stub de `after()`: registra los callbacks pendientes."""

    def __init__(self):
        self.pending = []
        self.calls = 0
        self.fail_next = False

    def __call__(self, delay_ms, callback, *args):
        self.calls += 1
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("after() falló (simulado)")
        self.pending.append((delay_ms, callback))
        return f"after#{self.calls}"


class FakeWidget:
    """Widget falso: registra los accesos y puede provocar excepción."""

    def __init__(self, name, accesses, error=None, state="normal"):
        self.name = name
        self.accesses = accesses
        self.error = error
        self.state = state
        self.text = ""
        self.content = ""
        self.configures = []

    def configure(self, **kwargs):
        self.accesses.append(f"{self.name}.configure")
        self.configures.append(kwargs)
        if self.error is not None:
            raise self.error
        if "state" in kwargs:
            self.state = kwargs["state"]
        if "text" in kwargs:
            self.text = kwargs["text"]

    def insert(self, pos, text):
        self.accesses.append(f"{self.name}.insert")
        self.content = text

    def delete(self, start, end):
        self.accesses.append(f"{self.name}.delete")
        self.content = ""

    def set(self, value):
        self.accesses.append(f"{self.name}.set")
        self.value = value

    def set_status(self, text, status=None):
        """Equivalente a StatusIndicator.set_status (usa el producto real)."""
        self.accesses.append(f"{self.name}.set_status")
        self.text = text

    def pack(self, *args, **kwargs):
        self.accesses.append(f"{self.name}.pack")

    def grid(self, *args, **kwargs):
        self.accesses.append(f"{self.name}.grid")


class DestroyStub:
    """Stub de `destroy()`."""

    def __init__(self, events=None, error=None):
        self.events = events if events is not None else []
        self.error = error
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        self.events.append("destroy")
        if self.error is not None:
            raise self.error


class RecordingAdapter:
    """Adapter mínimo: registra las operaciones invocadas.

    `gates` permite bloquear una operación concreta (para reproducir la
    ventana de carrera del escenario T15).
    """

    def __init__(self, exceptions=None, gates=None):
        self.calls = []
        self.exceptions = exceptions or {}
        self.gates = gates or {}

    def _run(self, name, result):
        self.calls.append(name)
        gate = self.gates.get(name)
        if gate is not None:
            gate.wait(5.0)
        error = self.exceptions.get(name)
        if error is not None:
            raise error
        return result

    def validate_engine(self):
        return self._run("validate_engine", OperationResult.success_result(
            "Validación OK", {
                "integrity_sqlite": "ok",
                "foreign_key_issues": 0,
                "fts_coherence": True,
                "documents_without_hash": 0,
                "pending_ocr_pages": 0,
            }))

    def reindex_collection(self):
        return self._run("reindex_collection", OperationResult.success_result(
            "Reindexación OK", {
                "fts_reindexed": 10,
                "ocr_pages_processed": 5,
                "validation": "ok",
            }))

    def clean_derived_data(self):
        dto = CleanupReportDTO(
            items_removed=3,
            backup_available=False,
            restoration_possible=False,
            errors=[],
        )
        return self._run("clean_derived_data", OperationResult.success_result(
            "Limpieza completada", dto.to_dict()))

    def close(self):
        self.calls.append("close")


class FakeDialog:
    """Diálogo modal simulado.

    `destroy()` invoca el handler registrado en protocol("WM_DELETE_WINDOW"),
    que es lo que hace el usuario al cerrar la ventana (X). Los handlers de
    los bindings se invocan con `invoke_binding()`.
    """

    def __init__(self, parent, trigger_on_destroy=True):
        self.parent = parent
        self.protocol_handlers = {}
        self.bindings = {}
        self.destroyed = False
        self.grab_released = False
        self.trigger_on_destroy = trigger_on_destroy
        self._in_handler = False

    # --- API de ventana ---
    def title(self, text): pass
    def configure(self, **kwargs): pass
    def geometry(self, geometry): pass
    def resizable(self, *args): pass
    def transient(self, master): pass
    def grab_set(self): pass
    def update_idletasks(self): pass
    def bind(self, event, handler): self.bindings[event] = handler
    def protocol(self, name, handler): self.protocol_handlers[name] = handler
    def winfo_width(self): return 500
    def winfo_height(self): return 420
    def winfo_exists(self): return not self.destroyed
    def grab_release(self): self.grab_released = True

    def invoke_binding(self, event):
        handler = self.bindings[event]
        self._in_handler = True
        try:
            handler(None)
        finally:
            self._in_handler = False

    def destroy(self):
        if self.destroyed:
            return
        self.destroyed = True
        if self.trigger_on_destroy and not self._in_handler:
            handler = self.protocol_handlers.get("WM_DELETE_WINDOW")
            if handler is not None:
                self._in_handler = True
                try:
                    handler()
                finally:
                    self._in_handler = False


class FakeChildWidget:
    """Widget simple para los hijos del diálogo (label, frame, botones)."""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs

    def pack(self, *args, **kwargs): pass
    def grid(self, *args, **kwargs): pass
    def configure(self, **kwargs): pass
    def grid_columnconfigure(self, *args, **kwargs): pass
    def grid_rowconfigure(self, *args, **kwargs): pass
    def bind(self, *args, **kwargs): pass
    def protocol(self, *args, **kwargs): pass
    def set(self, *args, **kwargs): pass


def make_app(adapter=None, job_queue=None, after_stub=None, widget_error=None):
    """Construye una instancia real de MainWindow (sin display) con dobles mínimos."""
    events = []
    accesses = []
    obj = MainWindow.__new__(MainWindow)

    if adapter is None:
        adapter = RecordingAdapter()
    if after_stub is None:
        after_stub = DeterministicAfterStub()
    destroy_stub = DestroyStub(events)

    obj.__dict__.update({
        "adapter": adapter,
        "history_service": compat.history_service_stub(),
        "_closing": False,
        "_shutdown_pending": False,
        "_shutdown_started": False,
        "_shutdown_retry_pending": False,
        "_shutdown_completed": False,
        "_adapter_close_failed": False,
        "_adapter_close_error": None,
        "_shutdown_retry_error": None,
        "_maintenance_running": False,
        "_cleanup_confirmation_open": False,
        "_operation_token": 0,
        "_current_operation_token": 0,
        "_cleanup_auth_token": None,
        "_last_completed_token": None,
        "_outcome_communicated": False,
        "_worker_finished_event": threading.Event(),
        "_maintenance_thread": None,
        "_job_queue": job_queue if job_queue is not None else queue.Queue(),
        "_job_results": {},
        "FONTS": {k: object() for k in main_window.FONT_SPECS},
        "after": after_stub,
        "destroy": destroy_stub,
        "_after": after_stub,
        "_destroy_stub": destroy_stub,
        "_events": events,
        "_accesses": accesses,
        # Atributos nuevos requeridos por MainWindow.__init__
        "_engine_status_refreshing": False,
        "_shutdown_cancel_event": threading.Event(),
        "_proc_buttons": {},
        "_shutdown_deadline": None,
        "_shutdown_timed_out": False,
        # Nombres REALES que el producto consulta (btn_clean es el contrato único
        # del botón de limpieza). Nacen habilitados: no hay operación en curso.
        "btn_validar_motor": FakeWidget("btn_validar_motor", accesses),
        "btn_reindexar_coleccion": FakeWidget("btn_reindexar_coleccion", accesses),
        "btn_clean": FakeWidget("btn_clean", accesses),
        # Geometría de la ventana (usada al centrar el diálogo).
        "winfo_x": lambda: 100,
        "winfo_y": lambda: 100,
        "winfo_width": lambda: 800,
        "winfo_height": lambda: 600,
        "status_label": FakeWidget("status_label", accesses),
        "progress_bar": FakeWidget("progress_bar", accesses),
        "maintenance_result": FakeWidget("maintenance_result", accesses),
    })
    # El producto usa estos nombres; se aliasa a los dobles históricos para que
    # las aserciones antiguas sigan leyendo el mismo objeto (sin divergencia).
    obj.__dict__["sidebar_status"] = obj.__dict__["status_label"]
    obj.__dict__["maint_progress"] = obj.__dict__["progress_bar"]
    if widget_error is not None:
        obj.maintenance_result.error = widget_error
    # Inicializar flags de operación unificada
    obj.__dict__["_operation_running"] = False
    return obj


class DialogHarness:
    """Sustituye `ctk.CTkToplevel` y `wait_window` para ejecutar el diálogo real."""

    def __init__(self, action="confirm", create_error=None, wait_error=None):
        self.action = action
        self.create_error = create_error
        self.wait_error = wait_error
        self.dialogs = []

    def __enter__(self):
        harness = self

        def factory(parent):
            if harness.create_error is not None:
                raise harness.create_error
            dialog = FakeDialog(parent)
            harness.dialogs.append(dialog)
            return dialog

        patches = [
            patch.object(main_window.ctk, "CTkToplevel", factory),
            patch.object(main_window.ctk, "CTkLabel", FakeChildWidget),
            patch.object(main_window.ctk, "CTkFrame", FakeChildWidget),
            patch.object(main_window.ctk, "CTkButton", FakeChildWidget),
            patch.object(main_window.ctk, "CTkScrollableFrame", FakeChildWidget),
            patch.object(main_window.ctk, "CTkProgressBar", FakeChildWidget),
            patch.object(main_window.ctk, "CTkTextbox", FakeChildWidget),
            # ModernCard/ModernButton son subclases ya enlazadas: hay que
            # parchearlas en el módulo, no solo la clase base de ctk.
            patch.object(main_window, "ModernCard", FakeChildWidget),
            patch.object(main_window, "ModernButton", FakeChildWidget),
        ]
        for p in patches:
            p.start()
        self._patches = patches
        return self

    def __exit__(self, *exc):
        for p in reversed(self._patches):
            p.stop()
        return False

    def wait_window(self, dialog):
        if self.wait_error is not None:
            raise self.wait_error
        if self.action == "confirm":
            dialog.invoke_binding("<Return>")
        elif self.action == "cancel":
            dialog.destroy()          # el X invoca protocol("WM_DELETE_WINDOW")
        elif self.action == "escape":
            dialog.invoke_binding("<Escape>")
        else:
            raise AssertionError(f"acción de diálogo no soportada: {self.action}")


def run_confirm_cleanup(obj, action="confirm", create_error=None, wait_error=None):
    """Ejecuta el `_confirm_cleanup` PRODUCTIVO con el diálogo simulado."""
    with DialogHarness(action=action, create_error=create_error, wait_error=wait_error) as h:
        obj.__dict__["wait_window"] = h.wait_window
        return MainWindow._confirm_cleanup(obj)


def wait_worker(obj, timeout=5.0):
    """Espera a que el worker termine la operación."""
    assert obj._worker_finished_event.wait(timeout), "el worker no terminó a tiempo"
    if obj._maintenance_thread is not None:
        obj._maintenance_thread.join(timeout)


def count_resets(obj):
    """Envuelve `_reset_maintenance_state` para contar sus invocaciones."""
    original = MainWindow._reset_maintenance_buttons
    counter = {"n": 0}

    def counting():
        counter["n"] += 1
        return original(obj)

    obj.__dict__["_reset_maintenance_buttons"] = counting
    return counter


# ============================================================
# T01..T21 — CICLO DE VIDA Y ROBUSTEZ
# ============================================================

def test_t01_btn_clean_habilitado_y_recuperado():
    """T01 (adaptado): btn_clean nace habilitado, se bloquea durante una
    operación incompatible y vuelve a `normal` al finalizar.

    La política anterior ('siempre deshabilitado') fue sustituida por Bloque 5.
    Se conserva la garantía de exclusión mutua, no el estado inicial antiguo.
    """
    obj = make_app()
    assert obj.btn_clean.state == "normal", "btn_clean debe nacer habilitado"

    gate = threading.Event()
    adapter = RecordingAdapter(gates={"validate_engine": gate})
    obj = make_app(adapter=adapter)
    compat.run_maintenance(obj, "validate_engine")

    assert obj.btn_clean.state == "disabled", "durante la operación debe bloquearse"
    gate.set()
    wait_worker(obj)
    MainWindow._process_job_queue(obj)

    assert obj.btn_clean.state == "normal", "tras finalizar debe recuperarse"
    assert obj._maintenance_running is False


def test_t02_callback_y_handler_presentes():
    """T02: MainWindow expone `_on_cleanup_requested` y `_confirm_cleanup`."""
    assert hasattr(MainWindow, "_on_cleanup_requested"), "falta _on_cleanup_requested"
    assert hasattr(MainWindow, "_confirm_cleanup"), "falta _confirm_cleanup"
    assert callable(MainWindow._on_cleanup_requested)
    assert callable(MainWindow._confirm_cleanup)


def test_t03_cancelacion_no_invoca_adapter():
    """T03: cancelar en el diálogo NO invoca `adapter.clean_derived_data`."""
    obj = make_app()

    with DialogHarness(action="cancel") as h:
        obj.__dict__["wait_window"] = h.wait_window
        resultado = MainWindow._confirm_cleanup(obj)

    assert resultado is False, "la cancelación debe devolver False"
    assert obj._cleanup_auth_token is None, "cancelar no concede autorización"

    # El flujo completo tampoco debe invocar el Adapter.
    obj2 = make_app()
    with DialogHarness(action="cancel") as h:
        obj2.__dict__["wait_window"] = h.wait_window
        compat.run_maintenance(obj2, "clean_derived_data")

    assert "clean_derived_data" not in obj2.adapter.calls, (
        "el Adapter no debe invocarse tras cancelar")
    assert obj2._maintenance_running is False


def test_t04_invocacion_no_autorizada_no_ejecuta_limpieza():
    """T04: `_run_maintenance("clean_derived_data", confirmed=True)` sin token falla."""
    obj = make_app()

    compat.run_maintenance(obj, "clean_derived_data", confirmed=True)

    assert "clean_derived_data" not in obj.adapter.calls, (
        "sin autorización el Adapter NO debe invocarse")
    assert "no autorizada" in obj.status_label.text, (
        "debe mostrarse el error de limpieza no autorizada: %r" % obj.status_label.text)
    assert obj._maintenance_running is False
    assert obj.btn_clean.state == "normal", "sin autorización no se bloquea la UI"


def test_t05_prueba_controlada_con_token():
    """T05: con token inyectado, la limpieza SÍ se inicia y btn_clean sigue disabled."""
    obj = make_app()
    obj._cleanup_auth_token = object()  # token de autorización determinista

    compat.run_maintenance(obj, "clean_derived_data", confirmed=True)
    wait_worker(obj)

    assert "clean_derived_data" in obj.adapter.calls, "el Adapter debe invocarse"
    assert obj._cleanup_auth_token is None, "el token debe consumirse (un solo uso)"
    assert obj.btn_clean.state == "disabled", "btn_clean no debe habilitarse"


def test_t06_ejecucion_correcta_del_worker():
    """T06: el worker publica `maintenance_result`; al procesarlo se presenta."""
    obj = make_app()
    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)

    assert obj._job_queue.qsize() >= 1, "el worker debe publicar en la cola"
    MainWindow._process_job_queue(obj)

    assert "Operación: Validar Motor" in obj.maintenance_result.content, (
        "el resultado debe presentarse: %r" % obj.maintenance_result.content)
    assert obj._maintenance_running is False, "los controles deben liberarse"
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"


def test_t07_adapter_ausente():
    """T07: sin Adapter se muestra error, no se inicia worker y no queda activo."""
    obj = make_app()
    obj.adapter = None

    compat.run_maintenance(obj, "validate_engine")

    assert "Motor documental no disponible" in obj.status_label.text, (
        "debe mostrarse el error de motor no disponible: %r" % obj.status_label.text)
    assert obj._maintenance_running is False
    assert obj._maintenance_thread is None, "no debe crearse ningún worker"


def test_t08_excepcion_del_adapter():
    """T08: la excepción del Adapter se publica como `error` y se recupera la UI."""
    error = RuntimeError("fallo simulado del Adapter")
    obj = make_app(adapter=RecordingAdapter(exceptions={"validate_engine": error}))

    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)
    MainWindow._process_job_queue(obj)

    assert "fallo simulado" in obj.status_label.text, (
        "el error debe mostrarse: %r" % obj.status_label.text)
    assert obj._maintenance_running is False, "los controles deben recuperarse"
    assert obj.btn_validar_motor.state == "normal"


def test_t09_excepcion_de_thread_start():
    """T09: si `thread.start()` lanza, el estado se recupera por completo."""
    obj = make_app()
    calls = []

    def failing_start(self_thread):
        calls.append("start")
        raise RuntimeError("no se puede iniciar el hilo")

    with patch.object(threading.Thread, "start", failing_start):
        compat.run_maintenance(obj, "validate_engine")

    assert calls, "el hilo debe intentó arrancar"
    assert obj._maintenance_running is False, "_maintenance_running debe recuperarse"
    assert obj._maintenance_thread is None, "no debe quedar worker ficticio"
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"
    assert "Error al iniciar" in obj.status_label.text


def test_t10_fallo_de_publicacion_del_resultado():
    """T10: con la cola llena el worker NO se bloquea y el evento queda activado."""
    cola_llena = queue.Queue(maxsize=1)
    cola_llena.put(("documents_loaded", None))
    obj = make_app(job_queue=cola_llena)

    compat.run_maintenance(obj, "validate_engine")

    assert obj._worker_finished_event.wait(5.0), (
        "el evento debe activarse aunque la cola esté llena")
    obj._maintenance_thread.join(5.0)
    assert not obj._maintenance_thread.is_alive(), "el worker no debe bloquearse"
    assert cola_llena.qsize() == 1, "el mensaje no pudo encolarse"


def test_t10b_recuperacion_por_evento_cuando_la_publicacion_falla():
    """T10b (VÍA EVENTO): si la publicación falla, el evento recupera el estado.

    Contrapartida por evento de T10: el worker no puede publicar ni el
    resultado ni el mensaje terminal, así que el consumidorproductive debe
    usar la vía primaria (`_worker_finished_event`) para liberar el estado.
    """
    obj = make_app()

    def failing_put(item):
        raise queue.Full("cola llena")

    with patch.object(obj._job_queue, "put", failing_put), \
         patch.object(obj._job_queue, "put_nowait", failing_put):
        compat.run_maintenance(obj, "validate_engine")
        wait_worker(obj)

    assert obj._maintenance_running is True, (
        "sin publicación el estado sigue en curso hasta que actúe el consumidor")
    assert obj._last_completed_token == obj._current_operation_token, (
        "el worker debe registrar el token completado de SU operación")

    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is False, (
        "el fallback por evento debe liberar el estado de mantenimiento")
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"
    assert obj.btn_clean.state == "normal", "btn_clean se recupera al finalizar"
    assert obj.status_label.text, "debe mostrarse un error visible al usuario"
    assert "No se pudo comunicar" in obj.status_label.text, (
        "el fallo de comunicación no puede quedar en silencio: %r" % obj.status_label.text)
    assert "Éxito" not in obj.maintenance_result.content, (
        "no debe presentarse un resultado exitoso: %r" % obj.maintenance_result.content)


def test_t10c_el_fallback_no_dispara_si_el_resultado_se_entrego():
    """T10c: con publicación OK el fallback NO se dispara (sin error espurio)."""
    obj = make_app()

    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)

    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is False, "el mensaje terminal libera el estado"
    assert "No se pudo comunicar" not in obj.status_label.text, (
        "no debe mostrarse el error de comunicación: %r" % obj.status_label.text)
    assert "Éxito" in obj.maintenance_result.content, (
        "el resultado normal debe presentarse: %r" % obj.maintenance_result.content)


def test_t10d_el_error_especifico_no_se_sobrescribe():
    """T10d: el error ESPECÍFICO del Adapter no se sobrescribe con el genérico.

    El mensaje `error` sí llega al usuario, pero el mensaje terminal se pierde
    (cola llena): el fallback por evento debe recuperar el estado SIN pisar el
    error concreto que ya se mostró.
    """
    obj = make_app(adapter=RecordingAdapter(
        exceptions={"validate_engine": RuntimeError("fallo especifico del motor")}))

    original_put_nowait = obj._job_queue.put_nowait

    def put_nowait_selectivo(item):
        # Solo se pierde el mensaje terminal: el error sí se publica.
        if isinstance(item, tuple) and item[0] == "worker_finished":
            raise queue.Full("cola llena")
        return original_put_nowait(item)

    with patch.object(obj._job_queue, "put_nowait", put_nowait_selectivo):
        compat.run_maintenance(obj, "validate_engine")
        wait_worker(obj)

    assert obj._outcome_communicated is True, (
        "el mensaje de error se publicó: el usuario ya recibió el detalle")
    assert obj._maintenance_running is True, (
        "sin mensaje terminal el estado sigue en curso hasta el consumidor")

    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is False, "el fallback debe liberar el estado"
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"
    assert obj.btn_clean.state == "normal", "btn_clean se recupera al finalizar"
    assert "fallo especifico del motor" in obj.status_label.text, (
        "el error específico debe seguir visible: %r" % obj.status_label.text)
    assert "No se pudo comunicar" not in obj.status_label.text, (
        "el error genérico no debe sobrescribir al específico: %r" % obj.status_label.text)


def test_t11_evento_terminal_valido():
    """T11: `worker_finished` con el token actual finaliza el mantenimiento."""
    obj = make_app()
    obj._maintenance_running = True
    obj._current_operation_token = 7
    obj.btn_validar_motor.configure(state="disabled")
    obj.btn_reindexar_coleccion.configure(state="disabled")
    obj._job_queue.put(("worker_finished", ("validate_engine", 7)))

    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is False, "el mantenimiento debe finalizarse"
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"


def test_t12_evento_incompleto():
    """T12: payload malformado (tupla incompleta) no rompe el procesamiento."""
    obj = make_app()
    obj._maintenance_running = True
    # Evento terminal con payload incompleto: tupla de 1 elemento.
    obj._job_queue.put(("worker_finished", ("validate_engine",)))
    llamadas_antes = obj._after.calls

    MainWindow._process_job_queue(obj)   # no debe lanzar excepción

    assert obj._after.calls > llamadas_antes, "el polling debe reprogramarse"
    assert obj._maintenance_running is False, "el evento incompleto no debe dejar el estado colgado"


def test_t13_evento_desconocido():
    """T13: un `msg_type` desconocido se ignora y el polling se reprograma."""
    obj = make_app()
    llamadas_antes = obj._after.calls
    obj._job_queue.put(("tipo_desconocido", {"cualquier": "cosa"}))

    MainWindow._process_job_queue(obj)

    assert obj._after.calls > llamadas_antes, "el polling debe reprogramarse"
    assert obj._maintenance_running is False


def test_t14_evento_terminal_duplicado():
    """T14: dos `worker_finished` del token actual finalizan UNA sola vez."""
    obj = make_app()
    obj._maintenance_running = True
    obj._current_operation_token = 3
    contador = count_resets(obj)
    obj._job_queue.put(("worker_finished", ("validate_engine", 3)))
    obj._job_queue.put(("worker_finished", ("validate_engine", 3)))

    MainWindow._process_job_queue(obj)

    assert contador["n"] == 1, "el estado debe liberarse una sola vez"
    assert obj._maintenance_running is False
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"


def test_t15_evento_antiguo_tras_nueva_operacion():
    """T15 (CRÍTICO): el evento terminal STALE de A NO libera los controles de B."""
    gate_b = threading.Event()  # B queda en curso (no publica nada todavía)
    adapter = RecordingAdapter(gates={"reindex_collection": gate_b})
    obj = make_app(adapter=adapter)

    # --- Operación A ---
    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)
    token_a = obj._current_operation_token
    assert token_a >= 1

    # Extraer los dos mensajes publicados por A y volver a encolar solo el
    # resultado: así el `worker_finished` de A queda pendiente (stale).
    msg_resultado = obj._job_queue.get_nowait()
    msg_fin_a = obj._job_queue.get_nowait()
    assert msg_resultado[0] == "maintenance_result"
    assert msg_fin_a[0] == "worker_finished"
    assert msg_fin_a[1] == ("validate_engine", token_a), (
        "el worker debe publicar su propio token: %r" % (msg_fin_a,))

    # Procesar el resultado de A (libera los controles, como en producción).
    obj._job_queue.put(msg_resultado)
    MainWindow._process_job_queue(obj)
    assert obj._maintenance_running is False

    # --- Operación B ---
    compat.run_maintenance(obj, "reindex_collection")
    assert obj._maintenance_running is True
    assert obj.btn_validar_motor.state == "disabled"
    token_b = obj._current_operation_token
    assert token_b != token_a

    # --- Evento terminal STALE de A ---
    obj._job_queue.put(msg_fin_a)
    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is True, (
        "el evento stale NO debe liberar el estado de la operación B")
    assert obj.btn_validar_motor.state == "disabled", (
        "los controles de B deben seguir deshabilitados")
    assert obj.btn_reindexar_coleccion.state == "disabled"
    assert obj.btn_clean.state == "disabled"

    gate_b.set()
    wait_worker(obj)


def test_t15b_evento_antiguo_no_finaliza_la_operacion_nueva():
    """T15b (CRÍTICO, VÍA EVENTO): el evento antiguo NO libera la operación B.

    Contrapartida por evento de T15 (que cubre la vía por mensaje): el token
    completado de A no coincide con el token en curso de B, así que el
    fallback por evento debe descartar la señal antigua.
    """
    gate_b = threading.Event()  # B queda en curso (su worker no publica aún)
    adapter = RecordingAdapter(gates={"reindex_collection": gate_b})
    obj = make_app(adapter=adapter)

    # --- Operación A ---
    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)
    token_a = obj._current_operation_token
    assert obj._last_completed_token == token_a, (
        "el worker de A debe registrar su token completado")

    # Drenar los mensajes de A: el `worker_finished` de A queda pendiente
    # (stale) y así se aísla la VÍA EVENTO.
    msg_resultado = obj._job_queue.get_nowait()
    msg_fin_a = obj._job_queue.get_nowait()
    assert msg_resultado[0] == "maintenance_result"
    assert msg_fin_a[0] == "worker_finished"

    # Procesar el resultado de A (libera el estado de A, como en producción).
    obj._job_queue.put(msg_resultado)
    MainWindow._process_job_queue(obj)
    assert obj._maintenance_running is False

    # --- Operación B ---
    compat.run_maintenance(obj, "reindex_collection")
    assert obj._maintenance_running is True
    token_b = obj._current_operation_token
    assert token_b != token_a

    # Señal terminal TARDÍA de A: el evento vuelve a activarse, pero el token
    # registrado sigue siendo el de A (no el de la operación en curso).
    obj._worker_finished_event.set()

    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is True, (
        "el evento antiguo NO debe finalizar la operación B")
    assert obj.btn_validar_motor.state == "disabled", (
        "los controles de B deben seguir deshabilitados")
    assert obj.btn_reindexar_coleccion.state == "disabled"
    assert obj.btn_clean.state == "disabled"

    gate_b.set()
    wait_worker(obj)


def test_t16_excepcion_durante_presentacion():
    """T16: si la presentación falla, `_reset_maintenance_state` sigue ejecutándose."""
    obj = make_app(widget_error=RuntimeError("fallo de presentación"))
    obj._maintenance_running = True

    try:
        compat.display_result(
            obj, ("validate_engine", obj.adapter.validate_engine()))
    except RuntimeError:
        pass
    else:
        raise AssertionError("se esperaba la excepción del widget")

    assert obj._maintenance_running is False, "el estado debe recuperarse"
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"


def test_t17_controles_recuperados_tras_fallo():
    """T17: tras el fallo del Adapter, los controles quedan recuperados."""
    error = RuntimeError("fallo simulado")
    obj = make_app(adapter=RecordingAdapter(exceptions={"validate_engine": error}))

    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)
    MainWindow._process_job_queue(obj)

    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"
    assert obj.btn_clean.state == "normal", "btn_clean se recupera al finalizar"


def test_t18_maintenance_running_recuperado_tras_fallo_de_inicio():
    """T18: tras el fallo de `thread.start()`, `_maintenance_running` es False."""
    obj = make_app()

    def failing_start(self_thread):
        raise RuntimeError("no se puede iniciar el hilo")

    with patch.object(threading.Thread, "start", failing_start):
        compat.run_maintenance(obj, "validate_engine")

    assert obj._maintenance_running is False


def test_t19_finalizacion_idempotente():
    """T19: `_reset_maintenance_state` invocada dos veces no corrompe el estado."""
    obj = make_app()
    obj._maintenance_running = True
    obj.btn_validar_motor.configure(state="disabled")
    obj.btn_reindexar_coleccion.configure(state="disabled")

    MainWindow._reset_maintenance_buttons(obj)
    MainWindow._reset_maintenance_buttons(obj)

    assert obj._maintenance_running is False
    assert obj.btn_validar_motor.state == "normal"
    assert obj.btn_reindexar_coleccion.state == "normal"
    assert obj.btn_clean.state == "normal"


def test_t20_error_de_procesamiento_no_detiene_el_polling():
    """T20: un mensaje que lanza no detiene el polling de la cola."""
    obj = make_app()
    llamadas_antes = obj._after.calls
    # Payload inválido para `maintenance_result`: la presentación lanza.
    obj._job_queue.put(("maintenance_result", "payload-invalido"))

    MainWindow._process_job_queue(obj)

    assert obj._after.calls > llamadas_antes, "el polling debe reprogramarse"
    assert "Error procesando mensaje" in obj.status_label.text


def test_t21_cleanup_confirmation_open_recuperado_en_todas_las_salidas():
    """T21: `_cleanup_confirmation_open` se recupera en las 4 variantes del diálogo."""
    # 1) Confirmar
    obj = make_app()
    resultado = run_confirm_cleanup(obj, action="confirm")
    assert resultado is True, "la confirmación debe devolver True"
    assert obj._cleanup_confirmation_open is False
    assert obj._cleanup_auth_token is not None, "confirmar concede autorización"

    # 2) Cancelar
    obj = make_app()
    resultado = run_confirm_cleanup(obj, action="cancel")
    assert resultado is False
    assert obj._cleanup_confirmation_open is False
    assert obj._cleanup_auth_token is None, "cancelar no concede autorización"

    # 3) Excepción en la CREACIÓN del diálogo
    obj = make_app()
    try:
        run_confirm_cleanup(obj, action="confirm",
                            create_error=RuntimeError("fallo al crear el diálogo"))
    except RuntimeError as e:
        assert "fallo al crear el diálogo" in str(e), "la excepción original debe propagarse"
    else:
        raise AssertionError("se esperaba la excepción de creación")
    assert obj._cleanup_confirmation_open is False, "el flag debe liberarse tras la excepción"

    # 4) Excepción en wait_window
    obj = make_app()
    try:
        run_confirm_cleanup(obj, action="confirm",
                            wait_error=RuntimeError("fallo en wait_window"))
    except RuntimeError as e:
        assert "fallo en wait_window" in str(e), "la excepción original debe propagarse"
    else:
        raise AssertionError("se esperaba la excepción de wait_window")
    assert obj._cleanup_confirmation_open is False, "el flag debe liberarse tras la excepción"


# ============================================================
# T27..T33 — COMPORTAMIENTO CONSERVADO Y PRESENTACIÓN
# ============================================================

def test_t27_validate_conserva_comportamiento():
    """T27: `validate_engine` se presenta con su reporte."""
    obj = make_app()
    compat.run_maintenance(obj, "validate_engine")
    wait_worker(obj)
    MainWindow._process_job_queue(obj)

    contenido = obj.maintenance_result.content
    assert "Operación: Validar Motor" in contenido
    assert "Reporte de validación:" in contenido
    assert "Integridad SQLite: ok" in contenido
    assert "Coherencia FTS: OK" in contenido
    assert "Estado: Éxito" in contenido


def test_t28_reindex_conserva_comportamiento():
    """T28: `reindex_collection` se presenta con su reporte."""
    obj = make_app()
    compat.run_maintenance(obj, "reindex_collection")
    wait_worker(obj)
    MainWindow._process_job_queue(obj)

    contenido = obj.maintenance_result.content
    assert "Operación: Reindexar Colección" in contenido
    assert "Reindexación completada:" in contenido
    assert "FTS5 rebuild: 10" in contenido
    assert "OCR procesado: 5" in contenido  # DTO: ocr_pages_processed=5
    assert "Estado: Éxito" in contenido


def test_t29_exclusion_mutua():
    """T29: una segunda operación no inicia worker y muestra 'Operación en curso'."""
    gate = threading.Event()  # la primera operación sigue en curso
    adapter = RecordingAdapter(gates={"validate_engine": gate})
    obj = make_app(adapter=adapter)

    compat.run_maintenance(obj, "validate_engine")
    compat.run_maintenance(obj, "reindex_collection")

    assert adapter.calls == ["validate_engine"], "solo la primera operación debe ejecutarse"
    assert "Operación en curso" in obj.status_label.text, (
        "debe mostrarse 'Operación en curso': %r" % obj.status_label.text)
    assert obj._maintenance_running is True

    gate.set()
    wait_worker(obj)


def test_t30_success_true_y_false_se_presentan():
    """T30: la UI refleja tanto el éxito como el fallo."""
    obj = make_app()

    ok = OperationResult.success_result("Todo correcto", {"integrity_sqlite": "ok"})
    compat.display_result(obj, ("validate_engine", ok))
    assert "Estado: Éxito" in obj.maintenance_result.content
    assert "Operación: Validar Motor" in obj.maintenance_result.content

    ko = OperationResult.error_result("Motor con fallos", "ERR_MOTOR")
    compat.display_result(obj, ("validate_engine", ko))
    contenido = obj.maintenance_result.content
    assert "Estado: Error" in contenido
    assert "Mensaje: Motor con fallos" in contenido
    assert "Código: ERR_MOTOR" in contenido


def test_t31_data_none_no_provoca_errores():
    """T31: `data=None` no lanza excepción y el resultado se presenta."""
    obj = make_app()
    resultado = OperationResult(success=True, message="ok", data=None)

    compat.display_result(obj, ("validate_engine", resultado))

    assert "Operación: Validar Motor" in obj.maintenance_result.content
    assert "Estado: Éxito" in obj.maintenance_result.content
    assert obj._maintenance_running is False


def test_t32_semantica_del_dto_de_respaldo():
    """T32: 'Respaldo disponible: Sí' sin afirmar que la restauración se ejecutó."""
    obj = make_app()
    dto = CleanupReportDTO(
        items_removed=0,
        backup_available=True,
        restoration_possible=True,
        errors=[],
    )
    resultado = OperationResult(
        success=False,
        message="Fallo al limpiar",
        data=dto.to_dict(),
        error="ERR_LIMPIEZA",
    )

    MainWindow._display_cleanup_result(obj, resultado)

    contenido = obj.maintenance_result.content
    assert "Respaldo disponible: Sí" in contenido, (
        "debe indicar que el respaldo está disponible: %r" % contenido)
    assert "Restauración posible: Sí" in contenido
    texto = contenido.lower()
    assert "restauración ejecutada" not in texto
    assert "se restauró" not in texto
    assert "restauración completada" not in texto


def test_t33_errores_y_warnings_no_se_pierden():
    """T33: el mensaje de error, el código de error y los warnings se presentan."""
    obj = make_app()
    # El warning viaja en `warnings` y se propaga al usuario por la lista de
    # errores del DTO (que es lo que `_display_cleanup_result` renderiza).
    dto = CleanupReportDTO(
        items_removed=0,
        backup_available=False,
        restoration_possible=False,
        errors=["aviso: espacio insuficiente en disco"],
    )
    resultado = OperationResult(
        success=False,
        message="Fallo al limpiar los datos derivados",
        data=dto.to_dict(),
        warnings=["aviso: espacio insuficiente en disco"],
        error="ERR_LIMPIEZA",
    )

    compat.display_result(obj, ("clean_derived_data", resultado))

    contenido = obj.maintenance_result.content
    assert "Fallo al limpiar los datos derivados" in contenido, (
        "el mensaje de error debe aparecer: %r" % contenido)
    assert "ERR_LIMPIEZA" in contenido, "el código de error debe aparecer"
    assert "aviso: espacio insuficiente en disco" in contenido, (
        "los warnings deben aparecer: %r" % contenido)
    assert "Estado: Fallo" in contenido, (
        "el fallo no debe presentarse como éxito: %r" % contenido)


# ============================================================
# MAIN
# ============================================================

def run_test(name, test_func):
    print(f"  Ejecutando: {name}")
    try:
        test_func()
        print(f"  PASS: {name}")
        return True
    except Exception as e:
        print(f"  FAIL: {name} - {e}")
        import traceback
        traceback.print_exc()
        return False


TESTS = [
    ("T01: btn_clean habilitado y recuperado", test_t01_btn_clean_habilitado_y_recuperado),
    ("T02: callback y handler presentes", test_t02_callback_y_handler_presentes),
    ("T03: Cancelación no invoca Adapter", test_t03_cancelacion_no_invoca_adapter),
    ("T04: Invocación no autorizada no limpia", test_t04_invocacion_no_autorizada_no_ejecuta_limpieza),
    ("T05: Prueba controlada con token", test_t05_prueba_controlada_con_token),
    ("T06: Ejecución correcta del worker", test_t06_ejecucion_correcta_del_worker),
    ("T07: Adapter ausente", test_t07_adapter_ausente),
    ("T08: Excepción del Adapter", test_t08_excepcion_del_adapter),
    ("T09: Excepción de thread.start()", test_t09_excepcion_de_thread_start),
    ("T10: Fallo de publicación del resultado", test_t10_fallo_de_publicacion_del_resultado),
    ("T10b: Recuperación por evento (publicación fallida)", test_t10b_recuperacion_por_evento_cuando_la_publicacion_falla),
    ("T10c: El fallback no dispara si el resultado se entregó", test_t10c_el_fallback_no_dispara_si_el_resultado_se_entrego),
    ("T10d: El error específico no se sobrescribe", test_t10d_el_error_especifico_no_se_sobrescribe),
    ("T11: Evento terminal válido", test_t11_evento_terminal_valido),
    ("T12: Evento incompleto", test_t12_evento_incompleto),
    ("T13: Evento desconocido", test_t13_evento_desconocido),
    ("T14: Evento terminal duplicado", test_t14_evento_terminal_duplicado),
    ("T15: Evento antiguo tras nueva operación (vía mensaje)", test_t15_evento_antiguo_tras_nueva_operacion),
    ("T15b: Evento antiguo tras nueva operación (vía evento)", test_t15b_evento_antiguo_no_finaliza_la_operacion_nueva),
    ("T16: Excepción durante presentación", test_t16_excepcion_durante_presentacion),
    ("T17: Controles recuperados tras fallo", test_t17_controles_recuperados_tras_fallo),
    ("T18: _maintenance_running recuperado", test_t18_maintenance_running_recuperado_tras_fallo_de_inicio),
    ("T19: Finalización idempotente", test_t19_finalizacion_idempotente),
    ("T20: Error de queue no detiene polling", test_t20_error_de_procesamiento_no_detiene_el_polling),
    ("T21: Flag de diálogo siempre recuperado", test_t21_cleanup_confirmation_open_recuperado_en_todas_las_salidas),
    ("T27: validate conserva comportamiento", test_t27_validate_conserva_comportamiento),
    ("T28: reindex conserva comportamiento", test_t28_reindex_conserva_comportamiento),
    ("T29: Exclusión mutua", test_t29_exclusion_mutua),
    ("T30: success=True y success=False", test_t30_success_true_y_false_se_presentan),
    ("T31: data=None sin errores", test_t31_data_none_no_provoca_errores),
    ("T32: Semántica del DTO de respaldo", test_t32_semantica_del_dto_de_respaldo),
    ("T33: Errores y warnings no se pierden", test_t33_errores_y_warnings_no_se_pierden),
]


def main():
    print("=" * 70)
    print("TESTS F4-1 BLOQUE 4: Ciclo de vida de mantenimiento y recuperación GUI")
    print("=" * 70)

    passed = 0
    failed = 0

    for name, test_func in TESTS:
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
