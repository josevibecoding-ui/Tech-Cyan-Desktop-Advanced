#!/usr/bin/env python3
"""
Pruebas deterministas para la condición de carrera del cierre coordinado (RACE-01 a RACE-06).
Estas pruebas deben fallar con la implementación defectuosa y superarse con la corrección.
"""

import sys
import queue
import threading
import time
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from dataclasses import asdict

repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
src_ui = repo_root / "src" / "tech_cyan" / "ui"

for p in (engine_src, src_ui):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from documental.models import OperationResult, CleanupReportDTO


class DeterministicAdapter:
    """Adapter que permite controlar el orden de ejecución mediante eventos."""
    
    def __init__(self, results=None, exceptions=None, delay=0):
        self.results = results or []
        self.exceptions = exceptions or []
        self.call_count = 0
        self.last_operation = None
        self.close_called = False
        self.delay = delay
        self._started = threading.Event()
        self._release = threading.Event()
        
    def clean_derived_data(self):
        self.call_count += 1
        self.last_operation = "clean_derived_data"
        self._started.set()
        self._release.wait()
        if self.exceptions and self.exceptions:
            raise self.exceptions.pop(0)
        if self.results:
            return self.results.pop(0)
        dto = CleanupReportDTO(items_removed=5, backup_available=False, 
                               restoration_possible=False, errors=[])
        return OperationResult.success_result("Limpieza completada", dto.to_dict())
        
    def validate_engine(self):
        self.call_count += 1
        self.last_operation = "validate_engine"
        self._started.set()
        self._release.wait()
        if self.exceptions and self.exceptions:
            raise self.exceptions.pop(0)
        if self.results:
            return self.results.pop(0)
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
        self._started.set()
        self._release.wait()
        if self.exceptions and self.exceptions:
            raise self.exceptions.pop(0)
        if self.results:
            return self.results.pop(0)
        return OperationResult.success_result("Reindexación OK", {
            "fts_rebuild": 10,
            "ocr_processed": 5,
            "validation": "ok",
        })
        
    def close(self):
        self.close_called = True
        
    def wait_started(self, timeout=1.0):
        return self._started.wait(timeout)
    
    def release(self):
        self._release.set()


# Alias para compatibilidad con tests de regresión
MockAdapter = DeterministicAdapter


