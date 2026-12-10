#!/usr/bin/env python3
"""
Pruebas deterministas del apagado coordinado de MainWindow (SHUT-01 a SHUT-15).

Estas pruebas ejecutan el CÓDIGO PRODUCTIVO REAL: la instancia se construye con
`MainWindow.__new__(MainWindow)` (sin invocar `ctk.CTk.__init__`, que exige
display) y se invocan los métodos reales de `MainWindow` sobre ella.

NO se reimplementa la lógica de cierre: los dobles solo sustituyen el Adapter,
los widgets y `after()`/`destroy()` (que son métodos no-data y por tanto pueden
sombrearse desde `obj.__dict__`).
"""

import sys
import queue
import threading
import logging
from pathlib import Path
from unittest.mock import patch

repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
src_ui = repo_root / "src" / "tech_cyan" / "ui"
src_pkg = repo_root / "src"
tests_dir = Path(__file__).resolve().parent

for p in (repo_root, src_pkg, engine_src, src_ui, tests_dir):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from tech_cyan.ui.main_window import MainWindow
import f4_1_compat as compat
from documental.models import OperationResult, CleanupReportDTO


class DeterministicAfterStub:
    """Stub de `after()`: registra los callbacks pendientes y permite dispararlos."""

    def __init__(self):
        self.pending = []          # [(delay_ms, callback)]
        self.calls = 0             # número de invocaciones
        self.fail_next = False     # provocar RuntimeError en la próxima llamada

    def __call__(self, delay_ms, callback, *args):
        self.calls += 1
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("after() falló (simulado)")
        self.pending.append((delay_ms, callback))
        return f"after#{self.calls}"

    def fire_next(self):
        """Dispara el callback pendiente más antiguo y lo devuelve."""
        assert self.pending, "no hay callback pendiente"
        _, callback = self.pending.pop(0)
        callback()
        return callback

    def fire_all(self):
        """Dispara todos los callbacks pendientes uno a uno."""
        fired = 0
        while self.pending:
            self.fire_next()
            fired += 1
        return fired

    def fire_retry(self):
        """Dispara el primer callback de reintento de apagado pendiente."""
        for i, (_, cb) in enumerate(self.pending):
            if getattr(cb, "__name__", "") == "_on_shutdown_retry":
                del self.pending[i]
                cb()
                return cb
        raise AssertionError("no hay callback de reintento de apagado pendiente")

    def retry_count(self):
        """Callbacks de reintento de apagado todavía pendientes."""
        return sum(
            1 for _, cb in self.pending
            if getattr(cb, "__name__", "") == "_on_shutdown_retry"
        )


class RecordingAdapter:
    """Adapter mínimo: registra las llamadas a `close()` y puede fallar al cerrar."""

    def __init__(self, close_error=None, events=None):
        self.close_calls = 0
        self.close_error = close_error
        self.events = events if events is not None else []

    def close(self):
        self.close_calls += 1
        self.events.append("close")
        if self.close_error is not None:
            raise self.close_error

    def clean_derived_data(self):
        dto = CleanupReportDTO(
            items_removed=3,
            backup_available=False,
            restoration_possible=False,
            errors=[],
        )
        return OperationResult.success_result("Limpieza completada", dto.to_dict())

    def validate_engine(self):
        return OperationResult.success_result("Validación OK", {
            "integrity_sqlite": "ok",
            "foreign_key_issues": 0,
            "fts_coherence": True,
            "documents_without_hash": 0,
            "pending_ocr_pages": 0,
        })

    def reindex_collection(self):
        return OperationResult.success_result("Reindexación OK", {
            "fts_rebuild": 10,
            "ocr_processed": 5,
            "validation": "ok",
        })


