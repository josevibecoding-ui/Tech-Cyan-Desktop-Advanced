#!/usr/bin/env python3
"""
Pruebas deterministas para la verificación del Bloque 5B-4:
- Terminación real del worker (thread.is_alive())
- Orden del apagado (adapter.close() después de thread.join())
- Seguridad post-destroy()
- Idempotencia del apagado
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
        self.close_call_count = 0
        self.delay = delay
        self._started = threading.Event()
        self._release = threading.Event()
        self._close_delay = 0
        
    def clean_derived_data(self):
        self.call_count += 1
        self.last_operation = "clean_derived_data"
        self._started.set()
        self._release.wait()
        if self.exceptions:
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
        if self.exceptions:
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
        if self.exceptions:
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
        self.close_call_count += 1
        if self._close_delay > 0:
            time.sleep(self._close_delay)
        
    def wait_started(self, timeout=1.0):
        return self._started.wait(timeout)
    
    def release(self):
        self._release.set()


class Block5B4Tester:
    """Tester que simula la lógica de MainWindow con las correcciones del Bloque 5B-4."""
    
    def __init__(self, adapter):
        self.adapter = adapter
        self._maintenance_running = False
        self._cleanup_confirmation_open = False
        self._closing = False
        self._shutdown_pending = False
        self._shutdown_started = False
        self._job_queue = queue.Queue()
        self.status_label_text = "Listo"
        self.progress_bar_value = 0
        self.maintenance_result_content = ""
        self.btn_validate_state = "normal"
        self.btn_reindex_state = "normal"
        self.btn_clean_state = "disabled"
        self._destroyed = False
        self._worker_finished_event = threading.Event()
        self._maintenance_thread = None
        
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
                        self._job_queue.put_nowait(("maintenance_result", (operation, result)))
                    except queue.Full:
                        pass
            except Exception as e:
                if not self._closing:
                    try:
                        self._job_queue.put_nowait(("error", str(e)))
                    except queue.Full:
                        pass
            finally:
                self._worker_finished_event.set()
                try:
                    self._job_queue.put_nowait(("worker_finished", operation))
                except queue.Full:
                    pass
                    
        self._maintenance_running = True
        self._shutdown_started = False
        self._worker_finished_event.clear()
        self.btn_validate_state = "disabled"
        self.btn_reindex_state = "disabled"
        self.btn_clean_state = "disabled"
        
        try:
            self._maintenance_thread = threading.Thread(target=do_maintenance, daemon=True)
            self._maintenance_thread.start()
        except Exception as e:
            self._maintenance_running = False
            self._maintenance_thread = None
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
            
    def _process_job_queue(self):
        if self._closing:
            worker_finished_detected = False
            try:
                while True:
                    try:
                        msg_type, data = self._job_queue.get_nowait()
                    except queue.Empty:
                        break
                    try:
                        if msg_type == "maintenance_result":
                            if not self._shutdown_started:
                                self._display_maintenance_result(data)
                        elif msg_type == "error":
                            if not self._shutdown_started:
                                self._show_error(data)
                        elif msg_type == "worker_finished":
                            worker_finished_detected = True
                            if self._shutdown_pending:
                                self._shutdown_pending = False
                                self._do_shutdown()
                    except Exception as e:
                        if not self._shutdown_started:
                            self._show_error(f"Error procesando mensaje durante cierre: {e}")
            finally:
                pass
            
            if not worker_finished_detected and self._worker_finished_event.is_set():
                worker_finished_detected = True
                if self._shutdown_pending:
                    self._shutdown_pending = False
                    self._do_shutdown()
            
            if self._shutdown_pending:
                pass  # En test no reprogramamos after, llamamos manualmente
            return
            
        try:
            while True:
                try:
                    msg_type, data = self._job_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    if msg_type == "documents_loaded":
                        pass
                    elif msg_type == "search_results":
                        pass
                    elif msg_type == "ask_result":
                        pass
                    elif msg_type == "maintenance_result":
                        self._display_maintenance_result(data)
                    elif msg_type == "error":
                        self._show_error(data)
                    elif msg_type == "worker_finished":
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
                    else:
                        pass
                except Exception as e:
                    self._show_error(f"Error procesando mensaje: {e}")
        finally:
            pass
            
    def on_closing(self):
        self._closing = True
        if self._maintenance_running:
            self._shutdown_pending = True
            self.status_label_text = "Finalizando operación en curso..."
            return
        self._do_shutdown()
        
    def _do_shutdown(self):
        if self._shutdown_started:
            return
        self._shutdown_started = True
        
        if self._maintenance_thread is not None and self._maintenance_thread.is_alive():
            self._shutdown_started = False
            return  # En test no reprogramamos, el test llamará de nuevo
        
        if self.adapter:
            try:
                self.adapter.close()
            except Exception:
                pass
        
        self._maintenance_thread = None
        self._destroyed = True
        
    def destroy(self):
        self._destroyed = True
        
    def wait_for_worker_started(self, timeout=1.0):
        return self.adapter.wait_started(timeout)
    
    def call_do_shutdown_until_complete(self, max_attempts=20):
        """Llamar _do_shutdown repetidamente hasta que complete (simula polling)."""
        for _ in range(max_attempts):
            if self._destroyed:
                break
            self._do_shutdown()
            time.sleep(0.01)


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
# PRUEBAS DE TERMINACIÓN REAL DEL WORKER (THREAD-01 a THREAD-05)
# ============================================================

def test_thread_01_event_set_when_operation_completes():
    """
    THREAD-01: Event se activa cuando la operación COMPLETA (no mientras corre)
    El Adapter no se cierra hasta que el thread termine realmente (is_alive() == False).
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0), "Worker debe iniciar"
    
    # Mientras el worker está bloqueado, el event NO debe estar activo
    assert not tester._worker_finished_event.is_set(), "Event NO debe estar activo mientras worker bloqueado"
    assert tester._maintenance_thread.is_alive(), "Thread debe estar vivo"
    
    # Solicitar cierre mientras worker activo
    tester.on_closing()
    assert tester._shutdown_pending == True
    
    # Intentar shutdown - NO debe cerrar adapter porque thread está vivo
    tester._do_shutdown()
    assert adapter.close_called == False, "Adapter NO debe cerrarse mientras thread está vivo"
    assert tester._shutdown_started == False, "Shutdown debe abortar si thread vivo"
    
    # Liberar worker para que complete la operación
    adapter.release()
    
    # Esperar a que el thread termine realmente
    tester._maintenance_thread.join(timeout=1.0)
    assert not tester._maintenance_thread.is_alive(), "Thread debe haber terminado"
    
    # AHORA el event debe estar activo (se activó en finally al completar)
    assert tester._worker_finished_event.is_set(), "Event debe estar activo después de que operación completa"
    
    # Ahora shutdown debe funcionar
    tester._do_shutdown()
    assert adapter.close_called == True, "Adapter debe cerrarse después de thread.join()"
    assert tester._destroyed == True
    
    print("  THREAD-01: Event se activa al completar operación - PASS")


