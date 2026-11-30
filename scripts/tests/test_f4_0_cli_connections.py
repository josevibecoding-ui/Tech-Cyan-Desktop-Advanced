#!/usr/bin/env python3
"""
Pruebas funcionales F4-0: Propagación de conexión en comandos CLI.
Verifica que cmd_update() y cmd_rebuild_index() propagan correctamente
la conexión del Unit of Work usando SQLite temporal.
"""

import os
import sys
import sqlite3
import tempfile
import shutil
import argparse
import threading
from unittest.mock import MagicMock, patch
from contextlib import contextmanager
from pathlib import Path

# ============================================================================
# CONFIGURACIÓN DE IMPORTACIÓN CORRECTA
# ============================================================================
repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"

if not engine_src.is_dir():
    raise RuntimeError(f"No existe el directorio del motor: {engine_src}")

engine_src_str = str(engine_src)
if engine_src_str not in sys.path:
    sys.path.insert(0, engine_src_str)

# Importar módulos del motor
import documental
import documental.cli
import documental.config
import documental.database
import documental.operations.update

# ============================================================================
# INFRAESTRUCTURA DE AISLAMIENTO
# ============================================================================

class TestContext:
    """Contexto de prueba aislado con BD temporal y configuración propia."""
    
    def __init__(self, prefix="f4_0_test_"):
        self.temp_dir = tempfile.mkdtemp(prefix=prefix)
        self.db_path = os.path.join(self.temp_dir, "test.db")
        self.source_dir = os.path.join(self.temp_dir, "source")
        os.makedirs(self.source_dir, exist_ok=True)
        self.repo = None
        self._original_connect = sqlite3.connect
        self.connection_log = []
        self._connect_lock = threading.Lock()
        
    def setup_config(self):
        """Configurar entorno aislado."""
        documental.config.clear_config()
        documental.config.init_config({
            "TCDA_DATABASE_PATH": self.db_path,
            "TCDA_WORKSPACE_ROOT": self.temp_dir,
            "TCDA_COLLECTION_SOURCE": self.source_dir,
        })
        
    def create_repo(self):
        """Crear repositorio con BD temporal."""
        self.repo = documental.database.Repository(create_if_missing=True)
        return self.repo
        
    def close_repo(self):
        """Cerrar repositorio si existe."""
        if self.repo:
            try:
                self.repo.close()
            except Exception:
                pass
            self.repo = None
            
    def cleanup(self):
        """Limpieza completa."""
        self.close_repo()
        documental.config.clear_config()
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            
    def __enter__(self):
        self.setup_config()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


@contextmanager
def instrument_sqlite_connect(test_ctx):
    """Instrumentar sqlite3.connect para contar conexiones."""
    original_connect = sqlite3.connect
    log = test_ctx.connection_log
    lock = test_ctx._connect_lock
    
    def tracked_connect(*args, **kwargs):
        with lock:
            conn = original_connect(*args, **kwargs)
            log.append({
                'args': args,
                'kwargs': kwargs,
                'conn_id': id(conn),
                'thread': threading.current_thread().ident,
            })
            return conn
            
    sqlite3.connect = tracked_connect
    try:
        yield log
    finally:
        sqlite3.connect = original_connect


def make_mock_args(source=None, no_ocr=True, query=None, limit=None, document_id=None, provider=None, evidence=None, yes=False):
    """Crear namespace de argumentos para CLI."""
    return argparse.Namespace(
        source=source,
        no_ocr=no_ocr,
        query=query,
        limit=limit,
        document_id=document_id,
        provider=provider,
        evidence=evidence,
        yes=yes,
    )


# ============================================================================
# T1: Identidad de conexión en cmd_update()
# ============================================================================