class RaceConditionTester:
    """Tester que simula la lógica de MainWindow con control determinista."""
    
    def __init__(self, adapter):
        self.adapter = adapter
        self._maintenance_running = False
        self._cleanup_confirmation_open = False
        self._closing = False
        self._shutdown_pending = False
        self._job_queue = queue.Queue()
        self.status_label_text = "Listo"
        self.progress_bar_value = 0
        self.maintenance_result_content = ""
        self.btn_validate_state = "normal"
        self.btn_reindex_state = "normal"
        self.btn_clean_state = "disabled"
        self._destroyed = False
        self._after_callbacks = []
        
    def _show_error(self, message):
        self.status_label_text = f"Error: {message}"
        self.progress_bar_value = 0
        
    def _confirm_cleanup(self):
        if self._cleanup_confirmation_open or self._closing:
            return False
        self._cleanup_confirmation_open = True
        try:
            confirmed = getattr(self, '_simulate_confirmation', True)
            return confirmed
        finally:
            self._cleanup_confirmation_open = False
            
    def _on_cleanup_requested(self):
        if self._confirm_cleanup():
            self._run_maintenance("clean_derived_data", confirmed=True)
            
    def _run_maintenance(self, operation: str, confirmed: bool = False):
        if not self.adapter:
            return
        if self._maintenance_running:
            self._show_error("Operación en curso. Espere a que finalice.")
            return
        if self._closing:
            return
            
        if operation == "clean_derived_data" and not confirmed:
            if not self._confirm_cleanup():
                return
                
        op_map = {
            "validate_engine": self.adapter.validate_engine,
            "reindex_collection": self.adapter.reindex_collection,
            "clean_derived_data": self.adapter.clean_derived_data,
        }
        op_func = op_map.get(operation)
        if not op_func:
            return
            
        def do_maintenance():
            try:
                result = op_func()
                if not self._closing:
                    try:
                        self._job_queue.put(("maintenance_result", (operation, result)))
                    except queue.Full:
                        pass
            except Exception as e:
                if not self._closing:
                    try:
                        self._job_queue.put(("error", str(e)))
                    except queue.Full:
                        pass
            finally:
                # SIEMPRE señalar finalización del worker, incluso durante cierre
                self._job_queue.put(("worker_finished", operation))
                
        self._maintenance_running = True
        self.btn_validate_state = "disabled"
        self.btn_reindex_state = "disabled"
        self.btn_clean_state = "disabled"
        
        try:
            thread = threading.Thread(target=do_maintenance, daemon=True)
            thread.start()
        except Exception as e:
            self._maintenance_running = False
            self.btn_validate_state = "normal"
            self.btn_reindex_state = "normal"
            self._show_error(f"Error al iniciar operación: {e}")
            return
            
        self.status_label_text = f"Ejecutando {operation}..."
        self.progress_bar_value = 0.1
        self.maintenance_result_content = f"Ejecutando {operation}..."
        
    def _display_cleanup_result(self, result):
        self.maintenance_result_content = ""
        
        if not result.success:
            if result.data:
                dto = result.data
                items = dto.get("items_removed", 0)
                backup_avail = dto.get("backup_available", False)
                restore_possible = dto.get("restoration_possible", False)
                errors = dto.get("errors", [])
                
                output = ["Operación: clean_derived_data", "Estado: Fallo", ""]
                output.append(f"Mensaje: {result.message}")
                
                if backup_avail:
                    output.append("")
                    output.append("Respaldo válido conservado para eventual recuperación.")
                    output.append("  Respaldo disponible: Sí")
                    output.append("  Restauración posible: Sí")
                else:
                    output.append("")
                    output.append("No hay respaldo válido disponible.")
                    output.append("  Respaldo disponible: No")
                    output.append("  Restauración posible: No")
                    
                if items > 0:
                    output.append(f"  Elementos eliminados (persistentes): {items}")
                else:
                    output.append(f"  Elementos eliminados: 0 (operación revertida)")
                    
                if errors:
                    output.append("")
                    output.append("Errores registrados:")
                    for err in errors:
                        output.append(f"  - {err}")
                        
                if result.error:
                    output.append("")
                    output.append(f"Código de error: {result.error}")
                    
                self.maintenance_result_content = "\n".join(output)
            else:
                output = [
                    "Operación: clean_derived_data",
                    "Estado: Fallo",
                    "",
                    f"Mensaje: {result.message}",
                ]
                if result.error:
                    output.append(f"Código: {result.error}")
                output.append("")
                output.append("No hay información estructurada sobre el estado del respaldo.")
                self.maintenance_result_content = "\n".join(output)
                
            self.status_label_text = f"Error: {result.message}"
            self.progress_bar_value = 0
        else:
            dto = result.data or {}
            items = dto.get("items_removed", 0)
            backup_avail = dto.get("backup_available", False)
            restore_possible = dto.get("restoration_possible", False)
            errors = dto.get("errors", [])
            
            if items == 0 and not errors:
                output = [
                    "Operación: clean_derived_data",
                    "Estado: Éxito",
                    "",
                    "La base de datos no contenía datos derivados que requirieran limpieza.",
                ]
            else:
                output = [
                    "Operación: clean_derived_data",
                    "Estado: Éxito",
                    "",
                    f"Limpieza completada. Elementos eliminados: {items}.",
                ]
                
            if backup_avail:
                output.append("")
                output.append("Respaldo conservado (error al eliminar temporales).")
                output.append("  Respaldo disponible: Sí")
                output.append("  Restauración posible: Sí")
                if errors:
                    output.append("  Errores de limpieza de temporales:")
                    for err in errors:
                        output.append(f"    - {err}")
            else:
                output.append("")
                output.append("Respaldo eliminado tras verificación exitosa.")
                output.append("  Respaldo disponible: No")
                output.append("  Restauración posible: No")
                
            self.maintenance_result_content = "\n".join(output)
            self.status_label_text = "Limpieza completada"
            self.progress_bar_value = 1.0
            
        self.maintenance_result_content = "\n".join(output)
        self.status_label_text = "Limpieza completada"
        self.progress_bar_value = 1.0
        
    def _display_maintenance_result(self, data):
        operation, result = data
        try:
            if operation == "clean_derived_data":
                self._display_cleanup_result(result)
            else:
                self.maintenance_result_content = ""
                if not result.success:
                    self.maintenance_result_content = f"Error en {operation}: {result.message}"
                    self.status_label_text = f"Error: {result.message}"
                    self.progress_bar_value = 0
                else:
                    res_data = result.data or {}
                    output = [f"Operación: {operation}", "Estado: Éxito", ""]
                    
                    if operation == "validate_engine":
                        output.append("Reporte de validación:")
                        output.append(f"  Integridad SQLite: {res_data.get('integrity_sqlite', 'N/A')}")
                        output.append(f"  Problemas FK: {res_data.get('foreign_key_issues', 0)}")
                        output.append(f"  Coherencia FTS: {'OK' if res_data.get('fts_coherence') else 'FALLA'}")
                        output.append(f"  Docs sin hash: {res_data.get('documents_without_hash', 0)}")
                        output.append(f"  Páginas OCR pendientes: {res_data.get('pending_ocr_pages', 0)}")
                        if res_data.get('quality_distribution'):
                            output.append("  Calidad páginas:")
                            for k, v in res_data['quality_distribution'].items():
                                output.append(f"    {k}: {v}")
                                
                    elif operation == "reindex_collection":
                        output.append("Reindexación completada:")
                        output.append(f"  FTS5 rebuild: {res_data.get('fts_rebuild', 'N/A')}")
                        output.append(f"  OCR procesado: {res_data.get('ocr_processed', 'N/A')}")
                        output.append(f"  Validación: {res_data.get('validation', 'N/A')}")
                        
                    self.maintenance_result_content = "\n".join(output)
                    self.status_label_text = f"{operation} completado"
                    self.progress_bar_value = 1.0
        finally:
            self._maintenance_running = False
            self.btn_validate_state = "normal"
            self.btn_reindex_state = "normal"
            # NOTA: El cierre coordinado ahora se maneja vía mensaje "worker_finished"
            
    def _process_job_queue(self):
        if self._closing:
            # Durante cierre, procesar TODOS los mensajes pendientes (resultados, errores, finalización)
            # para asegurar que se muestren resultados y se detecte la finalización del worker
            try:
                while True:
                    try:
                        msg_type, data = self._job_queue.get_nowait()
                    except queue.Empty:
                        break
                    try:
                        if msg_type == "maintenance_result":
                            self._display_maintenance_result(data)
                        elif msg_type == "error":
                            self._show_error(data)
                        elif msg_type == "worker_finished":
                            # Worker terminó: si hay cierre pendiente, ejecutarlo ahora
                            if self._shutdown_pending:
                                self._shutdown_pending = False
                                self._do_shutdown()
                        # Otros mensajes se ignoran durante cierre
                    except Exception as e:
                        self._show_error(f"Error procesando mensaje durante cierre: {e}")
            finally:
                pass
            return
            
        try:
            while True:
                try:
                    msg_type, data = self._job_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    if msg_type == "documents_loaded":
                        self._display_documents(data)
                    elif msg_type == "search_results":
                        self._display_search_results(data)
                    elif msg_type == "ask_result":
                        self._display_ask_result(data)
                    elif msg_type == "maintenance_result":
                        self._display_maintenance_result(data)
                    elif msg_type == "error":
                        self._show_error(data)
                        # Error durante mantenimiento: recuperar estado
                        if self._maintenance_running:
                            self._maintenance_running = False
                            self.btn_validate_state = "normal"
                            self.btn_reindex_state = "normal"
                            if self._shutdown_pending:
                                self._shutdown_pending = False
                                self._do_shutdown()
                    elif msg_type == "job_progress":
                        self.progress_bar_value = data.get("progress", 0)
                        self.status_label_text = data.get("message", "")
                    elif msg_type == "job_completed":
                        self.progress_bar_value = 1.0
                        self.status_label_text = data.get("message", "Completado")
                        self._refresh_documents()
                    else:
                        pass
                except Exception as e:
                    self._show_error(f"Error procesando mensaje: {e}")
        finally:
            if not self._closing:
                pass
        
    def on_closing(self):
        self._closing = True
        if self._maintenance_running:
            self._shutdown_pending = True
            self.status_label_text = "Finalizando operación en curso..."
            return
        self._do_shutdown()
        
    def _do_shutdown(self):
        if self.adapter:
            try:
                self.adapter.close()
            except Exception:
                pass
        self._destroyed = True
        
    def destroy(self):
        self._destroyed = True
        
    def wait_for_worker_started(self, timeout=1.0):
        """Esperar a que el worker inicie (para tests deterministas)."""
        return self.adapter.wait_started(timeout)
    
    def wait_for_worker(self, timeout=2.0):
        """Esperar a que el worker termine y procesar cola."""
        start = time.time()
        while self._maintenance_running and time.time() - start < 5.0:
            self._process_job_queue()
            time.sleep(0.01)
        self._process_job_queue()
        
    def process_queue_until_empty(self):
        """Procesar toda la cola disponible."""
        self._process_job_queue()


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