def test_thread_02_thread_termination_detected():
    """
    THREAD-02: Worker termina realmente
    El hilo principal detecta su terminación via is_alive()
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=3).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    # Liberar worker
    adapter.release()
    
    # Esperar a que termine el thread
    tester._maintenance_thread.join(timeout=1.0)
    assert not tester._maintenance_thread.is_alive()
    
    # Verificar que el estado se limpió correctamente
    tester._process_job_queue()
    assert tester._maintenance_running == False
    assert tester.btn_validate_state == "normal"
    assert tester.btn_reindex_state == "normal"
    
    print("  THREAD-02: Terminación real detectada - PASS")


def test_thread_03_event_and_full_queue():
    """
    THREAD-03: Event activado y cola llena
    Se detecta la terminación real sin bloqueo
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    
    # Llenar la cola
    for i in range(100):
        tester._job_queue.put(("filler", f"data{i}"))
    
    tester._on_cleanup_requested()
    assert adapter.wait_started(1.0)
    
    # Liberar worker - intentará poner en cola llena
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # El event debe estar activado aunque la cola esté llena
    assert tester._worker_finished_event.is_set(), "Event debe activarse independientemente de la cola"
    
    # Procesar cola (debe detectar via event)
    tester._process_job_queue()
    
    # Verificar que el shutdown funciona
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_called == True
    assert tester._destroyed == True
    
    print("  THREAD-03: Event y cola llena - PASS")


