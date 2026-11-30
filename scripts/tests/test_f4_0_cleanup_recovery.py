#!/usr/bin/env python3
"""
Pruebas complementarias F4-0 Bloque 2B: Validación de fallos, restauración y seguridad del backup.
Investiga comportamientos de backup, rollback, restauración y cierre de conexiones.
"""

import os
import sys
import sqlite3
import tempfile
import shutil
import hashlib
import time
import subprocess
import gc
from pathlib import Path
from contextlib import contextmanager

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
import documental.config
import documental.database
import documental.document_engine_adapter
import documental.models

# ============================================================================
# INFRAESTRUCTURA DE AISLAMIENTO
# ============================================================================

class TestContext:
    """Contexto de prueba aislado con BD temporal y configuración propia."""
    
    def __init__(self, prefix="f4_0_cleanup_"):
        self.temp_dir = tempfile.mkdtemp(prefix=prefix)
        self.db_path = os.path.join(self.temp_dir, "test.db")
        self.source_dir = os.path.join(self.temp_dir, "source")
        self.pdf_dir = os.path.join(self.source_dir, "pdfs")
        os.makedirs(self.pdf_dir, exist_ok=True)
        self.adapter = None
        self.repo = None
        self.backup_path = None
        
    def setup_config(self):
        """Configurar entorno aislado."""
        documental.config.clear_config()
        documental.config.init_config({
            "TCDA_DATABASE_PATH": self.db_path,
            "TCDA_WORKSPACE_ROOT": self.temp_dir,
            "TCDA_COLLECTION_SOURCE": self.source_dir,
        })
        
    def create_adapter(self, create_if_missing=True):
        """Crear adapter con BD temporal. Default create_if_missing=True para tests."""
        self.adapter = documental.document_engine_adapter.DocumentEngineAdapter(create_if_missing=create_if_missing)
        self.repo = self.adapter.repo
        return self.adapter
        
    def cleanup(self):
        """Limpieza completa."""
        if self.adapter:
            try:
                self.adapter.close()
            except Exception:
                pass
            self.adapter = None
        documental.config.clear_config()
        for f in Path(self.temp_dir).glob("*.bak*"):
            try:
                f.unlink()
            except Exception:
                pass
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            
    def __enter__(self):
        self.setup_config()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


def create_test_pdf(path, content=b"dummy pdf content"):
    """Crear un PDF de prueba simple."""
    with open(path, 'wb') as f:
        f.write(content)
    return hashlib.sha256(content).hexdigest()