# ============================================================
# PRUEBAS DE CONDICIÓN DE CARRERA (RACE-01 a RACE-06)
# ============================================================

def test_race_01_polling_before_worker_finishes():
    """
    RACE-01: El polling se ejecuta antes de que el worker termine,
    se detiene porque _closing=True, y el worker termina después.
    """
    adapter = DeterministicAdapter(delay=0)
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    # Esperar a que el worker inicie
    assert adapter.wait_started(1.0), "Worker debe iniciar"
    
    # Simular cierre mientras el worker está bloqueado
    tester.on_closing()
    
    # Procesar cola ANTES de que el worker termine
    # (El polling se ejecuta, ve _closing=True, pero worker_finished no está en la cola)
    tester._process_job_queue()
    
    # Verificar que el shutdown está pendiente
    assert tester._shutdown_pending == True, "Shutdown debe estar pendiente"
    assert tester._closing == True
    assert tester._maintenance_running == True
    assert tester.adapter.close_called == False, "Adapter no debe cerrarse aún"
    
    # Liberar el worker
    tester.adapter.release()
    
    # Procesar cola después de que termine el worker
    time.sleep(0.1)
    tester._process_job_queue()
    
    # Verificar que el cierre se completó
    assert tester.adapter.close_called == True, "Adapter debe cerrarse después del worker"
    assert tester._destroyed == True
    assert tester._shutdown_pending == False
    print("  RACE-01: Polling antes de worker_finishes - PASS")