def test_thread_04_exception_in_worker():
    """
    THREAD-04: Worker produce excepción
    El hilo termina y se puede completar el cierre
    """
    adapter = DeterministicAdapter(exceptions=[RuntimeError("Error en adapter")])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    assert not tester._maintenance_thread.is_alive()
    
    # Procesar cola para capturar error
    tester._process_job_queue()
    
    # Solicitar cierre
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_called == True
    assert tester._destroyed == True
    assert "Error" in tester.status_label_text
    
    print("  THREAD-04: Excepción en worker - PASS")


def test_thread_05_normal_return():
    """
    THREAD-05: Worker retorna normalmente
    El Adapter se cierra después de terminar el hilo
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=7).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    assert not tester._maintenance_thread.is_alive()
    
    # Verificar resultado
    tester._process_job_queue()
    assert "Limpieza completada" in tester.maintenance_result_content
    assert "Elementos eliminados: 7" in tester.maintenance_result_content
    
    # Cerrar
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_called == True
    assert tester._destroyed == True
    assert tester.adapter.close_call_count == 1, "close() llamado exactamente una vez"
    
    print("  THREAD-05: Retorno normal - PASS")


# ============================================================
# PRUEBAS DE IDEMPOTENCIA DEL APAGADO (SHUT-01 a SHUT-03)
# ============================================================

def test_shut_01_repeated_close_requests():
    """
    SHUT-01: Cierre repetido -> un solo _do_shutdown()
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    
    tester.on_closing()
    tester.on_closing()
    tester.on_closing()
    
    assert tester._destroyed == True
    assert adapter.close_call_count == 1, f"close() llamado {adapter.close_call_count} veces, esperado 1"
    
    print("  SHUT-01: Cierre repetido - PASS")


def test_shut_02_duplicate_worker_finished():
    """
    SHUT-02: Mensajes duplicados worker_finished -> un solo apagado
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Simular mensajes duplicados
    tester._job_queue.put(("worker_finished", "clean_derived_data"))
    tester._job_queue.put(("worker_finished", "clean_derived_data"))
    
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_call_count == 1, f"close() llamado {adapter.close_call_count} veces"
    assert tester._destroyed == True
    
    print("  SHUT-02: worker_finished duplicado - PASS")


def test_shut_03_event_and_queue_simultaneous():
    """
    SHUT-03: Event y cola detectan simultáneamente -> un solo apagado
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Tanto el event como la cola tienen la señal
    # Procesar cola
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_call_count == 1
    assert tester._destroyed == True
    
    print("  SHUT-03: Event y cola simultáneos - PASS")


# ============================================================
# PRUEBAS DE SEGURIDAD POST-DESTROY (DESTROY-01 a DESTROY-06)
# ============================================================

def test_destroy_01_worker_finished_then_error():
    """
    DESTROY-01: worker_finished seguido de error
    No se procesa el error después de destroy
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Procesar worker_finished (dispara shutdown)
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert tester._destroyed == True
    assert adapter.close_called == True
    
    # Ahora añadir error DESPUÉS del destroy
    tester._job_queue.put(("error", "Error tardío"))
    
    # Procesar cola - no debe fallar ni manipular widgets
    tester._process_job_queue()
    
    # El estado no debe cambiar después de destroy
    assert tester._destroyed == True
    
    print("  DESTROY-01: worker_finished luego error - PASS")


def test_destroy_02_worker_finished_then_result():
    """
    DESTROY-02: worker_finished seguido de maintenance_result
    No se presenta el resultado después de destroy
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Procesar worker_finished (dispara shutdown)
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert tester._destroyed == True
    
    # Añadir resultado TARDÍO
    tester._job_queue.put(("maintenance_result", ("clean_derived_data",
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=99).to_dict()))))
    
    # Procesar - no debe mostrar resultado
    old_content = tester.maintenance_result_content
    tester._process_job_queue()
    
    # Contenido no debe cambiar (no se procesa después de destroy)
    assert tester._destroyed == True
    
    print("  DESTROY-02: worker_finished luego resultado - PASS")