class FakeWidget:
    """Widget falso: registra los accesos y puede provocar excepción."""

    def __init__(self, name, accesses, error=None):
        self.name = name
        self.accesses = accesses
        self.error = error
        self.value = None
        self.state = "normal"
        self.text = ""

    def configure(self, **kwargs):
        self.accesses.append(f"{self.name}.configure")
        if self.error is not None:
            raise self.error
        if "state" in kwargs:
            self.state = kwargs["state"]
        if "text" in kwargs:
            self.text = kwargs["text"]

    def insert(self, *args):
        self.accesses.append(f"{self.name}.insert")

    def delete(self, *args):
        self.accesses.append(f"{self.name}.delete")

    def set(self, value):
        self.accesses.append(f"{self.name}.set")
        self.value = value

    def set_status(self, text, status=None):
        self.accesses.append(f"{self.name}.set_status")
        self.text = text


class DestroyStub:
    """Stub de `destroy()`: cuenta invocaciones y registra el orden de eventos."""

    def __init__(self, events, error=None):
        self.events = events
        self.error = error
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        self.events.append("destroy")
        if self.error is not None:
            raise self.error


def make_app(close_error=None, destroy_error=None, job_queue=None):
    """Construye una instancia real de MainWindow (sin display) con dobles mínimos."""
    events = []
    accesses = []
    obj = MainWindow.__new__(MainWindow)

    adapter = RecordingAdapter(close_error=close_error, events=events)
    after_stub = DeterministicAfterStub()
    destroy_stub = DestroyStub(events, error=destroy_error)

    # `after` y `destroy` son métodos de clase (descriptores NO-data): la instancia
    # tiene prioridad, por lo que `obj.after(...)` usa el stub.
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
        "_worker_finished_event": threading.Event(),
        "_maintenance_thread": None,
        "_job_queue": job_queue if job_queue is not None else queue.Queue(),
        "_job_results": {},
        "after": after_stub,
        "destroy": destroy_stub,
        "_after": after_stub,
        "_destroy_stub": destroy_stub,
        "_events": events,
        "_accesses": accesses,
        # Nombres reales consultados por el producto (btn_clean = contrato único).
        "btn_validar_motor": FakeWidget("btn_validar_motor", accesses),
        "btn_reindexar_coleccion": FakeWidget("btn_reindexar_coleccion", accesses),
        "btn_clean": FakeWidget("btn_clean", accesses),
        "status_label": FakeWidget("status_label", accesses),
        "progress_bar": FakeWidget("progress_bar", accesses),
        "maintenance_result": FakeWidget("maintenance_result", accesses),
        # Atributos nuevos requeridos por MainWindow.__init__
        "_engine_status_refreshing": False,
        "_shutdown_cancel_event": threading.Event(),
        "_proc_buttons": {},
        "_operation_running": False,
        "_shutdown_deadline": None,
        "_shutdown_timed_out": False,
    })
    obj.__dict__["sidebar_status"] = obj.__dict__["status_label"]
    obj.__dict__["maint_progress"] = obj.__dict__["progress_bar"]
    return obj


def start_blocked_worker():
    """Arranca un hilo worker vivo y bloqueado; devuelve (hilo, evento de liberación)."""
    release = threading.Event()
    started = threading.Event()

    def worker():
        started.set()
        release.wait(5.0)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    started.wait(1.0)
    return thread, release


# ============================================================
# PRUEBAS DE APAGADO COORDINADO (SHUT-01 a SHUT-15)
# ============================================================

def test_shut_01_no_worker():
    """SHUT-01: sin worker vivo se cierra el Adapter y se destruye la ventana."""
    obj = make_app()

    MainWindow._do_shutdown(obj)

    assert obj.adapter.close_calls == 1, "el Adapter debe cerrarse exactamente una vez"
    assert obj._destroy_stub.calls == 1, "la ventana debe destruirse exactamente una vez"
    assert obj._shutdown_completed is True
    assert obj._shutdown_started is True


