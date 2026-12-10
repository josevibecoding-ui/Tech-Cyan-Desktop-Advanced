#!/usr/bin/env python3
"""F4-1 Bloque 5 — estabilización: contrato de btn_clean, DTO y RA-01/RA-02.

Ejecuta código productivo de `MainWindow`. Los dobles sustituyen solo widgets,
`after()` y el Adapter. Sin display, sin BD real y sin limpieza real.
"""

import sys
import time
import queue
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

repo_root = Path(__file__).resolve().parents[2]
for p in (repo_root, repo_root / "src",
          repo_root / "vendor" / "document_engine" / "src",
          Path(__file__).resolve().parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import tech_cyan.ui.main_window as mw
from tech_cyan.ui.main_window import MainWindow
import f4_1_compat as compat
from documental.models import OperationResult


class FakeText:
    def __init__(self):
        self.content = ""
        self.configure_calls = []

    def configure(self, **kwargs):
        self.configure_calls.append(kwargs)

    def delete(self, *args):
        self.content = ""

    def insert(self, pos, text):
        self.content = text

    def set(self, value):
        self.value = value


class FakeStatus:
    def __init__(self):
        self.text = ""

    def set_status(self, text, status=None):
        self.text = text


class FakeButton:
    created: list = []

    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs
        self.state = kwargs.get("state", "normal")
        FakeButton.created.append(self)

    def configure(self, **kwargs):
        if "state" in kwargs:
            self.state = kwargs["state"]

    def grid(self, *args, **kwargs):
        pass


class FakeCard:
    def __init__(self, *args, **kwargs):
        pass

    def grid_columnconfigure(self, *args, **kwargs):
        pass

    def grid_rowconfigure(self, *args, **kwargs):
        pass


class FakeLabel:
    def __init__(self, *args, **kwargs):
        pass

    def grid(self, *args, **kwargs):
        pass


class FakeAfter:
    def __init__(self):
        self.calls = 0

    def __call__(self, delay, callback, *args):
        self.calls += 1


class FakeAdapter:
    def __init__(self, close_error=None):
        self.calls = []
        self.close_calls = 0
        self.close_error = close_error

    def clean_derived_data(self):
        self.calls.append("clean_derived_data")
        return OperationResult.success_result("ok", {"items_removed": 1})

    def close(self):
        self.close_calls += 1
        if self.close_error:
            raise self.close_error


def bare_app(adapter=None, job_queue=None, after=None):
    obj = MainWindow.__new__(MainWindow)
    obj.__dict__.update({
        "adapter": adapter or FakeAdapter(),
        "history_service": compat.history_service_stub(),
        "_closing": False,
        "_maintenance_running": False,
        "_cleanup_confirmation_open": False,
        "_cleanup_auth_token": None,
        "_operation_token": 0,
        "_current_operation_token": 0,
        "_last_completed_token": None,
        "_outcome_communicated": False,
        "_worker_finished_event": threading.Event(),
        "_maintenance_thread": None,
        "_shutdown_pending": False,
        "_shutdown_started": False,
        "_shutdown_retry_pending": False,
        "_shutdown_completed": False,
        "_shutdown_timed_out": False,
        "_shutdown_deadline": None,
        "_adapter_close_failed": False,
        "_adapter_close_error": None,
        "_shutdown_retry_error": None,
        "_job_queue": job_queue if job_queue is not None else queue.Queue(),
        "after": after or FakeAfter(),
        "destroy": lambda: None,
        "btn_validar_motor": FakeButton(),
        "btn_reindexar_coleccion": FakeButton(),
        "btn_clean": FakeButton(),
        "maintenance_result": FakeText(),
        "sidebar_status": FakeStatus(),
        "maint_progress": FakeText(),
        # Atributos nuevos requeridos por MainWindow.__init__
        "_engine_status_refreshing": False,
        "_shutdown_cancel_event": threading.Event(),
        "_proc_buttons": {},
        "_operation_running": False,
    })
    return obj


@pytest.mark.isolated
def test_btn_clean_identificador_estado_y_callback():
    """Etapa 3: btn_clean es el widget visible, nace normal y apunta al handler."""
    FakeButton.created.clear()
    obj = bare_app()
    obj.FONTS = {k: object() for k in mw.FONT_SPECS}
    with patch.object(mw, "ModernCard", FakeCard), \
         patch.object(mw, "ModernButton", FakeButton), \
         patch.object(mw.ctk, "CTkLabel", FakeLabel), \
         patch.object(mw.ctk, "CTkFont", lambda *a, **k: object()):
        MainWindow._create_maint_card(
            obj, None, "🗑️", "Limpiar Datos Derivados", "desc",
            "destructive", obj._on_cleanup_requested)

    assert hasattr(obj, "btn_clean")
    btn = FakeButton.created[-1]
    assert obj.btn_clean is btn
    assert btn.state == "normal", "debe nacer habilitado"
    assert btn.kwargs["variant"] == "destructive"
    assert btn.kwargs["command"] == obj._on_cleanup_requested
    assert "btn_limpiar_datos_derivados" not in obj.__dict__, "sin alias duplicado"


@pytest.mark.isolated
def test_token_one_shot_en_firma_actual():
    """Etapas 4/5: sin token no hay Adapter; con token, una sola ejecución."""
    obj = bare_app()
    MainWindow._run_maintenance(obj, "clean_derived_data", "Limpiar Datos Derivados",
                                obj.adapter.clean_derived_data)
    obj._worker_finished_event.wait(2)
    assert obj.adapter.calls == []

    obj._cleanup_auth_token = object()
    MainWindow._run_maintenance(obj, "clean_derived_data", "Limpiar Datos Derivados",
                                obj.adapter.clean_derived_data)
    obj._worker_finished_event.wait(2)
    assert obj.adapter.calls == ["clean_derived_data"]
    assert obj._cleanup_auth_token is None, "el token se consume antes de invocar"


@pytest.mark.isolated
@pytest.mark.parametrize("success,data,expected", [
    (True, {"items_removed": 5, "errors": []}, "Elementos eliminados: 5"),
    (True, {"items_removed": 0, "errors": []}, "no contenía datos derivados"),
    (False, {"items_removed": 2, "backup_available": True,
             "restoration_possible": True, "errors": []}, "Restauración posible: Sí"),
    (False, None, "No hay información estructurada sobre el estado del respaldo"),
    (False, {"items_removed": 0, "backup_available": False,
             "restoration_possible": False, "errors": []}, "No hay respaldo válido"),
    (False, {"items_removed": 1, "backup_available": True,
             "restoration_possible": True, "errors": ["e"]}, "Errores registrados"),
    (True, {"items_removed": 3, "backup_available": True,
            "restoration_possible": True, "errors": ["e"]}, "Respaldo conservado"),
    (True, {"items_removed": 3, "backup_available": False,
            "restoration_possible": False, "errors": ["e"]}, "Errores registrados"),
])
def test_dto_ocho_escenarios(success, data, expected):
    """Etapa 5: ocho escenarios DTO sobre el presentador productivo."""
    obj = bare_app()
    result = OperationResult(success=success, message="msg", data=data, error="E1")
    MainWindow._display_cleanup_result(obj, result)
    assert obj.maintenance_result.content
    assert expected in obj.maintenance_result.content, obj.maintenance_result.content
    if not success:
        assert "Estado: Fallo" in obj.maintenance_result.content


@pytest.mark.isolated
def test_ra01_polling_con_plazo_vencido():
    """Etapa 6: vencido el plazo, el polling se detiene sin cerrar el Adapter."""
    release = threading.Event()
    started = threading.Event()

    def worker():
        started.set()
        release.wait(3)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    started.wait(1)
    after = FakeAfter()
    obj = bare_app(after=after)
    obj._closing = True
    obj._maintenance_running = True
    obj._maintenance_thread = thread
    obj._shutdown_deadline = time.monotonic() - 1
    try:
        MainWindow._process_job_queue(obj)
        assert obj._shutdown_timed_out is True
        assert obj._shutdown_completed is True
        assert obj.adapter.close_calls == 0, "no cerrar recursos que el worker usa"
        assert after.calls == 0, "no reprogramar polling tras el timeout"
        assert "No se pudo" in obj.sidebar_status.text or "abortado" in obj.sidebar_status.text
    finally:
        release.set()
        thread.join(2)


@pytest.mark.isolated
def test_ra02_estado_de_cierre_verificable():
    """Etapa 7: close() fallido deja error verificable y mensaje visible."""
    error = RuntimeError("close falló")
    obj = bare_app(adapter=FakeAdapter(close_error=error))
    MainWindow._finalize_shutdown(obj)
    assert obj._shutdown_completed is True
    assert obj._adapter_close_failed is True
    assert obj._adapter_close_error is error
    assert "No se pudieron liberar" in obj.sidebar_status.text