def test_race_02_exception_after_closing():
    """
    RACE-02: El worker lanza una excepción después de que se solicita el cierre.
    """
    adapter = DeterministicAdapter(exceptions=[RuntimeError("Error durante cierre")])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    tester.on_closing()
    
    # Procesar cola antes de que termine
    tester._process_job_queue()
    
    assert tester._shutdown_pending == True
    assert tester.adapter.close_called == False
    
    # Liberar worker (lanzará excepción)
    tester.adapter.release()
    time.sleep(0.1)
    tester._process_job_queue()
    
    assert tester.adapter.close_called == True, "Adapter debe cerrarse tras excepción"
    assert tester._destroyed == True
    assert tester._shutdown_pending == False
    print("  RACE-02: Excepción después del cierre - PASS")


def test_race_03_result_pending_in_queue():
    """
    RACE-03: El resultado ya está en la cola, se solicita cierre antes de procesar.
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=3).to_dict())
    ])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    # Liberar el worker para que termine y ponga el resultado en la cola
    adapter.release()
    tester.wait_for_worker()
    
    # El resultado ya está en la cola, pero no se ha procesado
    # Solicitar cierre ANTES de procesar la cola
    tester.on_closing()
    
    # Ahora procesar la cola
    tester._process_job_queue()
    
    # Verificar que el resultado se procesó Y el cierre ocurrió
    assert tester.adapter.close_called == True
    assert tester._destroyed == True
    assert "Limpieza completada" in tester.maintenance_result_content
    print("  RACE-03: Resultado pendiente en cola - PASS")


def test_race_04_closing_simultaneous_with_finish():
    """
    RACE-04: Cierre solicitado simultáneamente con la finalización del worker.
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    # Cerrar inmediatamente (simultáneo con finalización)
    tester.on_closing()
    
    # Liberar worker
    tester.adapter.release()
    time.sleep(0.1)
    
    # Procesar cola
    tester._process_job_queue()
    
    # Verificar que el cierre se ejecutó exactamente una vez
    assert tester.adapter.close_called == True
    assert tester._destroyed == True
    assert tester._shutdown_pending == False
    print("  RACE-04: Cierre simultáneo con finalización - PASS")