def test_shut_02_worker_alive_then_finished():
    """SHUT-02: con worker vivo se programa un reintento; al terminar, se cierra."""
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread

    MainWindow._do_shutdown(obj)

    assert obj.adapter.close_calls == 0, "no se cierra el Adapter con el worker vivo"
    assert obj._destroy_stub.calls == 0, "no se destruye la ventana con el worker vivo"
    assert obj._shutdown_retry_pending is True
    assert obj._after.calls == 1, "debe programarse un único reintento"
    assert obj._after.retry_count() == 1

    release.set()
    thread.join(2.0)
    assert not thread.is_alive(), "el worker debe haber terminado"

    obj._after.fire_retry()

    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_retry_pending is False


def test_shut_03_double_closing_single_retry():
    """SHUT-03: dos on_closing() con worker vivo NO duplican el callback de reintento.

    Con la guarda terminal en `_shutdown_completed`, la protección contra el
    callback duplicado la aporta `_shutdown_retry_pending`.
    """
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread

    try:
        MainWindow.on_closing(obj)
        MainWindow.on_closing(obj)
    finally:
        release.set()
        thread.join(2.0)

    assert obj._after.calls == 1, "dos on_closing() no deben duplicar el callback de reintento"
    assert obj._after.retry_count() == 1, "debe quedar exactamente un reintento pendiente"
    assert obj.adapter.close_calls == 0, "con el worker vivo no se cierra el Adapter"
    assert obj._destroy_stub.calls == 0


def test_shut_04_worker_finished_detected_single_shutdown():
    """SHUT-04: el mensaje de cola detecta la finalización y produce un solo apagado."""
    obj = make_app()
    obj._closing = True
    obj._shutdown_pending = True
    obj._job_queue.put(("worker_finished", "validate_engine"))
    obj._worker_finished_event.set()

    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_pending is False

    # Segunda pasada: el apagado ya completado no se repite
    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el apagado no debe repetirse"
    assert obj._destroy_stub.calls == 1


def test_shut_05_repeated_close_requests():
    """SHUT-05: N on_closing() repetidos dejan un solo cierre; _run_maintenance no resetea."""
    obj = make_app()

    for _ in range(5):
        MainWindow.on_closing(obj)

    assert obj._destroy_stub.calls == 1, "destroy() debe ejecutarse una sola vez"
    assert obj.adapter.close_calls == 1, "el Adapter debe cerrarse una sola vez"

    # _run_maintenance NO debe resetear _shutdown_started (semántica "apagado iniciado")
    obj2 = make_app()
    MainWindow._do_shutdown(obj2)
    assert obj2._shutdown_started is True

    compat.run_maintenance(obj2, "validate_engine")

    assert obj2._shutdown_started is True, "_run_maintenance no debe resetear _shutdown_started"
    obj2._worker_finished_event.wait(2.0)


def test_shut_06_adapter_close_error_recorded():
    """SHUT-06: si adapter.close() falla se conserva la evidencia y el cierre continúa."""
    error = RuntimeError("fallo simulado en adapter.close()")
    obj = make_app(close_error=error)
    logger = logging.getLogger("tech_cyan.ui.main_window")

    with patch.object(logger, "error") as mock_error:
        MainWindow._do_shutdown(obj)

    assert obj._adapter_close_failed is True, "debe registrarse el fallo de adapter.close()"
    assert obj._adapter_close_error is error, "debe conservarse la excepción original"
    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1, "el cierre no debe quedar bloqueado por el error"
    assert mock_error.call_count == 1, "el fallo de adapter.close() debe registrarse en el log"


def test_shut_07_no_widget_access_after_destroy():
    """SHUT-07: tras destroy(), _process_job_queue no accede a ningún widget."""
    obj = make_app()
    obj._closing = True
    obj._shutdown_started = True
    obj._shutdown_completed = True  # destroy() ya ejecutado
    obj._job_queue.put(("maintenance_result", ("validate_engine", obj.adapter.validate_engine())))
    obj._job_queue.put(("error", "error pendiente en cola"))

    before = list(obj._accesses)
    MainWindow._process_job_queue(obj)

    assert obj._accesses == before, "tras destroy() no se debe acceder a ningún widget"