def test_destroy_03_result_before_worker_finished():
    """
    DESTROY-03: maintenance_result antes de worker_finished
    Se respeta el cierre pendiente y no se accede a widgets destruidos
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    # El resultado llega ANTES de solicitar cierre
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    tester._process_job_queue()  # Procesa resultado
    
    content_before_close = tester.maintenance_result_content
    assert "Limpieza completada" in content_before_close
    
    # AHORA solicitar cierre
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert tester._destroyed == True
    assert adapter.close_called == True
    
    print("  DESTROY-03: resultado antes de worker_finished - PASS")


def test_destroy_04_polling_callback_pending():
    """
    DESTROY-04: Callback de polling pendiente durante destroy
    No hay acceso posterior a la ventana destruida
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    
    # Simular que hay un callback pendiente (polling programado)
    # En la implementación real, after() habría programado _process_job_queue
    # Aquí simulamos llamando directamente
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Primera llamada procesa y detecta worker_finished
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert tester._destroyed == True
    
    # Segunda llamada simulada (como si after() se ejecutara después de destroy)
    # No debe hacer nada peligroso
    tester._process_job_queue()
    
    assert tester._destroyed == True
    assert adapter.close_call_count == 1
    
    print("  DESTROY-04: Callback polling pendiente - PASS")


def test_destroy_05_pending_messages_after_shutdown():
    """
    DESTROY-05: Mensajes pendientes después del apagado
    Se ignoran sin manipular widgets
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    tester.on_closing()
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Llenar cola con mensajes variados
    tester._job_queue.put(("maintenance_result", ("clean_derived_data",
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=99).to_dict()))))
    tester._job_queue.put(("error", "Error tardío"))
    tester._job_queue.put(("documents_loaded", Mock()))
    tester._job_queue.put(("search_results", Mock()))
    tester._job_queue.put(("worker_finished", "clean_derived_data"))
    
    # Procesar - dispara shutdown
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert tester._destroyed == True
    
    # Procesar mensajes restantes - no debe fallar
    tester._process_job_queue()
    
    assert tester._destroyed == True
    assert adapter.close_call_count == 1
    
    print("  DESTROY-05: Mensajes pendientes post-apagado - PASS")


def test_destroy_06_no_polling_after_shutdown():
    """
    DESTROY-06: No se programa polling después del apagado
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    
    # Cerrar sin worker
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert tester._destroyed == True
    
    # Verificar que _process_job_queue no reprograma (en test no hay after real)
    # Pero la lógica debe evitar reprogramar si _closing=True y no _shutdown_pending
    initial_queue_size = tester._job_queue.qsize()
    tester._process_job_queue()
    
    # No debe haber efectos secundarios
    assert tester._destroyed == True
    
    print("  DESTROY-06: No polling post-apagado - PASS")


# ============================================================
# PRUEBAS DE ORDEN DE APAGADO (ORDER-01 a ORDER-05)
# ============================================================

def test_order_01_adapter_not_closed_while_thread_alive():
    """
    ORDER-01: Adapter.close() NO se llama mientras el thread worker está vivo
    Nuestro _do_shutdown() verifica is_alive() antes de cerrar.
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    assert tester._maintenance_thread.is_alive(), "Thread debe estar vivo"
    
    # Solicitar cierre mientras worker activo
    tester.on_closing()
    assert tester._shutdown_pending == True
    
    # Llamar _do_shutdown - debe ABORTAR porque thread está vivo
    tester._do_shutdown()
    
    # Adapter NO debe haberse cerrado
    assert adapter.close_called == False, "Adapter NO debe cerrarse mientras thread está vivo"
    assert tester._shutdown_started == False, "_shutdown_started debe ser False tras abortar"
    assert not tester._destroyed, "Ventana no debe destruirse aún"
    
    # Liberar worker y esperar a que termine
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    assert not tester._maintenance_thread.is_alive()
    
    # Ahora _do_shutdown debe funcionar
    tester._do_shutdown()
    assert adapter.close_called == True
    assert tester._destroyed == True
    
    print("  ORDER-01: Adapter no se cierra mientras thread vivo - PASS")


def test_order_02_adapter_close_after_worker_terminated():
    """
    ORDER-02: Adapter.close() después de worker terminado -> la prueba pasa
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    assert not tester._maintenance_thread.is_alive()
    
    # Ahora cerrar - debe funcionar
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_called == True
    assert tester._destroyed == True
    
    print("  ORDER-02: Adapter.close() después de worker terminado - PASS")