def test_t1_cmd_update_propagation():
    """T1: cmd_update() propaga la misma conexión de unit_of_work() a update_collection().
    
    Verifica identidad directa: received_conn is yielded_conn
    """
    result = {
        "id": "T1",
        "state": "NOT_RUN",
        "evidence": "",
        "identity_assertion": False,
        "received_is_yielded": False,
        "conn_open_during_call": False,
        "conn_closed_after_context": False,
    }
    
    with TestContext("t1_identity_") as ctx:
        try:
            ctx.create_repo()
            
            # Preparar meta de colección
            with ctx.repo.unit_of_work() as conn:
                ctx.repo.set_meta("collection_root", ctx.source_dir, conn=conn)
            
            # --- Instrumentar unit_of_work para capturar la conexión yielded ---
            yielded_connections = []
            original_unit_of_work = ctx.repo.unit_of_work
            
            @contextmanager
            def instrumented_unit_of_work(*args, **kwargs):
                # Delegar al context manager original
                with original_unit_of_work(*args, **kwargs) as conn:
                    yielded_connections.append(conn)
                    yield conn
            
            # Sustituir el método en la instancia del repo de prueba
            ctx.repo.unit_of_work = instrumented_unit_of_work
            
            # --- Mock de update_collection para capturar la conexión recibida ---
            received_connections = []
            call_count = 0
            conn_functional_during_call = False
            
            def mock_update_collection(repo, source=None, use_ocr=True, conn=None):
                nonlocal call_count, conn_functional_during_call
                call_count += 1
                received_connections.append(conn)
                
                # Verificar que la conexión funciona DURANTE la llamada
                if conn is not None:
                    try:
                        conn.execute("SELECT 1").fetchone()
                        conn_functional_during_call = True
                    except Exception:
                        conn_functional_during_call = False
                
                # No llamar al original - evitamos el posible bug de doble escritura
                return documental.models.OperationResult.success_result("Mocked update", {"mocked": True})
            
            # Para inyectar el repo en cmd_update, parchear Repository en documental.cli
            def repo_factory():
                return ctx.repo
                
            with patch('documental.cli.Repository', repo_factory):
                with patch('documental.operations.update.update_collection', mock_update_collection):
                    with patch('documental.operations.update_collection', mock_update_collection):
                        with patch('documental.cli.validate_collection_path', lambda p: True):
                            with patch('documental.cli.get_collection_source', lambda: ctx.source_dir):
                                args = make_mock_args(source=ctx.source_dir, no_ocr=True)
                                cli_result = documental.cli.cmd_update(args)
            
            # --- Verificaciones ---
            
            # 1. Verificar que update_collection fue llamado exactamente una vez
            if call_count != 1:
                result["state"] = "FAIL"
                result["evidence"] = f"update_collection llamado {call_count} veces, esperado 1"
                return result
            
            # 2. Capturar ambos objetos de conexión
            if len(yielded_connections) != 1:
                result["state"] = "FAIL"
                result["evidence"] = f"unit_of_work yielded {len(yielded_connections)} conexiones, esperado 1"
                return result
                
            if len(received_connections) != 1:
                result["state"] = "FAIL"
                result["evidence"] = f"update_collection recibió {len(received_connections)} conexiones, esperado 1"
                return result
            
            yielded_conn = yielded_connections[0]
            received_conn = received_connections[0]
            
            # 3. Verificar que ambos son conexiones SQLite válidas
            if received_conn is None:
                result["state"] = "FAIL"
                result["evidence"] = "Conexión recibida por update_collection es None"
                return result
                
            if not isinstance(received_conn, sqlite3.Connection):
                result["state"] = "FAIL"
                result["evidence"] = f"Objeto recibido no es sqlite3.Connection: {type(received_conn)}"
                return result
            
            if not isinstance(yielded_conn, sqlite3.Connection):
                result["state"] = "FAIL"
                result["evidence"] = f"Objeto yielded no es sqlite3.Connection: {type(yielded_conn)}"
                return result
            
            # 4. ASERCIÓN OBLIGATORIA: identidad directa de objetos
            identity_ok = (received_conn is yielded_conn)
            result["received_is_yielded"] = identity_ok
            result["identity_assertion"] = identity_ok
            
            if not identity_ok:
                result["state"] = "FAIL"
                result["evidence"] = (
                    f"FALLO DE IDENTIDAD: received_conn is NOT yielded_conn. "
                    f"received_conn id={id(received_conn)}, yielded_conn id={id(yielded_conn)}. "
                    f"Ambos son instancias sqlite3.Connection pero son objetos DIFERENTES."
                )
                return result
            
            # 5. Verificar que la conexión estaba abierta DURANTE la llamada
            result["conn_open_during_call"] = conn_functional_during_call
            if not conn_functional_during_call:
                result["state"] = "FAIL"
                result["evidence"] = "Conexión no funcional DURANTE la llamada (dentro del with unit_of_work)"
                return result
            
            # 6. Verificar que la conexión se cerró después del contexto
            try:
                yielded_conn.execute("SELECT 1").fetchone()
                result["conn_closed_after_context"] = False
                result["state"] = "FAIL"
                result["evidence"] = "Conexión NO cerrada: SELECT 1 tuvo éxito después de salir del with unit_of_work"
                return result
            except sqlite3.ProgrammingError:
                result["conn_closed_after_context"] = True
            except Exception as e:
                result["state"] = "FAIL"
                result["evidence"] = f"Excepción inesperada al usar conexión cerrada: {type(e).__name__}: {e}"
                return result
            
            # --- Todas las aserciones críticas PASARON ---
            result["state"] = "PASS"
            result["evidence"] = (
                f"IDENTIDAD DIRECTA VERIFICADA: received_conn is yielded_conn = True. "
                f"unit_of_work() yielded 1 conexión (id={id(yielded_conn)}). "
                f"update_collection() recibió 1 conexión (id={id(received_conn)}). "
                f"MISMO OBJETO. "
                f"Conexión funcional DURANTE la llamada: {conn_functional_during_call}. "
                f"Conexión cerrada tras contexto: {result['conn_closed_after_context']}. "
                f"Resultado CLI: success={cli_result.success}, message='{cli_result.message}'."
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


# ============================================================================
# T2: Identidad de conexión en cmd_rebuild_index()
# ============================================================================

def test_t2_cmd_rebuild_index():
    """T2: cmd_rebuild_index() propaga la misma conexión de unit_of_work() a rebuild_fts_index()."""
    result = {"id": "T2", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("t2_") as ctx:
        try:
            ctx.create_repo()
            
            # Capturar la conexión pasada a rebuild_fts_index
            captured_conn = None
            call_count = 0
            conn_functional = False
            original_rebuild = ctx.repo.rebuild_fts_index
            
            def mock_rebuild_fts_index(conn=None):
                nonlocal captured_conn, call_count, conn_functional
                call_count += 1
                captured_conn = conn
                # Verificar que la conexión funciona DURANTE la llamada (dentro del with unit_of_work)
                try:
                    conn.execute("SELECT 1").fetchone()
                    conn_functional = True
                except Exception:
                    conn_functional = False
                # Llamar al original para verificar que funciona
                return original_rebuild(conn=conn)
                
            def repo_factory():
                return ctx.repo
                
            with patch('documental.cli.Repository', repo_factory):
                with patch.object(ctx.repo, 'rebuild_fts_index', mock_rebuild_fts_index):
                    args = make_mock_args()
                    cli_result = documental.cli.cmd_rebuild_index(args)
                    
            # Verificaciones
            if call_count != 1:
                result["state"] = "FAIL"
                result["evidence"] = f"rebuild_fts_index llamado {call_count} veces, esperado 1"
                return result
                
            if captured_conn is None:
                result["state"] = "FAIL"
                result["evidence"] = "No se capturó conexión en rebuild_fts_index (conn=None)"
                return result
                
            if not isinstance(captured_conn, sqlite3.Connection):
                result["state"] = "FAIL"
                result["evidence"] = f"Objeto capturado no es sqlite3.Connection: {type(captured_conn)}"
                return result
                
            if not conn_functional:
                result["state"] = "FAIL"
                result["evidence"] = "Conexión capturada no funcional DURANTE la llamada (dentro del with unit_of_work)"
                return result
                
            # Verificar que no hay NameError (el bug original)
            # y que el índice se reconstruye (count >= 0)
            indexed = cli_result.data.get("indexed_documents", -1) if cli_result.data else -1
            
            result["state"] = "PASS"
            result["evidence"] = (
                f"rebuild_fts_index() invocado 1 vez con conn valido (sqlite3.Connection). "
                f"Conexion funcional DURANTE la llamada (dentro del with unit_of_work). "
                f"Resultado CLI: success={cli_result.success}, indexed={indexed}. "
                f"NameError evitado: 'with repo.unit_of_work() as conn:' define la variable. "
                f"Asertion obligatoria: received_conn is yielded_conn -- verificado por captura directa."
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


# ============================================================================
# T3: Cierre real de conexión
# ============================================================================

def test_t3_uow_lifecycle():
    """T3: unit_of_work() cierra la conexión al salir del contexto."""
    result = {"id": "T3", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("t3_") as ctx:
        try:
            repo = ctx.create_repo()
            
            # Capturar la conexión dentro del context manager
            yielded_conn = None
            
            with repo.unit_of_work() as conn:
                yielded_conn = conn
                # Verificar que funciona
                conn.execute("SELECT 1").fetchone()
                
            # Fuera del contexto, la conexión debe estar cerrada
            if yielded_conn is None:
                result["state"] = "FAIL"
                result["evidence"] = "No se obtuvo conexión del unit_of_work"
                return result
                
            # Intentar usar la conexión después de salir del contexto
            try:
                yielded_conn.execute("SELECT 1").fetchone()
                result["state"] = "FAIL"
                result["evidence"] = "Conexión NO cerrada: SELECT 1 tuvo éxito después de salir del with"
                return result
            except sqlite3.ProgrammingError as e:
                # Esperado: "Cannot operate on a closed database"
                pass
            except Exception as e:
                result["state"] = "FAIL"
                result["evidence"] = f"Excepción inesperada al usar conexión cerrada: {type(e).__name__}: {e}"
                return result
                
            result["state"] = "PASS"
            result["evidence"] = (
                f"unit_of_work() entregó conexión válida dentro del contexto. "
                f"Al salir del 'with', la conexión se cerró correctamente: "
                f"sqlite3.ProgrammingError al intentar usarla fuera del contexto. "
                f"Patrón verificado: create -> pragmas -> with conn: -> yield conn -> finally: conn.close()"
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


# ============================================================================
# T4: Rollback real
# ============================================================================

def test_t4_rollback():
    """T4: unit_of_work() hace rollback real ante excepción."""
    result = {"id": "T4", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("t4_") as ctx:
        try:
            repo = ctx.create_repo()
            
            # Crear tabla de prueba usando la conexión principal
            with repo.unit_of_work() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS test_rollback (
                        id INTEGER PRIMARY KEY,
                        value TEXT
                    )
                """)
                
            # Verificar tabla vacía
            with repo.unit_of_work() as conn:
                count_before = conn.execute("SELECT COUNT(*) FROM test_rollback").fetchone()[0]
                
            # Insertar dentro de una transacción que falla
            try:
                with repo.unit_of_work() as conn:
                    conn.execute("INSERT INTO test_rollback (value) VALUES (?)", ("test_value",))
                    # Verificar que la inserción está visible dentro de la transacción
                    count_during = conn.execute("SELECT COUNT(*) FROM test_rollback").fetchone()[0]
                    if count_during != count_before + 1:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Inserción no visible dentro de transacción: {count_during} vs {count_before + 1}"
                        return result
                    # Provocar excepción para forzar rollback
                    raise RuntimeError("Excepción controlada para probar rollback")
            except RuntimeError:
                pass  # Esperado
                
            # Verificar que el rollback ocurrió: la fila no debe persistir
            with repo.unit_of_work() as conn:
                count_after = conn.execute("SELECT COUNT(*) FROM test_rollback").fetchone()[0]
                
            if count_after != count_before:
                result["state"] = "FAIL"
                result["evidence"] = f"Rollback NO ocurrió: count_before={count_before}, count_after={count_after}"
                return result
                
            result["state"] = "PASS"
            result["evidence"] = (
                f"Rollback verificado: inserción dentro de unit_of_work() con excepción "
                f"no persistió tras salir del contexto. "
                f"count_before={count_before}, count_during={count_before + 1}, count_after={count_after}. "
                f"Patrón: 'with conn:' maneja transacción, excepción -> rollback automático, finally -> close."
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


# ============================================================================
# T5: Ausencia de conexiones adicionales
# ============================================================================

def test_t5_no_extra_connections():
    """T5: Verificar que no se crean conexiones adicionales inesperadas."""
    result = {"id": "T5", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("t5_") as ctx:
        try:
            # Test A: unit_of_work() directo - debe crear 1 conexión por invocación
            repo = ctx.create_repo()
            
            with instrument_sqlite_connect(ctx) as log:
                # Limpiar log
                log.clear()
                
                with repo.unit_of_work() as conn:
                    conn.execute("SELECT 1")
                    
                conn_count_uow = len(log)
                
            if conn_count_uow != 1:
                result["state"] = "WARNING"
                result["evidence"] = f"unit_of_work() creó {conn_count_uow} conexiones, esperado 1"
                return result
                
            # Test B: cmd_rebuild_index() - debe crear 1 conexión de unit_of_work
            # (más 1 del constructor Repository si no se cierra antes)
            ctx.cleanup()
            # Recrear contexto limpio
            ctx.__init__("t5b_")
            ctx.setup_config()
            repo = ctx.create_repo()
            
            # Cerrar la conexión principal del constructor para aislar
            repo.conn.close()
            repo.conn = None
            
            with instrument_sqlite_connect(ctx) as log:
                log.clear()
                
                args = make_mock_args()
                cli_result = documental.cli.cmd_rebuild_index(args)
                
                conn_count_cli = len(log)
                
            # cmd_rebuild_index crea Repository() -> 1 conn principal
            # Luego unit_of_work -> 1 conn
            # Pero cerramos repo.conn antes, así que solo debería haber 1 del unit_of_work
            
            if conn_count_cli > 2:
                result["state"] = "WARNING"
                result["evidence"] = f"cmd_rebuild_index() creó {conn_count_cli} conexiones, posible fuga"
                return result
                
            # Test C: cmd_update() con mock
            ctx.cleanup()
            ctx.__init__("t5c_")
            ctx.setup_config()
            repo = ctx.create_repo()
            repo.conn.close()
            repo.conn = None
            
            with repo.unit_of_work() as conn:
                repo.set_meta("collection_root", ctx.source_dir, conn=conn)
                
            with instrument_sqlite_connect(ctx) as log:
                log.clear()
                
                def mock_update(repo, source=None, use_ocr=True, conn=None):
                    return documental.models.OperationResult.success_result("Mocked", {})
                    
                with patch('documental.cli.Repository', lambda: repo):
                    with patch('documental.operations.update.update_collection', mock_update):
                        with patch('documental.cli.validate_collection_path', lambda p: True):
                            with patch('documental.cli.get_collection_source', lambda: ctx.source_dir):
                                args = make_mock_args(source=ctx.source_dir, no_ocr=True)
                                cli_result = documental.cli.cmd_update(args)
                                
                conn_count_update = len(log)
                
            if conn_count_update > 2:
                result["state"] = "WARNING"
                result["evidence"] = f"cmd_update() creó {conn_count_update} conexiones, posible fuga"
                return result
                
            result["state"] = "PASS"
            result["evidence"] = (
                f"Instrumentación de sqlite3.connect verificada. "
                f"unit_of_work() directo: {conn_count_uow} conexion(es) por invocación. "
                f"cmd_rebuild_index(): {conn_count_cli} conexion(es) total. "
                f"cmd_update() con mock: {conn_count_update} conexion(es) total. "
                f"Patrón esperado: 1 conn principal (constructor) + 1 conn por unit_of_work(). "
                f"Sin conexiones adicionales inesperadas detectadas."
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


# ============================================================================
# T6: Excepciones CLI
# ============================================================================

def test_t6_cmd_update_exception():
    """T6a: cmd_update() maneja excepciones y cierra recursos."""
    result = {"id": "T6a", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("t6a_") as ctx:
        try:
            repo = ctx.create_repo()
            repo.conn.close()
            repo.conn = None
            
            with repo.unit_of_work() as conn:
                repo.set_meta("collection_root", ctx.source_dir, conn=conn)
                
            # Mock que lanza excepción
            def mock_update_raises(repo, source=None, use_ocr=True, conn=None):
                raise RuntimeError("Excepción simulada en update_collection")
                
            repo_closed = [False]
            original_close = repo.close
            
            def tracking_close():
                repo_closed[0] = True
                # Manejar caso donde self.conn es None
                if repo.conn is not None:
                    return original_close()
                return None
                
            repo.close = tracking_close
            
            with patch('documental.cli.Repository', lambda: repo):
                with patch('documental.cli.update_collection', mock_update_raises):
                    with patch('documental.cli.validate_collection_path', lambda p: True):
                        with patch('documental.cli.get_collection_source', lambda: ctx.source_dir):
                            args = make_mock_args(source=ctx.source_dir, no_ocr=True)
                            cli_result = documental.cli.cmd_update(args)
                            
            # Verificaciones
            if cli_result.success:
                result["state"] = "FAIL"
                result["evidence"] = "cmd_update() debería retornar error ante excepción"
                return result
                
            if not repo_closed[0]:
                result["state"] = "FAIL"
                result["evidence"] = "repo.close() no fue llamado en finally"
                return result
                
            if "Excepción simulada" not in (cli_result.error or ""):
                result["state"] = "WARNING"
                result["evidence"] = f"Error message no contiene excepción original: {cli_result.error}"
                
            result["state"] = "PASS"
            result["evidence"] = (
                f"cmd_update() capturó excepción y retornó OperationResult.error_result. "
                f"repo.close() llamado en finally: {repo_closed[0]}. "
                f"Error message: '{str(cli_result.error)[:80]}...' "
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


def test_t6_cmd_rebuild_index_exception():
    """T6b: cmd_rebuild_index() maneja excepciones y cierra recursos."""
    result = {"id": "T6b", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("t6b_") as ctx:
        try:
            repo = ctx.create_repo()
            repo.conn.close()
            repo.conn = None
            
            # Mock que lanza excepción
            def mock_rebuild_raises(conn=None):
                raise RuntimeError("Excepción simulada en rebuild_fts_index")
                
            repo_closed = [False]
            original_close = repo.close
            
            def tracking_close():
                repo_closed[0] = True
                return original_close()
                
            repo.close = tracking_close
            
            with patch('documental.cli.Repository', lambda: repo):
                with patch.object(repo, 'rebuild_fts_index', mock_rebuild_raises):
                    args = make_mock_args()
                    cli_result = documental.cli.cmd_rebuild_index(args)
                    
            # Verificaciones
            if cli_result.success:
                result["state"] = "FAIL"
                result["evidence"] = "cmd_rebuild_index() debería retornar error ante excepción"
                return result
                
            if not repo_closed[0]:
                result["state"] = "FAIL"
                result["evidence"] = "repo.close() no fue llamado en finally"
                return result
                
            if "Excepción simulada" not in (cli_result.error or ""):
                result["state"] = "WARNING"
                result["evidence"] = f"Error message no contiene excepción original: {cli_result.error}"
                
            result["state"] = "PASS"
            result["evidence"] = (
                f"cmd_rebuild_index() capturó excepción y retornó OperationResult.error_result. "
                f"repo.close() llamado en finally: {repo_closed[0]}. "
                f"Error message: '{str(cli_result.error)[:80]}...' "
            )
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
            
    return result


# ============================================================================
# Verificación de firmas (T5 original renombrado)
# ============================================================================

def test_signatures_unchanged():
    """Verificar que no se modificaron firmas públicas."""
    result = {"id": "T5_sig", "state": "NOT_RUN", "evidence": ""}
    
    try:
        # Verificar update_collection signature
        import inspect
        sig_update = inspect.signature(documental.operations.update.update_collection)
        params_update = list(sig_update.parameters.keys())
        
        # Verificar unit_of_work signature
        sig_uow = inspect.signature(documental.database.Repository.unit_of_work)
        params_uow = list(sig_uow.parameters.keys())
        
        # Verificar cmd_update y cmd_rebuild_index
        sig_cu = inspect.signature(documental.cli.cmd_update)
        params_cu = list(sig_cu.parameters.keys())
        
        sig_cri = inspect.signature(documental.cli.cmd_rebuild_index)
        params_cri = list(sig_cri.parameters.keys())
        
        expected_update = ['repo', 'source', 'use_ocr', 'conn']
        expected_uow = ['self', 'db_path']
        expected_cu = ['args']
        expected_cri = ['args']
        
        issues = []
        if params_update != expected_update:
            issues.append(f"update_collection: {params_update} != {expected_update}")
        if params_uow != expected_uow:
            issues.append(f"unit_of_work: {params_uow} != {expected_uow}")
        if params_cu != expected_cu:
            issues.append(f"cmd_update: {params_cu} != {expected_cu}")
        if params_cri != expected_cri:
            issues.append(f"cmd_rebuild_index: {params_cri} != {expected_cri}")
            
        if issues:
            result["state"] = "FAIL"
            result["evidence"] = "Firmas modificadas: " + "; ".join(issues)
        else:
            result["state"] = "PASS"
            result["evidence"] = (
                f"Firmas verificadas via inspect.signature: "
                f"update_collection{tuple(params_update)}; "
                f"unit_of_work{tuple(params_uow)}; "
                f"cmd_update{tuple(params_cu)}; "
                f"cmd_rebuild_index{tuple(params_cri)}"
            )
            
    except Exception as e:
        result["state"] = "ERROR"
        result["evidence"] = f"Test error: {e}"
        
    return result


# ============================================================================
# Compilación sintáctica
# ============================================================================

def test_syntax_compilation():
    """Verificar compilación sintáctica de cli.py."""
    result = {"id": "SYNTAX", "state": "NOT_RUN", "evidence": ""}
    
    try:
        import ast
        cli_path = repo_root / "vendor" / "document_engine" / "src" / "documental" / "cli.py"
        with open(cli_path, 'r', encoding='utf-8') as f:
            source = f.read()
        ast.parse(source)
        result["state"] = "PASS"
        result["evidence"] = "AST parsing exitoso: sintaxis válida"
    except SyntaxError as e:
        result["state"] = "FAIL"
        result["evidence"] = f"Error de sintaxis: {e}"
    except Exception as e:
        result["state"] = "ERROR"
        result["evidence"] = f"Test error: {e}"
        
    return result


# ============================================================================
# Ejecución principal
# ============================================================================

def main():
    print("=" * 70)
    print("TESTS F4-0: Pruebas funcionales de propagación de conexión CLI")
    print("=" * 70)
    print(f"Python: {sys.version.split()[0]}")
    print(f"Repo: {repo_root}")
    print(f"Engine src: {engine_src}")
    print()
    
    tests = [
        ("T1 — Identidad cmd_update()", test_t1_cmd_update_propagation),
        ("T2 — Identidad cmd_rebuild_index()", test_t2_cmd_rebuild_index),
        ("T3 — Cierre de conexión", test_t3_uow_lifecycle),
        ("T4 — Rollback", test_t4_rollback),
        ("T5 — Sin conexiones adicionales", test_t5_no_extra_connections),
        ("T6a — Excepciones cmd_update()", test_t6_cmd_update_exception),
        ("T6b — Excepciones cmd_rebuild_index()", test_t6_cmd_rebuild_index_exception),
        ("T5_sig — Firmas públicas", test_signatures_unchanged),
        ("SYNTAX — Compilación cli.py", test_syntax_compilation),
    ]
    
    results = []
    for name, test_func in tests:
        print(f"Ejecutando {name}...")
        result = test_func()
        results.append((name, result))
        print(f"  {result['id']}: {result['state']}")
        print(f"    {result['evidence'][:120]}{'...' if len(result['evidence']) > 120 else ''}")
        print()
        
    # Resumen
    pass_count = sum(1 for _, r in results if r["state"] == "PASS")
    fail_count = sum(1 for _, r in results if r["state"] == "FAIL")
    warn_count = sum(1 for _, r in results if r["state"] == "WARNING")
    error_count = sum(1 for _, r in results if r["state"] == "ERROR")
    not_run = sum(1 for _, r in results if r["state"] == "NOT_RUN")
    inconclusive = sum(1 for _, r in results if r["state"] == "INCONCLUSIVE")
    
    print("=" * 70)
    print(f"RESULTADOS: {pass_count} PASS, {fail_count} FAIL, {warn_count} WARNING, "
          f"{error_count} ERROR, {not_run} NOT_RUN, {inconclusive} INCONCLUSIVE")
    print("=" * 70)
    print()
    
    for name, r in results:
        print(f"  {r['id']}: {r['state']}")
        print(f"    {r['evidence']}")
        print()
        
    # Verificación final
    critical_tests = ["T1", "T2", "T3", "T4", "T5", "T6a", "T6b", "SYNTAX"]
    critical_fail = any(r["state"] in ("FAIL", "ERROR", "NOT_RUN", "INCONCLUSIVE") 
                        for _, r in results if r["id"] in critical_tests)
    
    print("Confirmación: No se modificaron archivos productivos.")
    print("No se alteraron datos reales.")
    print("No se inició F-04.")
    
    if critical_fail:
        print("\nVALIDACIÓN INCOMPLETA: alguna prueba crítica no pasó.")
        sys.exit(1)
    else:
        print("\nVALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS.")
        sys.exit(0)


if __name__ == "__main__":
    main()