def test_shut_08_stale_retry_callback():
    """SHUT-08: un callback de reintento disparado tras completar el apagado no duplica."""
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread

    MainWindow._do_shutdown(obj)
    assert obj._after.calls == 1

    release.set()
    thread.join(2.0)

    stale_callback = obj._after.fire_retry()  # el reintento completa el apagado
    assert obj._destroy_stub.calls == 1
    assert obj.adapter.close_calls == 1

    stale_callback()  # callback tardío tras completar el apagado

    assert obj._destroy_stub.calls == 1, "el callback tardío no debe duplicar destroy()"
    assert obj.adapter.close_calls == 1, "el callback tardío no debe volver a cerrar el Adapter"


def test_shut_09_other_messages_ignored_during_closing():
    """SHUT-09: durante el cierre, documents_loaded/search_results/ask_result no tocan widgets."""
    obj = make_app()
    obj._closing = True
    obj._shutdown_started = True
    obj._job_queue.put(("documents_loaded", obj.adapter.validate_engine()))
    obj._job_queue.put(("search_results", obj.adapter.validate_engine()))
    obj._job_queue.put(("ask_result", obj.adapter.validate_engine()))
    obj._job_queue.put(("maintenance_result", ("validate_engine", obj.adapter.validate_engine())))
    obj._job_queue.put(("error", "error pendiente en cola"))

    before = list(obj._accesses)
    MainWindow._process_job_queue(obj)

    assert obj._accesses == before, "durante el cierre no se debe acceder a ningún widget"

    # Control positivo: el método real sí accede a los widgets cuando se invoca
    compat.display_result(obj, ("validate_engine", obj.adapter.validate_engine()))
    assert len(obj._accesses) > len(before), "control positivo: _display_maintenance_result sí toca widgets"


def test_shut_10_event_triggers_shutdown():
    """SHUT-10: _worker_finished_event activada hace que _process_job_queue dispare el apagado."""
    obj = make_app()
    obj._closing = True
    obj._shutdown_pending = True
    obj._worker_finished_event.set()

    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el evento debe disparar el apagado"
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_pending is False


def test_shut_11_shutdown_pending_only_with_closing():
    """SHUT-11: _shutdown_pending solo se activa cuando _closing es True."""
    obj = make_app()
    assert obj._closing is False
    assert obj._shutdown_pending is False

    # Sin cierre en curso, procesar la cola no activa _shutdown_pending
    obj._job_queue.put(("worker_finished", "validate_engine"))
    MainWindow._process_job_queue(obj)

    assert obj._closing is False
    assert obj._shutdown_pending is False, "_shutdown_pending no debe activarse sin _closing"

    # on_closing() marca _closing y THEN activa _shutdown_pending
    obj._maintenance_running = True
    MainWindow.on_closing(obj)

    assert obj._closing is True
    assert obj._shutdown_pending is True


def test_shut_12_finalize_shutdown_idempotent():
    """SHUT-12: _finalize_shutdown invocada dos veces cierra y destruye una sola vez."""
    obj = make_app()

    MainWindow._finalize_shutdown(obj)
    MainWindow._finalize_shutdown(obj)

    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


def test_shut_13_after_failure_never_closes_with_live_worker():
    """SHUT-13: si after() lanza excepción con el worker VIVO, el Adapter NO se cierra.

    El cierre queda pendiente y re-derivable: cuando el worker termina, otra
    invocación de _do_shutdown() lo completa.
    """
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread
    obj._after.fail_next = True
    logger = logging.getLogger("tech_cyan.ui.main_window")

    with patch.object(logger, "error") as mock_error:
        MainWindow._do_shutdown(obj)

    # Invariante de seguridad: con el worker vivo el Adapter NO se cierra
    assert obj.adapter.close_calls == 0, "el Adapter NO debe cerrarse con el worker vivo"
    assert obj._destroy_stub.calls == 0, "la ventana no debe destruirse con el worker vivo"
    assert obj._shutdown_retry_pending is False, "no debe quedar un reintento pendiente"
    assert obj._shutdown_retry_error is not None, "debe conservarse el fallo de after()"
    assert isinstance(obj._shutdown_retry_error, RuntimeError)
    assert obj._shutdown_completed is False
    assert mock_error.call_count == 1, "el fallo de after() debe registrarse en el log"

    # Re-derivación: cuando el worker termina, otra ruta completa el apagado
    release.set()
    thread.join(2.0)
    MainWindow._do_shutdown(obj)

    assert obj.adapter.close_calls == 1, "tras terminar el worker el Adapter debe cerrarse"
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