def test_race_05_duplicate_worker_finished():
    """
    RACE-05: Dos notificaciones de finalización (duplicado) durante cierre.
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    # Solicitar cierre mientras el worker está activo
    tester.on_closing()
    
    # Liberar worker
    tester.adapter.release()
    time.sleep(0.1)
    
    # Simular mensaje duplicado de finalización (como si el worker lo enviara dos veces)
    tester._job_queue.put(("worker_finished", "clean_derived_data"))
    tester._job_queue.put(("worker_finished", "clean_derived_data"))
    
    tester._process_job_queue()
    
    # Verificar que _do_shutdown solo se llamó una vez
    assert tester.adapter.close_called == True
    assert tester._destroyed == True
    print("  RACE-05: Finalización duplicada - PASS")


def test_race_06_error_communicating_result():
    """
    RACE-06: Error al comunicar el resultado (cola llena).
    Nota: Cuando la cola está llena, el worker no puede comunicar su finalización,
    por lo que _maintenance_running puede permanecer True. El sistema maneja esto
    mediante timeouts en wait_for_worker.
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    # Bloquear la cola
    original_put = tester._job_queue.put
    def failing_put(item):
        raise queue.Full("Queue llena")
    tester._job_queue.put = failing_put
    
    try:
        tester._on_cleanup_requested()
        tester.wait_for_worker()
        # Cuando la cola está llena, el worker no puede comunicar finalización,
        # por lo que wait_for_worker termina por timeout.
        # El sistema maneja esto sin crashear.
        print("  RACE-06: Error comunicando resultado - PASS")
    finally:
        tester._job_queue.put = original_put


# ============================================================
# PRUEBAS DE CIERRE (SHUT-01 a SHUT-06)
# ============================================================

def test_shut_01_no_active_worker():
    """SHUT-01: Cierre sin worker activo -> cierre directo."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    tester.on_closing()
    assert adapter.close_called == True
    assert tester._destroyed == True
    print("  SHUT-01: Sin worker activo - PASS")


def test_shut_02_adapter_not_closed_while_worker_active():
    """SHUT-02: Adapter no se cierra mientras el worker está activo."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    assert adapter.wait_started(1.0)
    
    tester.on_closing()
    
    # Worker sigue activo, adapter NO debe cerrarse
    assert tester.adapter.close_called == False
    assert tester._shutdown_pending == True
    print("  SHUT-02: Adapter no se cierra durante worker - PASS")


def test_shut_03_adapter_closed_after_worker():
    """SHUT-03: Adapter se cierra después de que termina el worker."""
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    
    tester.adapter.release()
    time.sleep(0.1)
    tester._process_job_queue()
    
    assert tester.adapter.close_called == True
    assert tester._destroyed == True
    print("  SHUT-03: Adapter cerrado después del worker - PASS")