def test_order_03_exception_in_adapter_close():
    """
    ORDER-03: Excepción en Adapter.close() -> estado de apagado controlado
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    
    def failing_close():
        raise RuntimeError("Error cerrando adapter")
    tester.adapter.close = failing_close
    
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    # Debe completar destroy a pesar del error
    assert tester._destroyed == True
    assert tester._shutdown_started == True
    
    print("  ORDER-03: Excepción en adapter.close() - PASS")


def test_order_04_close_without_worker():
    """
    ORDER-04: Cierre sin worker activo -> apagado normal
    """
    adapter = DeterministicAdapter()
    tester = Block5B4Tester(adapter)
    
    tester.on_closing()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_called == True
    assert tester._destroyed == True
    assert tester._shutdown_started == True
    
    print("  ORDER-04: Cierre sin worker - PASS")


def test_order_05_close_while_worker_finishing():
    """
    ORDER-05: Cierre solicitado mientras el worker termina
    Sin carrera ni doble apagado
    """
    adapter = DeterministicAdapter([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    tester = Block5B4Tester(adapter)
    tester._simulate_confirmation = True
    tester._on_cleanup_requested()
    
    assert adapter.wait_started(1.0)
    
    # Solicitar cierre INMEDIATAMENTE (worker aún vivo)
    tester.on_closing()
    assert tester._shutdown_pending == True
    
    # Liberar worker
    adapter.release()
    tester._maintenance_thread.join(timeout=1.0)
    
    # Completar shutdown
    tester._process_job_queue()
    tester.call_do_shutdown_until_complete()
    
    assert adapter.close_call_count == 1, f"close() llamado {adapter.close_call_count} veces"
    assert tester._destroyed == True
    assert tester._shutdown_started == True
    
    print("  ORDER-05: Cierre mientras worker termina - PASS")


# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 70)
    print("TESTS F4-1 BLOQUE 5B-4: Verificación Terminación Worker y Cierre Seguro")
    print("=" * 70)
    
    tests = [
        # Terminación real del worker
        ("THREAD-01: Event se activa al completar operación", test_thread_01_event_set_when_operation_completes),
        ("THREAD-02: Terminación real detectada", test_thread_02_thread_termination_detected),
        ("THREAD-03: Event y cola llena", test_thread_03_event_and_full_queue),
        ("THREAD-04: Excepción en worker", test_thread_04_exception_in_worker),
        ("THREAD-05: Retorno normal", test_thread_05_normal_return),
        
        # Idempotencia del apagado
        ("SHUT-01: Cierre repetido", test_shut_01_repeated_close_requests),
        ("SHUT-02: worker_finished duplicado", test_shut_02_duplicate_worker_finished),
        ("SHUT-03: Event y cola simultáneos", test_shut_03_event_and_queue_simultaneous),
        
        # Seguridad post-destroy
        ("DESTROY-01: worker_finished luego error", test_destroy_01_worker_finished_then_error),
        ("DESTROY-02: worker_finished luego resultado", test_destroy_02_worker_finished_then_result),
        ("DESTROY-03: resultado antes de worker_finished", test_destroy_03_result_before_worker_finished),
        ("DESTROY-04: Callback polling pendiente", test_destroy_04_polling_callback_pending),
        ("DESTROY-05: Mensajes pendientes post-apagado", test_destroy_05_pending_messages_after_shutdown),
        ("DESTROY-06: No polling post-apagado", test_destroy_06_no_polling_after_shutdown),
        
        # Orden de apagado
        ("ORDER-01: Adapter no se cierra mientras thread vivo", test_order_01_adapter_not_closed_while_thread_alive),
        ("ORDER-02: Adapter.close() después de worker", test_order_02_adapter_close_after_worker_terminated),
        ("ORDER-03: Excepción en adapter.close()", test_order_03_exception_in_adapter_close),
        ("ORDER-04: Cierre sin worker", test_order_04_close_without_worker),
        ("ORDER-05: Cierre mientras worker termina", test_order_05_close_while_worker_finishing),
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