def test_shut_13b_polling_redrives_after_after_failure():
    """SHUT-13b: tras el fallo de after(50), el polling re-deriva el apagado.

    Regresión del defecto residual: `after(50)` muere con el worker vivo y
    `_shutdown_pending == False`; el apagado debe completarse SOLO, por polling,
    sin una segunda solicitud de cierre del usuario.
    """
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread
    obj._after.fail_next = True

    # Ventana de carrera: _maintenance_running=False y el hilo sigue vivo
    MainWindow.on_closing(obj)

    assert obj._closing is True
    assert obj._shutdown_pending is False, "sin _shutdown_pending la vía de re-derivación es el polling"
    assert obj.adapter.close_calls == 0, "el Adapter NO debe cerrarse con el worker vivo"
    assert obj._destroy_stub.calls == 0
    assert obj._shutdown_retry_error is not None, "debe conservarse el fallo de after()"

    # El worker termina y deja su mensaje de finalización en la cola
    release.set()
    thread.join(2.0)
    obj._job_queue.put(("worker_finished", "validate_engine"))

    # El polling re-deriva el apagado: no hace falta una segunda solicitud de cierre
    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el polling debe completar el apagado"
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


def test_shut_14_after_failure_then_success():
    """SHUT-14: after() falla la 1ª vez y luego tiene éxito; el cierre se completa.

    1ª llamada: se registra el error y NO se finaliza (el worker sigue vivo).
    2ª llamada (re-derivación) con after() funcionando: programa el reintento.
    Al dispararlo, con el worker ya terminado, el Adapter se cierra.
    """
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread
    obj._after.fail_next = True

    # 1ª llamada: after() falla -> se registra el error y NO se finaliza
    MainWindow._do_shutdown(obj)
    assert obj.adapter.close_calls == 0, "con el worker vivo no se puede cerrar"
    assert obj._destroy_stub.calls == 0
    assert obj._shutdown_retry_error is not None

    # 2ª llamada (re-derivación) con after() funcionando: programa el reintento
    MainWindow._do_shutdown(obj)
    assert obj._after.calls == 2, "la 2ª llamada a after() debe tener éxito"
    assert obj._after.retry_count() == 1, "debe quedar un reintento programado"
    assert obj.adapter.close_calls == 0

    # El worker termina: el reintento ya puede cerrar el Adapter
    release.set()
    thread.join(2.0)
    obj._after.fire_retry()

    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


def test_shut_16_adapter_never_closed_while_thread_alive():
    """SHUT-16: barrido: con el worker VIVO, adapter.close() no se invoca en ninguna ruta."""
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread

    # Ruta 1: _do_shutdown()
    MainWindow._do_shutdown(obj)
    assert obj.adapter.close_calls == 0, "R1: _do_shutdown no debe cerrar con el worker vivo"

    # Ruta 2: on_closing()
    MainWindow.on_closing(obj)
    assert obj.adapter.close_calls == 0, "R2: on_closing no debe cerrar con el worker vivo"

    # Ruta 3: _process_job_queue() con un mensaje worker_finished
    obj._shutdown_pending = True
    obj._job_queue.put(("worker_finished", "validate_engine"))
    MainWindow._process_job_queue(obj)
    assert obj.adapter.close_calls == 0, "R3: el polling no debe cerrar con el worker vivo"

    # Ruta 4: disparo del callback de reintento
    obj._after.fire_retry()
    assert obj.adapter.close_calls == 0, "R4: el reintento no debe cerrar con el worker vivo"
    assert obj._destroy_stub.calls == 0, "la ventana no debe destruirse con el worker vivo"

    # Solo tras terminar el worker puede cerrarse el Adapter
    release.set()
    thread.join(2.0)
    obj._after.fire_retry()

    assert obj.adapter.close_calls == 1, "con el worker terminado el Adapter se cierra"
    assert obj._destroy_stub.calls == 1