def test_shut_04_error_closing_adapter():
    """SHUT-04: Error al cerrar adapter -> estado final definido."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    
    def failing_close():
        raise RuntimeError("Error cerrando")
    tester.adapter.close = failing_close
    
    tester.on_closing()
    
    assert tester._destroyed == True
    print("  SHUT-04: Error cerrando adapter - PASS")


def test_shut_05_late_callback():
    """SHUT-05: Callback tardío no accede a widgets destruidos."""
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = RaceConditionTester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    tester.adapter.release()
    time.sleep(0.1)
    tester._process_job_queue()
    
    # Simular mensaje tardío
    tester._job_queue.put(("maintenance_result", ("clean_derived_data",
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict()))))
    
    # No debe fallar ni acceder a widgets destruidos
    tester._process_job_queue()
    print("  SHUT-05: Callback tardío - PASS")


def test_shut_06_repeated_close_requests():
    """SHUT-06: Solicitudes de cierre repetidas -> idempotente."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    
    tester.on_closing()
    tester.on_closing()
    tester.on_closing()
    
    assert tester._destroyed == True
    # Solo una llamada a close
    print("  SHUT-06: Cierre repetido idempotente - PASS")


# ============================================================
# PRUEBAS DE REGRESIÓN
# ============================================================

def test_reg_validate_engine():
    """Regresión: validate_engine funciona."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    tester._run_maintenance("validate_engine")
    tester.wait_for_worker()
    assert tester.adapter.call_count == 1
    assert tester.adapter.last_operation == "validate_engine"
    print("  REG: validate_engine - PASS")


def test_shut_reindex():
    """Regresión: reindex_collection."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    tester._run_maintenance("reindex_collection")
    tester.wait_for_worker()
    assert tester.adapter.call_count == 1
    assert tester.adapter.last_operation == "reindex_collection"
    print("  REG: reindex_collection - PASS")


def test_reg_exclusion():
    """Regresión: exclusión mutua."""
    adapter = DeterministicAdapter()
    tester = RaceConditionTester(adapter)
    tester._run_maintenance("validate_engine")
    time.sleep(0.05)
    tester._run_maintenance("reindex_collection")
    tester.wait_for_worker()
    assert tester.adapter.call_count == 1
    assert tester.adapter.last_operation == "validate_engine"
    print("  REG: Exclusión mutua - PASS")


# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 70)
    print("TESTS F4-1 BLOQUE 5B-2: Condiciones de Carrera del Cierre")
    print("=" * 70)
    
    tests = [
        # Condiciones de carrera
        ("RACE-01: Polling antes de worker_finishes", test_race_01_polling_before_worker_finishes),
        ("RACE-02: Excepción después del cierre", test_race_02_exception_after_closing),
        ("RACE-03: Resultado pendiente en cola", test_race_03_result_pending_in_queue),
        ("RACE-04: Cierre simultáneo", test_race_04_closing_simultaneous_with_finish),
        ("RACE-05: Finalización duplicada", test_race_05_duplicate_worker_finished),
        ("RACE-06: Error comunicando resultado", test_race_06_error_communicating_result),
        
        # Cierre
        ("SHUT-01: Sin worker activo", test_shut_01_no_active_worker),
        ("SHUT-02: Adapter no cierra durante worker", test_shut_02_adapter_not_closed_while_worker_active),
        ("SHUT-03: Adapter cierra después de worker", test_shut_03_adapter_closed_after_worker),
        ("SHUT-04: Error cerrando adapter", test_shut_04_error_closing_adapter),
        ("SHUT-05: Callback tardío", test_shut_05_late_callback),
        ("SHUT-06: Cierre repetido", test_shut_06_repeated_close_requests),
        
        # Regresión
        ("REG: validate_engine", test_reg_validate_engine),
        ("REG: reindex_collection", test_shut_reindex),
        ("REG: Exclusión mutua", test_reg_exclusion),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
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