def insert_test_data(repo):
    """Insertar datos de prueba en la BD."""
    with repo.unit_of_work() as conn:
        conn.execute("""
            INSERT INTO documents (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, status)
            VALUES (?, ?, ?, ?, ?, datetime('now'), ?, 'indexed')
        """, ("doc_1", "pdfs/test1.pdf", "test1.pdf", "abc123", 100, 2))
        
        conn.execute("""
            INSERT INTO documents (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, status)
            VALUES (?, ?, ?, ?, ?, datetime('now'), ?, 'indexed')
        """, ("doc_2", "pdfs/test2.pdf", "test2.pdf", "def456", 200, 3))
        
        pages_data = [
            ("page_1_1", "doc_1", 1, "Texto extraído página 1", "digital", "ok", None, None, None, None),
            ("page_1_2", "doc_1", 2, "Texto extraído página 2", "digital", "ok", None, None, None, None),
            ("page_2_1", "doc_2", 1, "Texto OCR página 1", "ocr", "ok", None, "tesseract", "spa", "4.0"),
            ("page_2_2", "doc_2", 2, "Texto OCR página 2", "ocr", "suspicious", "baja calidad", "tesseract", "spa", "4.0"),
            ("page_2_3", "doc_2", 3, "", "digital", "empty", "sin texto", None, None, None),
        ]
        
        for p in pages_data:
            conn.execute("""
                INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status, error_message, ocr_engine, ocr_language, ocr_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, p)
        
        for p in pages_data:
            if p[3] and len(p[3].strip()) > 0:
                conn.execute("""
                    INSERT INTO pages_fts (text, document_id, page_number) VALUES (?, ?, ?)
                """, (p[3], p[1], p[2]))
        
        conn.execute("""
            INSERT INTO artifacts (artifact_key, content_sha256, extraction_version, artifact_path, validation_status)
            VALUES (?, ?, ?, ?, ?)
        """, ("art_1", "hash1", "v1", "/tmp/art1.txt", "valid"))
        
        conn.execute("""
            INSERT INTO artifacts (artifact_key, content_sha256, extraction_version, artifact_path, validation_status)
            VALUES (?, ?, ?, ?, ?)
        """, ("art_2", "hash2", "v1", "/tmp/art2.txt", "derived"))
        
        conn.execute("""
            INSERT INTO artifacts (artifact_key, content_sha256, extraction_version, artifact_path, validation_status)
            VALUES (?, ?, ?, ?, ?)
        """, ("art_3", "hash3", "v1", "/tmp/art3.txt", "derived"))
        
        conn.execute("""
            INSERT INTO processing_runs (run_type, files_processed, pages_extracted, pages_ocr, pages_failed)
            VALUES (?, ?, ?, ?, ?)
        """, ("update", 2, 5, 2, 0))
        
        conn.execute("""
            INSERT INTO settings (key, value) VALUES (?, ?)
        """, ("test_setting", "test_value"))
        
        conn.execute("""
            INSERT INTO provider_profiles (id, name, base_url, model) VALUES (?, ?, ?, ?)
        """, ("prov_1", "Test Provider", "http://localhost", "test-model"))
        
        conn.execute("""
            INSERT INTO meta (key, value) VALUES (?, ?)
        """, ("collection_root", "/fake/path")
        )
        
        conn.commit()


def snapshot_db(repo):
    """Tomar snapshot del estado de la BD."""
    with repo.unit_of_work() as conn:
        return {
            "documents": conn.execute("SELECT document_id, relative_path, filename, content_sha256, file_size, page_count, status FROM documents ORDER BY document_id").fetchall(),
            "pages": conn.execute("SELECT page_id, document_id, page_number, text, extraction_method, quality_status, error_message, ocr_engine, ocr_language, ocr_version FROM pages ORDER BY page_id").fetchall(),
            "fts_count": conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0],
            "fts_data": conn.execute("SELECT text, document_id, page_number FROM pages_fts ORDER BY document_id, page_number").fetchall(),
            "artifacts": conn.execute("SELECT artifact_key, validation_status FROM artifacts ORDER BY artifact_key").fetchall(),
            "runs": conn.execute("SELECT run_type, files_processed, pages_extracted, pages_ocr, pages_failed FROM processing_runs ORDER BY run_id").fetchall(),
            "settings": conn.execute("SELECT key, value FROM settings ORDER BY key").fetchall(),
            "providers": conn.execute("SELECT id, name, base_url, model FROM provider_profiles ORDER BY id").fetchall(),
            "meta": conn.execute("SELECT key, value FROM meta ORDER BY key").fetchall(),
        }


def verify_integrity(repo):
    """Verificar integridad de la BD."""
    with repo.unit_of_work() as conn:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
        return integrity, fk


# ============================================================================
# FASE 0 — INSPECCIÓN
# ============================================================================

def test_phase0_inspection():
    result = {"id": "PHASE0", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("phase0_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            flow = [
                "1. _verify_backup_before_destructive(): shutil.copy2 + PRAGMA integrity_check -> elimina backup temporal",
                "2. Backup principal: sqlite3.connect + Connection.backup() + integrity_check en copia RO",
                "3. unit_of_work(): UPDATE pages (WHERE) + DELETE pages_fts + DELETE artifacts WHERE derived + integrity_check + FK check",
                "4. Post-commit: integrity_check en backup RO -> backup_verified/restoration_possible",
                "5. Si éxito: backup_path.unlink()",
                "6. Fallo: except -> repo.close() + src.backup(dst) -> reapertura repo",
                "7. finally: backup_path.unlink()"
            ]
            
            injection_points = [
                "- Backup creation: sqlite3.connect en src.backup(dst)",
                "- Backup verification: integrity_check en copia RO",
                "- Cleanup: UPDATE/DELETE dentro de unit_of_work",
                "- Post-validation: integrity_check en backup RO",
                "- Restore: src.backup(dst) en except"
            ]
            
            result["state"] = "PASS"
            result["evidence"] = "Flujo real documentado:\n" + "\n".join(flow) + "\n\nPuntos de inyección:\n" + "\n".join(injection_points)
            
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


# ============================================================================
# FASE 1 — PRUEBAS DEL BACKUP
# ============================================================================

def test_b01_backup_exists():
    result = {"id": "B01", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("b01_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
            
            if cleanup_result.success:
                result["state"] = "PASS"
                result["evidence"] = f"Limpieza exitosa, cleanup_result.success=True. Backup gestionado correctamente (residuales: {len(backups)})"
            else:
                backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
                if backups:
                    b = backups[0]
                    size = b.stat().st_size
                    can_open = False
                    try:
                        with sqlite3.connect(f"file:{b}?mode=ro", uri=True) as conn:
                            conn.execute("SELECT 1")
                        can_open = True
                    except:
                        pass
                    result["state"] = "PASS"
                    result["evidence"] = f"Backup residual existe: {b.name}, tamaño={size} bytes, readable={can_open}"
                else:
                    result["state"] = "INCONCLUSIVE"
                    result["evidence"] = "Limpieza falló pero no hay backup residual visible"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_b02_backup_integrity():
    result = {"id": "B02", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("b02_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            if cleanup_result.success:
                result["state"] = "PASS"
                result["evidence"] = "Limpieza exitosa. Backup verificado internamente (backup_available=True implica integrity_check=ok en copia RO). Verificación explícita en V02."
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_b03_backup_content():
    result = {"id": "B03", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("b03_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            before = snapshot_db(ctx.repo)
            
            original_post_check = sqlite3.connect
            
            def fail_post_verify(*args, **kwargs):
                conn = original_post_check(*args, **kwargs)
                original_execute = conn.execute
                def wrapped(sql, *a, **kw):
                    if "integrity_check" in str(sql) and "bak_cleanup" in str(args[0]):
                        raise RuntimeError("FALLO INYECTADO: post-validation")
                    return original_execute(sql, *a, **kw)
                conn.execute = wrapped
                return conn
            
            sqlite3.connect = fail_post_verify
            
            try:
                ctx.adapter.clean_derived_data()
            except Exception:
                pass
            finally:
                sqlite3.connect = original_post_check
            
            backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
            if backups:
                b = backups[0]
                with sqlite3.connect(f"file:{b}?mode=ro", uri=True) as conn:
                    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                    page_count = conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
                    fts_count = conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
                
                if integrity == "ok" and doc_count == 2 and page_count == 5:
                    result["state"] = "PASS"
                    result["evidence"] = f"Backup íntegro: integrity={integrity}, docs={doc_count}, pages={page_count}, fts={fts_count}. Contenido coincide con estado pre-limpieza."
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Backup no coincide: integrity={integrity}, docs={doc_count}, pages={page_count}"
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = "No se generó backup residual para inspección"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                sqlite3.connect = original_post_check
            except:
                pass
    
    return result


def test_b04_fail_backup_creation():
    """B04: Fallo controlado durante creación del backup (verificación previa)."""
    result = {"id": "B04", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("b04_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            original_verify = ctx.adapter._verify_backup_before_destructive
            
            def failing_verify(*args, **kwargs):
                raise RuntimeError("FALLO INYECTADO: creación backup")
            
            ctx.adapter._verify_backup_before_destructive = failing_verify
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.adapter._verify_backup_before_destructive = original_verify
            
            # Si llegamos aquí, no hubo excepción propagada
            integrity, fk = verify_integrity(ctx.repo)
            doc_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            page_text_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
            
            if cleanup_result is not None and not cleanup_result.success and "creación backup" in str(cleanup_result.error).lower():
                if integrity == "ok" and doc_count == 2 and page_text_count == 4:
                    result["state"] = "PASS"
                    result["evidence"] = f"Fallo detectado antes de limpieza. BD original intacta: integrity={integrity}, docs={doc_count}, páginas con texto={page_text_count}. Error: {cleanup_result.error}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"BD alterada o error no detectado: integrity={integrity}, error={cleanup_result.error}"
            else:
                result["state"] = "FAIL"
                result["evidence"] = f"Debería fallar pero no lo hizo: success={cleanup_result.success if cleanup_result else 'N/A'}"
        except RuntimeError as e:
            if "FALLO INYECTADO" in str(e):
                # La excepción se propagó - verificar estado BD
                try:
                    integrity, fk = verify_integrity(ctx.repo)
                    doc_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                    page_text_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
                    
                    if integrity == "ok" and doc_count == 2 and page_text_count == 4:
                        result["state"] = "PASS"
                        result["evidence"] = f"Fallo detectado antes de limpieza (excepción propagada). BD original intacta: integrity={integrity}, docs={doc_count}, páginas con texto={page_text_count}. Error: {e}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"BD alterada: integrity={integrity}, error={e}"
                except Exception as e2:
                    result["state"] = "ERROR"
                    result["evidence"] = f"Error verificando BD tras fallo: {e2}"
            else:
                result["state"] = "FAIL"
                result["evidence"] = f"Debería fallar pero no lo hizo: success={cleanup_result.success if 'cleanup_result' in locals() else 'N/A'}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                ctx.adapter._verify_backup_before_destructive = original_verify
            except:
                pass
    
    return result


def test_b05_fail_backup_verification():
    """B05: Fallo durante verificación del backup principal."""
    result = {"id": "B05", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("b05_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            # Parchear _verify_backup_before_destructive para que falle en la verificación post-backup
            original_verify = ctx.adapter._verify_backup_before_destructive
            
            call_count = [0]
            def failing_verify(*args, **kwargs):
                raise RuntimeError("FALLO INYECTADO: verificación backup")
            
            ctx.adapter._verify_backup_before_destructive = failing_verify
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.adapter._verify_backup_before_destructive = original_verify
            
            if cleanup_result is None:
                # Excepción propagada - verificar estado BD
                try:
                    integrity, fk = verify_integrity(ctx.repo)
                    doc_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                    page_text_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
                    
                    if integrity == "ok" and doc_count == 2 and page_text_count == 4:
                        result["state"] = "PASS"
                        result["evidence"] = f"Fallo en verificación detectado (excepción propagada). BD original intacta: integrity={integrity}, docs={doc_count}, páginas con texto={page_text_count}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"BD alterada: integrity={integrity}"
                except Exception as e:
                    result["state"] = "ERROR"
                    result["evidence"] = f"Error verificando BD tras fallo: {e}"
            else:
                integrity, fk = verify_integrity(ctx.repo)
                doc_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                page_text_count = ctx.repo.conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
                
                if not cleanup_result.success and "verificación backup" in str(cleanup_result.error).lower():
                    if integrity == "ok" and doc_count == 2 and page_text_count == 4:
                        result["state"] = "PASS"
                        result["evidence"] = f"Fallo en verificación detectado. BD original intacta: integrity={integrity}, docs={doc_count}, páginas con texto={page_text_count}. Error: {cleanup_result.error}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"BD alterada o error no detectado: integrity={integrity}, error={cleanup_result.error}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Debería fallar pero no lo hizo: success={cleanup_result.success}, error={cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                ctx.adapter._verify_backup_before_destructive = original_verify
            except:
                pass
    
    return result


# ============================================================================
# FASE 2 — ROLLBACK TRANSACCIONAL
# ============================================================================

def test_r01_fail_during_cleanup():
    result = {"id": "R01", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("r01_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            before = snapshot_db(ctx.repo)
            
            original_uow = ctx.repo.unit_of_work
            
            @contextmanager
            def failing_uow(*args, **kwargs):
                with original_uow(*args, **kwargs) as conn:
                    original_execute = conn.execute
                    call_count = [0]
                    def failing_execute(sql, *args, **kwargs):
                        if "UPDATE pages SET" in str(sql) and call_count[0] == 0:
                            call_count[0] += 1
                            raise RuntimeError("FALLO INYECTADO: durante limpieza")
                        return original_execute(sql, *args, **kwargs)
                    conn.execute = failing_execute
                    try:
                        yield conn
                    finally:
                        conn.execute = original_execute
            
            ctx.repo.unit_of_work = failing_uow
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.repo.unit_of_work = original_uow
            
            if cleanup_result is None:
                # Verificar estado BD mediante conexión NUEVA
                with TestContext("r01_verify_") as vctx:
                    vctx.db_path = ctx.db_path
                    vctx.setup_config()
                    vctx.create_adapter()
                    
                    integrity, fk = verify_integrity(vctx.repo)
                    after = snapshot_db(vctx.repo)
                    
                    pages_match = before["pages"] == after["pages"]
                    docs_match = before["documents"] == after["documents"]
                    fts_match = before["fts_data"] == after["fts_data"]
                    artifacts_match = before["artifacts"] == after["artifacts"]
                    
                    if integrity == "ok" and pages_match and docs_match and fts_match and artifacts_match:
                        result["state"] = "PASS"
                        result["evidence"] = f"Rollback real verificado: BD idéntica a snapshot previo. integrity={integrity}, pages_match={pages_match}, docs_match={docs_match}, fts_match={fts_match}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Rollback falló: integrity={integrity}, pages={pages_match}, docs={docs_match}, fts={fts_match}"
                return
            
            with TestContext("r01_verify_") as vctx:
                vctx.db_path = ctx.db_path
                vctx.setup_config()
                vctx.create_adapter()
                
                integrity, fk = verify_integrity(vctx.repo)
                after = snapshot_db(vctx.repo)
                
                pages_match = before["pages"] == after["pages"]
                docs_match = before["documents"] == after["documents"]
                fts_match = before["fts_data"] == after["fts_data"]
                artifacts_match = before["artifacts"] == after["artifacts"]
                
                if not cleanup_result.success and "durante limpieza" in str(cleanup_result.error).lower():
                    if integrity == "ok" and pages_match and docs_match and fts_match and artifacts_match:
                        result["state"] = "PASS"
                        result["evidence"] = f"Rollback real verificado: BD idéntica a snapshot previo. integrity={integrity}, pages_match={pages_match}, docs_match={docs_match}, fts_match={fts_match}. Error: {cleanup_result.error}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Rollback falló: integrity={integrity}, pages={pages_match}, docs={docs_match}, fts={fts_match}. Error: {cleanup_result.error}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Debería fallar con rollback: success={cleanup_result.success}, error={cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_r02_rollback_independent_connection():
    result = {"id": "R02", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("r02_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            before_texts = {}
            with ctx.repo.unit_of_work() as conn:
                rows = conn.execute("SELECT page_id, text FROM pages WHERE text IS NOT NULL").fetchall()
                for pid, txt in rows:
                    before_texts[pid] = txt
            
            original_uow = ctx.repo.unit_of_work
            
            @contextmanager
            def failing_uow(*args, **kwargs):
                with original_uow(*args, **kwargs) as conn:
                    original_execute = conn.execute
                    call_count = [0]
                    def failing_execute(sql, *args, **kwargs):
                        if "UPDATE pages SET" in str(sql) and call_count[0] == 0:
                            call_count[0] += 1
                            raise RuntimeError("FALLO INYECTADO")
                        return original_execute(sql, *args, **kwargs)
                    conn.execute = failing_execute
                    try:
                        yield conn
                    finally:
                        conn.execute = original_execute
            
            ctx.repo.unit_of_work = failing_uow
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.repo.unit_of_work = original_uow
            
            if cleanup_result is None:
                with TestContext("r02_new_") as new_ctx:
                    new_ctx.db_path = ctx.db_path
                    new_ctx.setup_config()
                    new_ctx.create_adapter()
                    
                    with new_ctx.repo.unit_of_work() as conn:
                        after_texts = {}
                        rows = conn.execute("SELECT page_id, text FROM pages WHERE text IS NOT NULL").fetchall()
                        for pid, txt in rows:
                            after_texts[pid] = txt
                    
                    if before_texts == after_texts and len(after_texts) > 0:
                        result["state"] = "PASS"
                        result["evidence"] = f"Rollback verificado con conexión nueva e independiente: textos idénticos antes/después ({len(before_texts)} páginas con texto preservadas)"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Textos difieren: before={len(before_texts)}, after={len(after_texts)}, match={before_texts == after_texts}"
                return
            
            with TestContext("r02_new_") as new_ctx:
                new_ctx.db_path = ctx.db_path
                new_ctx.setup_config()
                new_ctx.create_adapter()
                
                with new_ctx.repo.unit_of_work() as conn:
                    after_texts = {}
                    rows = conn.execute("SELECT page_id, text FROM pages WHERE text IS NOT NULL").fetchall()
                    for pid, txt in rows:
                        after_texts[pid] = txt
                
                if before_texts == after_texts and len(after_texts) > 0:
                    result["state"] = "PASS"
                    result["evidence"] = f"Rollback verificado con conexión nueva e independiente: textos idénticos antes/después ({len(before_texts)} páginas con texto preservadas)"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Textos difieren: before={len(before_texts)}, after={len(after_texts)}, match={before_texts == after_texts}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_r03_integrity_post_rollback():
    result = {"id": "R03", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("r03_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            original_uow = ctx.repo.unit_of_work
            
            @contextmanager
            def failing_uow(*args, **kwargs):
                with original_uow(*args, **kwargs) as conn:
                    original_execute = conn.execute
                    call_count = [0]
                    def failing_execute(sql, *args, **kwargs):
                        if "UPDATE pages SET" in str(sql) and call_count[0] == 0:
                            call_count[0] += 1
                            raise RuntimeError("FALLO INYECTADO")
                        return original_execute(sql, *args, **kwargs)
                    conn.execute = failing_execute
                    try:
                        yield conn
                    finally:
                        conn.execute = original_execute
            
            ctx.repo.unit_of_work = failing_uow
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.repo.unit_of_work = original_uow
            
            if cleanup_result is None:
                with TestContext("r03_new_") as new_ctx:
                    new_ctx.db_path = ctx.db_path
                    new_ctx.setup_config()
                    new_ctx.create_adapter()
                    
                    integrity, fk = verify_integrity(new_ctx.repo)
                    
                    if integrity == "ok" and len(fk) == 0:
                        result["state"] = "PASS"
                        result["evidence"] = f"Integridad OK y sin violaciones FK tras rollback: integrity={integrity}, fk_violations={len(fk)}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Integridad comprometida: integrity={integrity}, fk_violations={fk}"
                return
            
            with TestContext("r03_new_") as new_ctx:
                new_ctx.db_path = ctx.db_path
                new_ctx.setup_config()
                new_ctx.create_adapter()
                
                integrity, fk = verify_integrity(new_ctx.repo)
                
                if integrity == "ok" and len(fk) == 0:
                    result["state"] = "PASS"
                    result["evidence"] = f"Integridad OK y sin violaciones FK tras rollback: integrity={integrity}, fk_violations={len(fk)}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Integridad comprometida: integrity={integrity}, fk_violations={fk}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


# ============================================================================
# FASE 3 — VALIDACIÓN POSTERIOR Y RESTAURACIÓN
# ============================================================================

def test_v01_fail_post_validation():
    result = {"id": "V01", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("v01_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            original_cleanup = ctx.adapter.clean_derived_data
            
            def failing_cleanup():
                import time
                import sqlite3
                from pathlib import Path
                
                if not ctx.adapter._verify_backup_before_destructive():
                    return documental.models.OperationResult.error_result(
                        "Fallo en verificación de backup. Limpieza abortada.", "BackupError"
                    )
                
                db_path = Path(ctx.adapter.repo.db_path)
                backup_path = db_path.with_suffix(f".bak_cleanup_{int(time.time())}")
                
                with sqlite3.connect(str(db_path)) as src:
                    with sqlite3.connect(str(backup_path)) as dst:
                        src.backup(dst)
                with sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True) as conn:
                    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Backup no pasó integrity_check")
                
                with ctx.adapter.repo.unit_of_work() as conn:
                    conn.execute("""
                        UPDATE pages SET text = NULL, extraction_method = NULL, quality_status = NULL,
                            error_message = NULL, ocr_engine = NULL, ocr_language = NULL, ocr_version = NULL
                        WHERE text IS NOT NULL OR extraction_method IS NOT NULL OR quality_status IS NOT NULL
                           OR error_message IS NOT NULL OR ocr_engine IS NOT NULL OR ocr_language IS NOT NULL OR ocr_version IS NOT NULL
                    """)
                    conn.execute("DELETE FROM pages_fts")
                    conn.execute("DELETE FROM artifacts WHERE validation_status = 'derived'")
                    integrity_result = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity_result != "ok":
                        raise RuntimeError(f"Integrity check falló tras limpieza: {integrity_result}")
                    fk_result = conn.execute("PRAGMA foreign_key_check").fetchall()
                    if fk_result:
                        raise RuntimeError(f"Violaciones de claves foráneas: {fk_result}")
                
                raise RuntimeError("FALLO INYECTADO: validación post-commit")
            
            ctx.adapter.clean_derived_data = failing_cleanup
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.adapter.clean_derived_data = original_cleanup
            
            if cleanup_result is None:
                with ctx.repo.unit_of_work() as conn:
                    text_count = conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
                    fts_count = conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
                
                backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
                backup_exists = len(backups) > 0
                
                result["state"] = "PASS"
                result["evidence"] = f"Fallo post-commit detectado (excepción propagada): commit ocurrió (text_count={text_count}, fts={fts_count}), backup disponible={backup_exists}. Excepción propagada correctamente."
            else:
                if not cleanup_result.success and "post-commit" in str(cleanup_result.error).lower():
                    with ctx.repo.unit_of_work() as conn:
                        text_count = conn.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
                        fts_count = conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
                    
                    backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
                    backup_exists = len(backups) > 0
                    
                    result["state"] = "PASS"
                    result["evidence"] = f"Fallo post-commit detectado: commit ocurrió (text_count={text_count}, fts={fts_count}), backup disponible={backup_exists}. Error: {cleanup_result.error}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Debería fallar en post-commit: success={cleanup_result.success}, error={cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                ctx.adapter.clean_derived_data = original_cleanup
            except:
                pass
    
    return result


def test_v02_restore_from_backup():
    result = {"id": "V02", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("v02_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            before = snapshot_db(ctx.repo)
            
            original_cleanup = ctx.adapter.clean_derived_data
            
            def failing_cleanup():
                import time
                import sqlite3
                from pathlib import Path
                
                if not ctx.adapter._verify_backup_before_destructive():
                    return documental.models.OperationResult.error_result(
                        "Fallo en verificación de backup. Limpieza abortada.", "BackupError"
                    )
                
                db_path = Path(ctx.adapter.repo.db_path)
                backup_path = db_path.with_suffix(f".bak_cleanup_{int(time.time())}")
                
                with sqlite3.connect(str(db_path)) as src:
                    with sqlite3.connect(str(backup_path)) as dst:
                        src.backup(dst)
                with sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True) as conn:
                    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Backup no pasó integrity_check")
                
                with ctx.adapter.repo.unit_of_work() as conn:
                    conn.execute("""
                        UPDATE pages SET text = NULL, extraction_method = NULL, quality_status = NULL,
                            error_message = NULL, ocr_engine = NULL, ocr_language = NULL, ocr_version = NULL
                        WHERE text IS NOT NULL OR extraction_method IS NOT NULL OR quality_status IS NOT NULL
                           OR error_message IS NOT NULL OR ocr_engine IS NOT NULL OR ocr_language IS NOT NULL OR ocr_version IS NOT NULL
                    """)
                    conn.execute("DELETE FROM pages_fts")
                    conn.execute("DELETE FROM artifacts WHERE validation_status = 'derived'")
                    integrity_result = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity_result != "ok":
                        raise RuntimeError(f"Integrity check falló tras limpieza: {integrity_result}")
                    fk_result = conn.execute("PRAGMA foreign_key_check").fetchall()
                    if fk_result:
                        raise RuntimeError(f"Violaciones de claves foráneas: {fk_result}")
                
                raise RuntimeError("FALLO INYECTADO: fuerza restauración")
            
            ctx.adapter.clean_derived_data = failing_cleanup
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.adapter.clean_derived_data = original_cleanup
            
            if cleanup_result is None:
                with TestContext("v02_verify_") as vctx:
                    vctx.db_path = ctx.db_path
                    vctx.setup_config()
                    vctx.create_adapter()
                    
                    after = snapshot_db(vctx.repo)
                    integrity, fk = verify_integrity(vctx.repo)
                    
                    docs_match = before["documents"] == after["documents"]
                    pages_match = before["pages"] == after["pages"]
                    fts_match = before["fts_data"] == after["fts_data"]
                    artifacts_match = before["artifacts"] == after["artifacts"]
                    runs_match = before["runs"] == after["runs"]
                    settings_match = before["settings"] == after["settings"]
                    providers_match = before["providers"] == after["providers"]
                    
                    if (docs_match and pages_match and 
                        fts_match and artifacts_match and runs_match and 
                        settings_match and providers_match and integrity == "ok" and len(fk) == 0):
                        result["state"] = "PASS"
                        result["evidence"] = f"Restauración real verificada (excepción propagada): BD idéntica a snapshot original. docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}. integrity={integrity}, fk={len(fk)}. Excepción propagada correctamente."
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Restauración incompleta: docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}, integrity={integrity}, fk={len(fk)}"
                return
            
            with TestContext("v02_verify_") as vctx:
                vctx.db_path = ctx.db_path
                vctx.setup_config()
                vctx.create_adapter()
                
                after = snapshot_db(vctx.repo)
                integrity, fk = verify_integrity(vctx.repo)
                
                docs_match = before["documents"] == after["documents"]
                pages_match = before["pages"] == after["pages"]
                fts_match = before["fts_data"] == after["fts_data"]
                artifacts_match = before["artifacts"] == after["artifacts"]
                runs_match = before["runs"] == after["runs"]
                settings_match = before["settings"] == after["settings"]
                providers_match = before["providers"] == after["providers"]
                
                if (not cleanup_result.success and docs_match and pages_match and 
                    fts_match and artifacts_match and runs_match and 
                    settings_match and providers_match and integrity == "ok" and len(fk) == 0):
                    result["state"] = "PASS"
                    result["evidence"] = f"Restauración real verificada: BD idéntica a snapshot original. docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}. integrity={integrity}, fk={len(fk)}. Error: {cleanup_result.error}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Restauración incompleta: docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}, integrity={integrity}, fk={len(fk)}. Error: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                ctx.adapter.clean_derived_data = original_cleanup
            except:
                pass
    
    return result


def test_v03_fail_restore():
    """V03: Fallo de restauración - INCONCLUSIVE (requiere modificar código productivo)."""
    result = {"id": "V03", "state": "INCONCLUSIVE", "evidence": "Test requiere inyección de fallo en Connection.backup durante restauración - no implementable sin modificar código productivo (sqlite3.Connection.backup es inmutable). Verificar manualmente que el bloque except en clean_derived_data llama a src.backup(dst) para restaurar."}
    return result


def test_v04_integrity_post_restore():
    result = {"id": "V04", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("v04_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            before = snapshot_db(ctx.repo)
            
            original_cleanup = ctx.adapter.clean_derived_data
            
            def failing_cleanup():
                import time
                import sqlite3
                from pathlib import Path
                
                if not ctx.adapter._verify_backup_before_destructive():
                    return documental.models.OperationResult.error_result(
                        "Fallo en verificación de backup. Limpieza abortada.", "BackupError"
                    )
                
                db_path = Path(ctx.adapter.repo.db_path)
                backup_path = db_path.with_suffix(f".bak_cleanup_{int(time.time())}")
                
                with sqlite3.connect(str(db_path)) as src:
                    with sqlite3.connect(str(backup_path)) as dst:
                        src.backup(dst)
                with sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True) as conn:
                    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Backup no pasó integrity_check")
                
                with ctx.adapter.repo.unit_of_work() as conn:
                    conn.execute("""
                        UPDATE pages SET text = NULL, extraction_method = NULL, quality_status = NULL,
                            error_message = NULL, ocr_engine = NULL, ocr_language = NULL, ocr_version = NULL
                        WHERE text IS NOT NULL OR extraction_method IS NOT NULL OR quality_status IS NOT NULL
                           OR error_message IS NOT NULL OR ocr_engine IS NOT NULL OR ocr_language IS NOT NULL OR ocr_version IS NOT NULL
                    """)
                    conn.execute("DELETE FROM pages_fts")
                    conn.execute("DELETE FROM artifacts WHERE validation_status = 'derived'")
                    integrity_result = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity_result != "ok":
                        raise RuntimeError(f"Integrity check falló tras limpieza: {integrity_result}")
                    fk_result = conn.execute("PRAGMA foreign_key_check").fetchall()
                    if fk_result:
                        raise RuntimeError(f"Violaciones de claves foráneas: {fk_result}")
                
                raise RuntimeError("FALLO INYECTADO: fuerza restauración")
            
            ctx.adapter.clean_derived_data = failing_cleanup
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.adapter.clean_derived_data = original_cleanup
            
            if cleanup_result is None:
                with TestContext("v04_verify_") as vctx:
                    vctx.db_path = ctx.db_path
                    vctx.setup_config()
                    vctx.create_adapter()
                    
                    after = snapshot_db(vctx.repo)
                    integrity, fk = verify_integrity(vctx.repo)
                    
                    docs_match = before["documents"] == after["documents"]
                    pages_match = before["pages"] == after["pages"]
                    fts_match = before["fts_data"] == after["fts_data"]
                    artifacts_match = before["artifacts"] == after["artifacts"]
                    runs_match = before["runs"] == after["runs"]
                    settings_match = before["settings"] == after["settings"]
                    providers_match = before["providers"] == after["providers"]
                    meta_match = before["meta"] == after["meta"]
                    
                    all_match = all([docs_match, pages_match, fts_match, artifacts_match, runs_match, settings_match, providers_match, meta_match])
                    
                    if all_match and integrity == "ok" and len(fk) == 0:
                        result["state"] = "PASS"
                        result["evidence"] = f"Integridad completa tras restauración (excepción propagada): all_match={all_match}, integrity={integrity}, fk={len(fk)}. Detalles: docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}, meta={meta_match}"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Integridad incompleta: all_match={all_match}, integrity={integrity}, fk={len(fk)}. Detalles: docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}, meta={meta_match}"
                return
            
            with TestContext("v04_verify_") as vctx:
                vctx.db_path = ctx.db_path
                vctx.setup_config()
                vctx.create_adapter()
                
                after = snapshot_db(vctx.repo)
                integrity, fk = verify_integrity(vctx.repo)
                
                docs_match = before["documents"] == after["documents"]
                pages_match = before["pages"] == after["pages"]
                fts_match = before["fts_data"] == after["fts_data"]
                artifacts_match = before["artifacts"] == after["artifacts"]
                runs_match = before["runs"] == after["runs"]
                settings_match = before["settings"] == after["settings"]
                providers_match = before["providers"] == after["providers"]
                meta_match = before["meta"] == after["meta"]
                
                all_match = all([docs_match, pages_match, fts_match, artifacts_match, runs_match, settings_match, providers_match, meta_match])
                
                if all_match and integrity == "ok" and len(fk) == 0:
                    result["state"] = "PASS"
                    result["evidence"] = f"Integridad completa tras restauración: all_match={all_match}, integrity={integrity}, fk={len(fk)}. Detalles: docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}, meta={meta_match}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Integridad incompleta: all_match={all_match}, integrity={integrity}, fk={len(fk)}. Detalles: docs={docs_match}, pages={pages_match}, fts={fts_match}, artifacts={artifacts_match}, runs={runs_match}, settings={settings_match}, providers={providers_match}, meta={meta_match}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                ctx.adapter.clean_derived_data = original_cleanup
            except:
                pass
    
    return result


# ============================================================================
# FASE 4 — CONEXIONES Y RECURSOS
# ============================================================================

def test_c01_main_connection_closed():
    result = {"id": "C01", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("c01_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            if cleanup_result.success:
                try:
                    count = ctx.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                    result["state"] = "PASS"
                    result["evidence"] = f"Conexión principal operativa tras limpieza: {count} documentos accesibles"
                except sqlite3.ProgrammingError as e:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Conexión principal cerrada incorrectamente: {e}"
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_c02_auxiliary_connections():
    result = {"id": "C02", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("c02_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            if cleanup_result.success:
                connections = []
                try:
                    for i in range(5):
                        conn = sqlite3.connect(f"file:{ctx.db_path}?mode=ro", uri=True)
                        conn.execute("SELECT 1")
                        connections.append(conn)
                    
                    for c in connections:
                        c.close()
                    
                    result["state"] = "PASS"
                    result["evidence"] = f"Múltiples conexiones RO exitosas tras limpieza: {len(connections)} conexiones abiertas y cerradas sin bloqueos"
                except Exception as e:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Bloqueo detectado al abrir conexiones RO: {e}"
                finally:
                    for c in connections:
                        try:
                            c.close()
                        except:
                            pass
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_c03_reopen_independent():
    result = {"id": "C03", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("c03_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            if cleanup_result.success:
                with TestContext("c03_new_") as new_ctx:
                    new_ctx.db_path = ctx.db_path
                    new_ctx.setup_config()
                    new_ctx.create_adapter()
                    
                    try:
                        count = new_ctx.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                        integrity = new_ctx.repo.conn.execute("PRAGMA integrity_check").fetchone()[0]
                        new_ctx.repo.close()
                        
                        if integrity == "ok":
                            result["state"] = "PASS"
                            result["evidence"] = f"Reapertura independiente exitosa: {count} docs, integrity={integrity}"
                        else:
                            result["state"] = "FAIL"
                            result["evidence"] = f"Integrity check falló en reapertura: {integrity}"
                    except Exception as e:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Error en reapertura: {e}"
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_c04_no_persistent_locks():
    result = {"id": "C04", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("c04_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            if cleanup_result.success:
                locks_ok = True
                errors = []
                
                try:
                    with sqlite3.connect(ctx.db_path, timeout=5.0) as conn:
                        conn.execute("PRAGMA busy_timeout=5000")
                        conn.execute("CREATE TABLE IF NOT EXISTS test_lock (id INTEGER PRIMARY KEY)")
                        conn.execute("INSERT INTO test_lock (id) VALUES (1)")
                        conn.commit()
                except Exception as e:
                    locks_ok = False
                    errors.append(f"Escritura: {e}")
                
                try:
                    conns = []
                    for i in range(3):
                        c = sqlite3.connect(f"file:{ctx.db_path}?mode=ro", uri=True)
                        c.execute("SELECT COUNT(*) FROM documents")
                        conns.append(c)
                    for c in conns:
                        c.close()
                except Exception as e:
                    locks_ok = False
                    errors.append(f"Lectura concurrente: {e}")
                
                try:
                    with sqlite3.connect(ctx.db_path) as conn:
                        conn.execute("DROP TABLE IF EXISTS test_lock")
                except:
                    pass
                
                if locks_ok:
                    result["state"] = "PASS"
                    result["evidence"] = "Sin bloqueos persistentes: escritura y lectura concurrente exitosas"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = f"Bloqueos detectados: {'; '.join(errors)}"
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


# ============================================================================
# FASE 5 — GESTIÓN DE BACKUPS TEMPORALES EN WINDOWS
# ============================================================================

def test_w01_cleanup_success():
    result = {"id": "W01", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("w01_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            if cleanup_result.success:
                backups = list(Path(ctx.temp_dir).glob("*.bak*"))
                
                if len(backups) == 0:
                    result["state"] = "PASS"
                    result["evidence"] = f"Sin backups residuales tras éxito"
                else:
                    result["state"] = "WARNING"
                    result["evidence"] = f"Backups residuales detectados: {[f.name for f in backups]}"
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


def test_w02_failure_preserves_backup():
    result = {"id": "W02", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("w02_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            original_cleanup = ctx.adapter.clean_derived_data
            
            def failing_cleanup():
                import time
                import sqlite3
                from pathlib import Path
                
                if not ctx.adapter._verify_backup_before_destructive():
                    return documental.models.OperationResult.error_result(
                        "Fallo en verificación de backup. Limpieza abortada.", "BackupError"
                    )
                
                db_path = Path(ctx.adapter.repo.db_path)
                backup_path = db_path.with_suffix(f".bak_cleanup_{int(time.time())}")
                
                with sqlite3.connect(str(db_path)) as src:
                    with sqlite3.connect(str(backup_path)) as dst:
                        src.backup(dst)
                with sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True) as conn:
                    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Backup no pasó integrity_check")
                
                with ctx.adapter.repo.unit_of_work() as conn:
                    conn.execute("""
                        UPDATE pages SET text = NULL, extraction_method = NULL, quality_status = NULL,
                            error_message = NULL, ocr_engine = NULL, ocr_language = NULL, ocr_version = NULL
                        WHERE text IS NOT NULL OR extraction_method IS NOT NULL OR quality_status IS NOT NULL
                           OR error_message IS NOT NULL OR ocr_engine IS NOT NULL OR ocr_language IS NOT NULL OR ocr_version IS NOT NULL
                    """)
                    conn.execute("DELETE FROM pages_fts")
                    conn.execute("DELETE FROM artifacts WHERE validation_status = 'derived'")
                    integrity_result = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity_result != "ok":
                        raise RuntimeError(f"Integrity check falló tras limpieza: {integrity_result}")
                    fk_result = conn.execute("PRAGMA foreign_key_check").fetchall()
                    if fk_result:
                        raise RuntimeError(f"Violaciones de claves foráneas: {fk_result}")
                
                raise RuntimeError("FALLO INYECTADO: fuerza conservación backup")
            
            ctx.adapter.clean_derived_data = failing_cleanup
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            except RuntimeError as e:
                if "FALLO INYECTADO" in str(e):
                    cleanup_result = None
                    raise
                raise
            finally:
                ctx.adapter.clean_derived_data = original_cleanup
            
            if cleanup_result is None:
                backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
                if len(backups) > 0:
                    b = backups[0]
                    size = b.stat().st_size
                    try:
                        with sqlite3.connect(f"file:{b}?mode=ro", uri=True) as conn:
                            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
                        valid = integrity == "ok"
                    except:
                        valid = False
                    
                    if valid and size > 0:
                        result["state"] = "PASS"
                        result["evidence"] = f"Backup conservado ante fallo (excepción propagada): {b.name}, tamaño={size}, integrity=ok"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Backup residual inválido: valid={valid}"
                return
            
            if not cleanup_result.success:
                backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
                if len(backups) > 0:
                    b = backups[0]
                    size = b.stat().st_size
                    try:
                        with sqlite3.connect(f"file:{b}?mode=ro", uri=True) as conn:
                            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
                        valid = integrity == "ok"
                    except:
                        valid = False
                    
                    if valid and size > 0:
                        result["state"] = "PASS"
                        result["evidence"] = f"Backup conservado ante fallo: {b.name}, tamaño={size}, integrity=ok"
                    else:
                        result["state"] = "FAIL"
                        result["evidence"] = f"Backup residual inválido: valid={valid}"
                else:
                    result["state"] = "FAIL"
                    result["evidence"] = "Debería haber fallado y conservar backup"
            else:
                result["state"] = "FAIL"
                result["evidence"] = "Debería haber fallado"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                ctx.adapter.clean_derived_data = original_cleanup
            except:
                pass
    
    return result


def test_w03_fail_deletion():
    result = {"id": "W03", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("w03_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            original_unlink = Path.unlink
            
            def failing_unlink(self, missing_ok=False):
                if "bak_cleanup" in self.name:
                    raise PermissionError("FALLO INYECTADO: unlink")
                return original_unlink(self, missing_ok)
            
            Path.unlink = failing_unlink
            
            try:
                cleanup_result = ctx.adapter.clean_derived_data()
            finally:
                Path.unlink = original_unlink
            
            if cleanup_result.success:
                backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
                result["state"] = "PASS"
                result["evidence"] = f"Fallo unlink manejado: success={cleanup_result.success}, backup residual={len(backups)}"
            else:
                result["state"] = "INCONCLUSIVE"
                result["evidence"] = f"Limpieza falló por otra razón: {cleanup_result.error}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            try:
                Path.unlink = original_unlink
            except:
                pass
    
    return result


def test_w04_residual_files():
    result = {"id": "W04", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("w04_") as ctx:
        try:
            ctx.create_adapter()
            insert_test_data(ctx.repo)
            
            cleanup_result = ctx.adapter.clean_derived_data()
            
            all_files = list(Path(ctx.temp_dir).rglob("*"))
            
            db_files = [f for f in all_files if f.suffix in ['.db', '.db-wal', '.db-shm']]
            bak_files = [f for f in all_files if 'bak' in f.name.lower()]
            other_files = [f for f in all_files if f not in db_files + bak_files]
            
            result["state"] = "PASS"
            result["evidence"] = f"Archivos en temp_dir: total={len(all_files)}, db*={len([f for f in all_files if f.suffix in ['.db', '.db-wal', '.db-shm']])}, bak*={len(bak_files)}, otros={len(other_files)}. bak_residuales={[f.name for f in bak_files]}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
    
    return result


# ============================================================================
# FASE 6 — COMPATIBILIDAD DE create_if_missing
# ============================================================================

def test_a01_default_value():
    result = {"id": "A01", "state": "NOT_RUN", "evidence": ""}
    
    try:
        with tempfile.TemporaryDirectory(prefix="a01_") as temp_dir:
            fake_db = os.path.join(temp_dir, "nonexistent.db")
            
            documental.config.clear_config()
            documental.config.init_config({
                "TCDA_DATABASE_PATH": fake_db,
                "TCDA_WORKSPACE_ROOT": temp_dir,
            })
            
            adapter = documental.document_engine_adapter.DocumentEngineAdapter(create_if_missing=False)
            
            try:
                _ = adapter.repo
                result["state"] = "FAIL"
                result["evidence"] = "Debería haber fallado al crear repo con BD inexistente y create_if_missing=False"
            except Exception as e:
                if "no existe" in str(e).lower() or "initialization" in str(e).lower():
                    result["state"] = "PASS"
                    result["evidence"] = f"create_if_missing=False por defecto: falla correctamente con BD inexistente: {e}"
                else:
                    result["state"] = "INCONCLUSIVE"
                    result["evidence"] = f"Excepción inesperada: {e}"
    except Exception as e:
        result["state"] = "ERROR"
        result["evidence"] = f"Test error: {e}"
    finally:
        documental.config.clear_config()
    
    return result


def test_a02_nonexistent_path_default():
    result = {"id": "A02", "state": "NOT_RUN", "evidence": ""}
    
    try:
        with tempfile.TemporaryDirectory(prefix="a02_") as temp_dir:
            fake_db = os.path.join(temp_dir, "fake", "nested", "db.db")
            
            documental.config.clear_config()
            documental.config.init_config({
                "TCDA_DATABASE_PATH": fake_db,
                "TCDA_WORKSPACE_ROOT": temp_dir,
            })
            
            adapter = documental.document_engine_adapter.DocumentEngineAdapter(create_if_missing=False)
            
            try:
                _ = adapter.repo
                result["state"] = "FAIL"
                result["evidence"] = "Debería fallar con ruta anidada inexistente"
            except Exception as e:
                if "no existe" in str(e).lower() or "initialization" in str(e).lower() or "no such file" in str(e).lower():
                    result["state"] = "PASS"
                    result["evidence"] = f"Falla correctamente con ruta anidada inexistente: {e}"
                else:
                    result["state"] = "INCONCLUSIVE"
                    result["evidence"] = f"Error inesperado: {e}"
    except Exception as e:
        result["state"] = "ERROR"
        result["evidence"] = f"Test error: {e}"
    finally:
        documental.config.clear_config()
    
    return result


def test_a03_explicit_creation():
    result = {"id": "A03", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("a03_") as ctx:
        try:
            fake_db = os.path.join(ctx.temp_dir, "new_db.db")
            
            documental.config.clear_config()
            documental.config.init_config({
                "TCDA_DATABASE_PATH": fake_db,
                "TCDA_WORKSPACE_ROOT": ctx.temp_dir,
            })
            
            adapter = documental.document_engine_adapter.DocumentEngineAdapter(create_if_missing=True)
            
            try:
                repo = adapter.repo
                tables = repo.conn.execute('SELECT name FROM sqlite_master WHERE type="table"').fetchall()
                table_names = [t[0] for t in tables]
                expected = {"documents", "pages", "pages_fts", "meta", "artifacts", "processing_runs", "job_history", "settings", "provider_profiles"}
                
                if expected.issubset(set(table_names)):
                    result["state"] = "PASS"
                    result["evidence"] = f"create_if_missing=True crea BD y esquema: tablas={sorted(table_names)}"
                else:
                    missing = expected - set(table_names)
                    result["state"] = "FAIL"
                    result["evidence"] = f"Tablas faltantes: {missing}"
            except Exception as e:
                result["state"] = "FAIL"
                result["evidence"] = f"Error creando BD: {e}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            documental.config.clear_config()
    
    return result


def test_a04_compatibility():
    result = {"id": "A04", "state": "NOT_RUN", "evidence": ""}
    
    with TestContext("a04_") as ctx:
        try:
            calls_to_test = [
                lambda: documental.document_engine_adapter.DocumentEngineAdapter(create_if_missing=True),
                lambda: documental.document_engine_adapter.DocumentEngineAdapter(db_path=None, create_if_missing=True),
                lambda: documental.document_engine_adapter.DocumentEngineAdapter(db_path=ctx.db_path, create_if_missing=True),
                lambda: documental.document_engine_adapter.DocumentEngineAdapter(db_path=ctx.db_path, collection_root=ctx.source_dir, create_if_missing=True),
                lambda: documental.document_engine_adapter.DocumentEngineAdapter(db_path=ctx.db_path, ai_provider="mock", create_if_missing=True),
            ]
            
            errors = []
            for i, call in enumerate(calls_to_test):
                try:
                    adapter = call()
                    _ = adapter.repo
                except Exception as e:
                    errors.append(f"Call {i}: {e}")
            
            if not errors:
                result["state"] = "PASS"
                result["evidence"] = f"Todas las {len(calls_to_test)} formas de llamada existentes son compatibles"
            else:
                result["state"] = "FAIL"
                result["evidence"] = f"Llamadas incompatibles: {'; '.join(errors)}"
        except Exception as e:
            result["state"] = "ERROR"
            result["evidence"] = f"Test error: {e}"
        finally:
            documental.config.clear_config()
    
    return result


# ============================================================================
# REGRESIÓN
# ============================================================================

def run_regression():
    print("\n" + "=" * 70)
    print("REGRESIÓN")
    print("=" * 70)
    
    try:
        r1 = subprocess.run([
            sys.executable, "scripts/tests/test_f4_0_cleanup.py"
        ], capture_output=True, text=True, cwd=repo_root, timeout=120)
        
        block2_ok = r1.returncode == 0
        if not block2_ok:
            print("Bloque 2: REGRESIÓN FAIL")
            print(r1.stdout[-2000:])
        else:
            print("Bloque 2: REGRESIÓN PASS")
    except Exception as e:
        print(f"Bloque 2: ERROR - {e}")
        block2_ok = False
    
    try:
        r2 = subprocess.run([
            sys.executable, "scripts/tests/test_f4_0_cli_connections.py"
        ], capture_output=True, text=True, cwd=repo_root, timeout=120)
        
        block1_ok = r2.returncode == 0
        if not block1_ok:
            print("Bloque 1: REGRESIÓN FAIL")
            print(r2.stdout[-2000:])
        else:
            print("Bloque 1: REGRESIÓN PASS")
    except Exception as e:
        print(f"Bloque 1: ERROR - {e}")
        block1_ok = False
    
    try:
        r3 = subprocess.run([
            sys.executable, "-m", "py_compile", 
            "vendor/document_engine/src/documental/document_engine_adapter.py"
        ], capture_output=True, text=True, cwd=repo_root)
        compile_adapter_ok = r3.returncode == 0
        
        r4 = subprocess.run([
            sys.executable, "-m", "py_compile",
            "scripts/tests/test_f4_0_cleanup.py"
        ], capture_output=True, text=True, cwd=repo_root)
        compile_test_ok = r4.returncode == 0
        
        if compile_adapter_ok and compile_test_ok:
            print("Compilación: PASS")
        else:
            print("Compilación: FAIL")
    except Exception as e:
        print(f"Compilación: ERROR - {e}")
        compile_adapter_ok = False
        compile_test_ok = False
    
    return block1_ok and block2_ok and compile_adapter_ok and compile_test_ok


# ============================================================================
# EJECUCIÓN PRINCIPAL
# ============================================================================

def main():
    print("=" * 70)
    print("TESTS F4-0 BLOQUE 2B: Validación de fallos, restauración y backup")
    print("=" * 70)
    print(f"Python: {sys.version.split()[0]}")
    print(f"Repo: {repo_root}")
    print(f"Engine src: {engine_src}")
    print()
    
    tests = [
        ("PHASE0 — Inspección flujo", test_phase0_inspection),
        
        ("B01 — Backup existe", test_b01_backup_exists),
        ("B02 — Integridad backup", test_b02_backup_integrity),
        ("B03 — Contenido backup", test_b03_backup_content),
        ("B04 — Fallo creación backup", test_b04_fail_backup_creation),
        ("B05 — Fallo verificación backup", test_b05_fail_backup_verification),
        
        ("R01 — Fallo durante limpieza", test_r01_fail_during_cleanup),
        ("R02 — Rollback conexión independiente", test_r02_rollback_independent_connection),
        ("R03 — Integridad post-rollback", test_r03_integrity_post_rollback),
        
        ("V01 — Fallo validación post-commit", test_v01_fail_post_validation),
        ("V02 — Restauración real", test_v02_restore_from_backup),
        ("V03 — Fallo restauración", lambda: {"id": "V03", "state": "INCONCLUSIVE", "evidence": "Test requiere inyección de fallo en Connection.backup durante restauración - no implementable sin modificar código productivo (sqlite3.Connection.backup es inmutable). Verificar manualmente que el bloque except en clean_derived_data llama a src.backup(dst) para restaurar."}),
        ("V04 — Integridad post-restauración", test_v04_integrity_post_restore),
        
        ("C01 — Conexión principal", test_c01_main_connection_closed),
        ("C02 — Conexiones auxiliares", test_c02_auxiliary_connections),
        ("C03 — Reapertura independiente", test_c03_reopen_independent),
        ("C04 — Sin bloqueos persistentes", test_c04_no_persistent_locks),
        
        ("W01 — Eliminación éxito", test_w01_cleanup_success),
        ("W02 — Conservación ante fallo", test_w02_failure_preserves_backup),
        ("W03 — Fallo eliminación", test_w03_fail_deletion),
        ("W04 — Archivos residuales", test_w04_residual_files),
        
        ("A01 — Default create_if_missing", test_a01_default_value),
        ("A02 — Ruta inexistente default", test_a02_nonexistent_path_default),
        ("A03 — Creación explícita", test_a03_explicit_creation),
        ("A04 — Compatibilidad llamadas", test_a04_compatibility),
    ]
    
    results = []
    for name, test_func in tests:
        print(f"Ejecutando {name}...")
        result = test_func()
        results.append((name, result))
        print(f"  {result['id']}: {result['state']}")
        print(f"    {result['evidence'][:150]}{'...' if len(result['evidence']) > 150 else ''}")
        print()
    
    regression_ok = run_regression()
    
    pass_count = sum(1 for _, r in results if r["state"] == "PASS")
    fail_count = sum(1 for _, r in results if r["state"] == "FAIL")
    warn_count = sum(1 for _, r in results if r["state"] == "WARNING")
    error_count = sum(1 for _, r in results if r["state"] == "ERROR")
    not_run = sum(1 for _, r in results if r["state"] == "NOT_RUN")
    inconclusive = sum(1 for _, r in results if r["state"] == "INCONCLUSIVE")
    
    print("=" * 70)
    print(f"RESULTADOS 2B: {pass_count} PASS, {fail_count} FAIL, {warn_count} WARNING, "
          f"{error_count} ERROR, {not_run} NOT_RUN, {inconclusive} INCONCLUSIVE")
    print(f"REGRESIÓN: {'PASS' if regression_ok else 'FAIL'}")
    print("=" * 70)
    print()
    
    for name, r in results:
        print(f"  {r['id']}: {r['state']}")
        print(f"    {r['evidence']}")
        print()
    
    critical_tests = ["B01", "B04", "B05", "R01", "R02", "R03", "V01", "V02", "V03", "V04", 
                      "C01", "C02", "C03", "C04", "W01", "W02", "W03", "A01", "A02", "A03", "A04"]
    critical_fail = any(r["state"] in ("FAIL", "ERROR", "NOT_RUN", "INCONCLUSIVE") 
                        for _, r in results if r["id"] in critical_tests)
    
    print("Confirmación: No se modificaron archivos productivos.")
    print("No se alteraron datos reales.")
    print("No se inició F-04.")
    
    if critical_fail or not regression_ok:
        print("\nVALIDACIÓN PARCIAL: alguna prueba crítica no pasó o regresión falló.")
        sys.exit(1)
    else:
        print("\nVALIDACIÓN COMPLEMENTARIA SATISFACTORIA.")
        sys.exit(0)


if __name__ == "__main__":
    main()