def test_shut_15_close_before_destroy():
    """SHUT-15: el Adapter se cierra ANTES de destruir la ventana."""
    obj = make_app()

    MainWindow._do_shutdown(obj)

    assert obj._events == ["close", "destroy"], "el orden debe ser close -> destroy"


def test_shut_17_polling_redrive_no_duplicate_callbacks():
    """SHUT-17: la re-derivación por polling no duplica el callback de reintento."""
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread
    obj._closing = True
    obj._shutdown_pending = True

    # Primera re-derivación: el worker sigue vivo -> se programa un reintento
    obj._job_queue.put(("worker_finished", "validate_engine"))
    MainWindow._process_job_queue(obj)

    assert obj._after.retry_count() == 1, "debe quedar un único callback de reintento"
    assert obj.adapter.close_calls == 0, "con el worker vivo no se cierra el Adapter"

    # Segunda re-derivación con el worker aún vivo: no debe crecer el número de reintentos
    obj._job_queue.put(("worker_finished", "validate_engine"))
    MainWindow._process_job_queue(obj)

    assert obj._after.retry_count() == 1, "la re-derivación no debe duplicar el callback de reintento"
    assert obj.adapter.close_calls == 0
    assert obj._destroy_stub.calls == 0

    # Al terminar el worker, el reintento completa el apagado
    release.set()
    thread.join(2.0)
    obj._after.fire_retry()

    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1


def test_shut_18_polling_stops_after_completion():
    """SHUT-18: una vez completado el apagado, la rama de cierre no reprograma el polling."""
    obj = make_app()

    MainWindow._do_shutdown(obj)
    assert obj._shutdown_completed is True
    assert obj.adapter.close_calls == 1
    assert obj._destroy_stub.calls == 1

    obj._closing = True
    obj._worker_finished_event.set()
    obj._job_queue.put(("worker_finished", "validate_engine"))
    calls_before = obj._after.calls

    MainWindow._process_job_queue(obj)

    assert obj._after.calls == calls_before, "no debe programarse ningún callback tras completarse el apagado"
    assert obj.adapter.close_calls == 1, "no debe repetirse el cierre"
    assert obj._destroy_stub.calls == 1


def test_shut_19_shutdown_completes_without_second_user_request():
    """SHUT-19: ventana de carrera: el apagado se completa solo, sin una 2ª pulsación."""
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread
    obj._maintenance_running = True

    # El worker terminó y encoló su mensaje; el hilo principal lo procesa en la
    # rama NO-cierre y pone _maintenance_running = False, pero el hilo sigue vivo.
    obj._job_queue.put(("worker_finished", "validate_engine"))
    MainWindow._process_job_queue(obj)

    assert obj._maintenance_running is False, "la rama NO-cierre libera el estado de mantenimiento"
    assert thread.is_alive(), "el hilo sigue vivo en la ventana de carrera"

    # on_closing() cae en la ventana: _shutdown_pending NO se pone y after(50) falla
    obj._after.fail_next = True
    MainWindow.on_closing(obj)

    assert obj._closing is True
    assert obj._shutdown_pending is False
    assert obj.adapter.close_calls == 0, "el Adapter NO debe cerrarse con el worker vivo"
    assert obj._destroy_stub.calls == 0
    assert obj._shutdown_retry_error is not None

    # El worker termina (fija el evento) y el polling completa el apagado
    release.set()
    thread.join(2.0)
    obj._worker_finished_event.set()
    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el apagado debe completarse sin una segunda pulsación"
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


def test_shut_20_after_and_polling_both_fail():
    """SHUT-20: peor caso: after(50) y after(100) fallan con el worker VIVO (RA-01).

    Documenta el riesgo aceptado RA-01: el polling es la única vía de re-derivación.
    """
    obj = make_app()
    thread, release = start_blocked_worker()
    obj._maintenance_thread = thread
    obj._closing = True

    # after(50) falla: no se cierra el Adapter y queda registrada la evidencia
    obj._after.fail_next = True
    MainWindow._do_shutdown(obj)

    assert obj.adapter.close_calls == 0, "el Adapter NO debe cerrarse con el worker vivo"
    assert obj._destroy_stub.calls == 0
    assert obj._shutdown_retry_error is not None, "debe conservarse el fallo de after()"
    assert obj._shutdown_completed is False, "no se afirma un cierre exitoso"

    # after(100) (polling) también falla: el apagado sigue pendiente
    obj._after.fail_next = True
    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 0
    assert obj._destroy_stub.calls == 0
    assert obj._shutdown_completed is False, "no se afirma un cierre exitoso"

    # Recuperación: el worker termina y after() vuelve a funcionar
    release.set()
    thread.join(2.0)
    obj._job_queue.put(("worker_finished", "validate_engine"))
    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el tick de polling debe completar el apagado"
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


def test_shut_21_close_and_destroy_both_fail():
    """SHUT-21: si adapter.close() y destroy() fallan, el apagado no se propaga."""
    close_error = RuntimeError("fallo simulado en adapter.close()")
    destroy_error = RuntimeError("fallo simulado en destroy()")
    obj = make_app(close_error=close_error, destroy_error=destroy_error)
    logger = logging.getLogger("tech_cyan.ui.main_window")

    with patch.object(logger, "error") as mock_error:
        MainWindow._do_shutdown(obj)  # ninguna excepción debe escapar

    assert obj._adapter_close_failed is True
    assert obj._adapter_close_error is close_error
    assert obj._shutdown_completed is True
    assert mock_error.call_count == 2, "deben registrarse ambos errores"
    mensajes = [call.args[0] for call in mock_error.call_args_list]
    assert any("adapter.close()" in m for m in mensajes), "debe registrarse el fallo de close()"
    assert any("destroy()" in m for m in mensajes), "debe registrarse el fallo de destroy()"


def test_shut_22_duplicate_worker_finished_in_one_cycle():
    """SHUT-22: dos worker_finished en un solo ciclo producen un solo cierre."""
    obj = make_app()
    obj._closing = True
    obj._job_queue.put(("worker_finished", "validate_engine"))
    obj._job_queue.put(("worker_finished", "validate_engine"))

    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el latch _shutdown_completed corta la segunda derivación"
    assert obj._destroy_stub.calls == 1


def test_shut_23_queue_detection_without_event():
    """SHUT-23: detección solo por cola: el evento no es necesario para cerrar."""
    obj = make_app()
    obj._closing = True
    obj._job_queue.put(("worker_finished", "validate_engine"))
    assert not obj._worker_finished_event.is_set(), "precondición: el evento NO está activado"

    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "la ruta de cola debe bastar para cerrar"
    assert obj._destroy_stub.calls == 1
    assert not obj._worker_finished_event.is_set(), "la ruta de cola no debe activar el evento"


def test_shut_24_queue_full_worker_finished_uses_event():
    """SHUT-24: queue.Full al encolar worker_finished: el evento es la red de seguridad."""
    cola_llena = queue.Queue(maxsize=1)
    cola_llena.put(("documents_loaded", None))  # la cola está llena
    obj = make_app(job_queue=cola_llena)

    compat.run_maintenance(obj, "validate_engine")

    assert obj._worker_finished_event.wait(2.0), "el evento debe activarse aunque la cola esté llena"
    obj._maintenance_thread.join(2.0)
    assert not obj._maintenance_thread.is_alive(), "el worker no debe bloquearse con la cola llena"
    assert cola_llena.qsize() == 1, "el mensaje worker_finished no cupo en la cola"

    # El apagado se completa vía la ruta del evento
    obj._closing = True
    obj._shutdown_pending = True
    MainWindow._process_job_queue(obj)

    assert obj.adapter.close_calls == 1, "el evento debe completar el apagado"
    assert obj._destroy_stub.calls == 1


def test_shut_25_no_thread_with_maintenance_running():
    """SHUT-25: _maintenance_thread None con _maintenance_running True: el cierre sí procede."""
    obj = make_app()
    obj._maintenance_thread = None
    obj._maintenance_running = True

    MainWindow._do_shutdown(obj)

    assert obj.adapter.close_calls == 1, "sin hilo worker no hay operación en vuelo"
    assert obj._destroy_stub.calls == 1
    assert obj._shutdown_completed is True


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
    ("SHUT-01: Sin worker activo", test_shut_01_no_worker),
    ("SHUT-02: Worker vivo -> reintento -> cierre", test_shut_02_worker_alive_then_finished),
    ("SHUT-03: Doble on_closing -> un solo reintento", test_shut_03_double_closing_single_retry),
    ("SHUT-04: Finalización detectada -> un solo apagado", test_shut_04_worker_finished_detected_single_shutdown),
    ("SHUT-05: Cierre repetido", test_shut_05_repeated_close_requests),
    ("SHUT-06: Error en adapter.close()", test_shut_06_adapter_close_error_recorded),
    ("SHUT-07: Sin accesos a widgets tras destroy()", test_shut_07_no_widget_access_after_destroy),
    ("SHUT-08: Callback de reintento tardío", test_shut_08_stale_retry_callback),
    ("SHUT-09: Otros mensajes ignorados en cierre", test_shut_09_other_messages_ignored_during_closing),
    ("SHUT-10: Evento de finalización dispara apagado", test_shut_10_event_triggers_shutdown),
    ("SHUT-11: _shutdown_pending solo con _closing", test_shut_11_shutdown_pending_only_with_closing),
    ("SHUT-12: _finalize_shutdown idempotente", test_shut_12_finalize_shutdown_idempotent),
    ("SHUT-13: after() lanza excepción con worker vivo", test_shut_13_after_failure_never_closes_with_live_worker),
    ("SHUT-13b: El polling re-deriva tras el fallo de after()", test_shut_13b_polling_redrives_after_after_failure),
    ("SHUT-14: after() falla y luego tiene éxito", test_shut_14_after_failure_then_success),
    ("SHUT-15: close() antes de destroy()", test_shut_15_close_before_destroy),
    ("SHUT-16: Adapter nunca se cierra con worker vivo", test_shut_16_adapter_never_closed_while_thread_alive),
    ("SHUT-17: Re-derivación sin duplicar callbacks", test_shut_17_polling_redrive_no_duplicate_callbacks),
    ("SHUT-18: El polling termina tras completarse", test_shut_18_polling_stops_after_completion),
    ("SHUT-19: Apagado completo sin 2ª pulsación", test_shut_19_shutdown_completes_without_second_user_request),
    ("SHUT-20: after(50) y after(100) fallan (RA-01)", test_shut_20_after_and_polling_both_fail),
    ("SHUT-21: close() y destroy() fallan", test_shut_21_close_and_destroy_both_fail),
    ("SHUT-22: worker_finished duplicado en un ciclo", test_shut_22_duplicate_worker_finished_in_one_cycle),
    ("SHUT-23: Detección solo por cola", test_shut_23_queue_detection_without_event),
    ("SHUT-24: queue.Full -> ruta del evento", test_shut_24_queue_full_worker_finished_uses_event),
    ("SHUT-25: Sin hilo worker con mantenimiento activo", test_shut_25_no_thread_with_maintenance_running),
]


def main():
    print("=" * 70)
    print("TESTS F4-1 BLOQUE 5B-5: Apagado coordinado real de MainWindow")
    print("=" * 70)

    passed = 0
    failed = 0

    for name, test_func in TESTS:
        if run_test(name, test_func):
            passed += 1
        else:
            failed += 1

    print("\n" + "=" * 70)
    print(f"RESULTADOS: {passed} PASS, {failed} FAIL")
    print("=" * 70)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
