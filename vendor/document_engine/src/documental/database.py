"""Repository simplificado para Fase 1."""
import sqlite3
import logging
import threading
import json
from pathlib import Path
from contextlib import contextmanager
from typing import List, Dict, Any, Optional
from .config import get_config
from .models import JobState
logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Error explícito ante ausencia o invalidez de configuración de BD."""


class InitializationError(Exception):
    """Error al inicializar una base de datos nueva o existente."""


class Repository:
    def __init__(self, db_path=None, create_if_missing=False):
        """
        Inicializar repositorio.
        
        Args:
            db_path: Ruta absoluta a la base de datos. Si None, usa configuración TCDA_.
            create_if_missing: Si True, crea la BD y tablas si no existe. 
                             Si False (default), falla si la BD no existe.
                             F1-D01: creación explícita y controlada.
        """
        if db_path is None:
            db_path = get_config().database_path
        if db_path is None:
            raise ConfigurationError("No configurada ruta de base de datos: define TCDA_DATABASE_PATH o una ruta válida.")
        self.db_path = Path(db_path)
        if not self.db_path.is_absolute():
            raise ConfigurationError(f"Ruta de base de datos no absoluta: {self.db_path}")
        self.conn = None
        self._lock = threading.RLock()
        self._open(create_if_missing=create_if_missing)
    
    def _open(self, create_if_missing=False):
        """
        Abrir conexión a la base de datos.
        
        F1-D01: No crear BD implícitamente. Si create_if_missing=False y la BD no existe,
        lanzar InitializationError. Si create_if_missing=True, crear tablas (inicialización explícita).
        """
        try:
            db_exists = self.db_path.exists()
            if not db_exists and not create_if_missing:
                raise InitializationError(
                    f"Base de datos no existe: {self.db_path}. "
                    "Use create_if_missing=True para inicialización explícita."
                )
            
            # Ensure database directory exists (critical for frozen mode)
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            # F2-04: busy_timeout 30s para contención
            self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=30.0)
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            
            # Check if tables exist (database initialized)
            tables_exist = self._tables_exist()
            
            if not tables_exist and create_if_missing:
                self._create_tables()
                logger.info(f"BD inicializada explícitamente: {self.db_path}")
            elif not tables_exist and not create_if_missing:
                # Database file exists but not initialized
                raise InitializationError(
                    f"Base de datos existe pero no está inicializada: {self.db_path}. "
                    "Use create_if_missing=True para inicializar."
                )
            else:
                logger.info(f"DB abierta: {self.db_path}")
        except Exception as e:
            logger.error(f"Error DB: {e}")
            raise
    def _tables_exist(self) -> bool:
        """Verificar si las tablas principales existen."""
        try:
            cur = self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
                "('documents', 'pages', 'provider_profiles', 'settings', 'meta')"
            )
            tables = [row[0] for row in cur.fetchall()]
            # Consider initialized if at least documents and pages exist
            return 'documents' in tables and 'pages' in tables
        except Exception:
            return False

    def _create_tables(self):
        with self._lock:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    relative_path TEXT UNIQUE,
                    filename TEXT,
                    content_sha256 TEXT,
                    file_size INTEGER,
                    modified_at TEXT,
                    page_count INTEGER,
                    status TEXT DEFAULT 'indexed',
                    last_processed_at TEXT
                );
                CREATE TABLE IF NOT EXISTS pages (
                    page_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    text TEXT,
                    extraction_method TEXT,
                    quality_status TEXT,
                    error_message TEXT,
                    ocr_engine TEXT,
                    ocr_language TEXT,
                    ocr_version TEXT,
                    UNIQUE(document_id, page_number)
                );
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                CREATE TABLE IF NOT EXISTS artifacts (
                    artifact_key TEXT PRIMARY KEY, content_sha256 TEXT,
                    extraction_version TEXT, artifact_path TEXT,
                    validation_status TEXT DEFAULT 'valid');
                CREATE TABLE IF NOT EXISTS processing_runs (
                    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT DEFAULT (datetime('now')),
                    finished_at TEXT, run_type TEXT NOT NULL,
                    files_processed INTEGER DEFAULT 0,
                    pages_extracted INTEGER DEFAULT 0,
                    pages_ocr INTEGER DEFAULT 0,
                    pages_failed INTEGER DEFAULT 0, error_summary TEXT);
                CREATE TABLE IF NOT EXISTS job_history (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL, -- pending, running, completed, failed, cancelled
                    progress REAL DEFAULT 0.0,
                    current_step TEXT,
                    elapsed_seconds REAL DEFAULT 0.0,
                    estimated_total_seconds REAL,
                    error TEXT,
                    extra TEXT, -- Store as JSON string
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS provider_profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    base_url TEXT NOT NULL,
                    model TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            # Migración ligera: columnas OCR en pages (si faltan en BD existente)
            try:
                cols = [r[1] for r in self.conn.execute("PRAGMA table_info(pages)")]
                for col in ("ocr_engine", "ocr_language", "ocr_version"):
                    if col not in cols:
                        self.conn.execute(f"ALTER TABLE pages ADD COLUMN {col} TEXT")
            except Exception as e:
                logger.warning(f"Error migrando columnas OCR: {e}")

            # Migración: columna authorized en provider_profiles
            try:
                cols = [r[1] for r in self.conn.execute("PRAGMA table_info(provider_profiles)")]
                if "authorized" not in cols:
                    self.conn.execute("ALTER TABLE provider_profiles ADD COLUMN authorized INTEGER DEFAULT 0")
            except Exception as e:
                logger.warning(f"Error migrando columna authorized: {e}")
            # Crear índice FTS5 (tabla independiente, sin content=)
            # Solo crear si no existe; no borrar datos existentes
            try:
                self.conn.execute("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(
                        text,
                        document_id,
                        page_number,
                        tokenize='unicode61 remove_diacritics 2'
                    )
                """)
            except Exception as e:
                logger.warning(f"Error creando FTS5: {e}")
            self.conn.commit()
    @contextmanager
    def unit_of_work(self, db_path=None):
        """
        F2-01: Unidad de trabajo con conexión independiente.
        
        No modifica self.conn. Entrega la conexión vía yield.
        F2-04: busy_timeout=30.0, pragmas por conexión.
        """
        path = Path(db_path) if db_path is not None else self.db_path
        conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30.0)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        try:
            with conn:
                yield conn
        finally:
            conn.close()
    def document_exists(self, document_id, conn=None):
        c = conn if conn is not None else self.conn 
        with self._lock:
            cur = c.execute("SELECT 1 FROM documents WHERE document_id=?", (document_id,))
            return cur.fetchone() is not None
    def insert_document(self, document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            c.execute("""INSERT OR REPLACE INTO documents 
                (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, status, last_processed_at)
                VALUES (?,?,?,?,?,?,?, 'indexed', datetime('now'))""",
                (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count))
    def update_document_status(self, document_id, status, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            c.execute("UPDATE documents SET status=?, last_processed_at=datetime('now') WHERE document_id=?", (status, document_id))
    def get_document(self, document_id, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            cur = c.execute("SELECT * FROM documents WHERE document_id=?", (document_id,))
            row = cur.fetchone()
            if row is None: return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))
    def insert_page(self, page_id, document_id, page_number, text, extraction_method, quality_status, error_message,
                    ocr_engine=None, ocr_language=None, ocr_version=None, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            # Usar SAVEPOINT para transacciones anidadas
            c.execute("SAVEPOINT insert_page")
            try:
                c.execute("""INSERT OR REPLACE INTO pages 
                    (page_id, document_id, page_number, text, extraction_method, quality_status, error_message,
                     ocr_engine, ocr_language, ocr_version)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (page_id, document_id, page_number, text, extraction_method, quality_status, error_message,
                     ocr_engine, ocr_language, ocr_version))
                # Sincronizar FTS5 (tabla independiente)
                if text and len(text.strip()) > 0:
                    c.execute(
                        "INSERT INTO pages_fts(text, document_id, page_number) VALUES (?,?,?)",
                        (text, document_id, page_number)
                    )
                c.execute("RELEASE SAVEPOINT insert_page")
            except Exception as e:
                c.execute("ROLLBACK TO SAVEPOINT insert_page")
                logger.warning(f"Error sincronizando FTS5: {e}")
                raise
    def delete_document_pages(self, document_id, conn=None):
        c = conn if conn is not None else self.conn
        """Elimina las páginas de un documento (y su entrada FTS) antes de reextraer.

        No borra el registro de documento: solo su texto derivado.
        """
        with self._lock:
            c.execute("SAVEPOINT delete_pages")
            try:
                c.execute(
                    "DELETE FROM pages_fts WHERE document_id=?", (document_id,))
                c.execute(
                    "DELETE FROM pages WHERE document_id=?", (document_id,))
                c.execute("RELEASE SAVEPOINT delete_pages")
            except Exception as e:
                c.execute("ROLLBACK TO SAVEPOINT delete_pages")
                logger.error(f"Error limpiando páginas de {document_id}: {e}")
                raise

    def get_pages_by_document(self, document_id, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            cur = c.execute("SELECT * FROM pages WHERE document_id=? ORDER BY page_number", (document_id,))
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_pending_ocr_pages(self, limit=None, conn=None):
        c = conn if conn is not None else self.conn
        """Páginas sin texto digital útil, pendientes de OCR."""
        with self._lock:
            sql = """SELECT p.page_id, p.document_id, p.page_number, p.quality_status,
                            d.relative_path
                         FROM pages p
                         JOIN documents d ON d.document_id = p.document_id
                         WHERE p.quality_status IN ('empty','ocr_required')
                            OR (p.quality_status = 'suspicious'
                                AND (p.extraction_method IS NULL OR p.extraction_method != 'ocr'))
                         ORDER BY d.relative_path, p.page_number"""
            if limit:
                sql += f" LIMIT {int(limit)}"
            cur = c.execute(sql)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def update_page_ocr(self, page_id, text, extraction_method, quality_status,
                        error_message=None, ocr_engine=None, ocr_language=None, ocr_version=None, conn=None):
        c = conn if conn is not None else self.conn
        """Actualiza una página con el resultado del OCR y sincroniza FTS5."""
        with self._lock:
            c.execute("SAVEPOINT update_ocr")
            try:
                c.execute("""UPDATE pages
                    SET text=?, extraction_method=?, quality_status=?, error_message=?,
                        ocr_engine=?, ocr_language=?, ocr_version=?
                    WHERE page_id=?""",
                    (text, extraction_method, quality_status, error_message,
                     ocr_engine, ocr_language, ocr_version, page_id))
                # Sincronizar FTS5: eliminar entrada previa e insertar la nueva
                row = c.execute(
                    "SELECT document_id, page_number FROM pages WHERE page_id=?",
                    (page_id,)).fetchone()
                if row:
                    c.execute(
                        "DELETE FROM pages_fts WHERE document_id=? AND page_number=?",
                        (row[0], row[1]))
                    if text and text.strip():
                        c.execute(
                            "INSERT INTO pages_fts(text, document_id, page_number) VALUES (?,?,?)",
                            (text, row[0], row[1]))
                c.execute("RELEASE SAVEPOINT update_ocr")
            except Exception as e:
                c.execute("ROLLBACK TO SAVEPOINT update_ocr")
                logger.warning(f"Error sincronizando FTS5 en OCR: {e}")
                raise

    def set_meta(self, key, value, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            c.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?,?)", (key, value))

    def get_meta(self, key, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return row[0] if row else None
    def search_fts(self, query, limit=50, conn=None):
        c = conn if conn is not None else self.conn
        """Búsqueda full-text usando FTS5."""
        with self._lock:
            try:
                # FTS5 MATCH: soporta comillas, operadores AND/OR, prefijos con *
                if ' ' in query and not query.startswith('"'):
                    fts_query = f'"{query}"'
                else:
                    fts_query = query
                
                sql = """
                    SELECT document_id, page_number, text
                    FROM pages_fts
                    WHERE pages_fts MATCH ?
                    LIMIT ?
                """
                cur = c.execute(sql, (fts_query, limit))
                cols = [d[0] for d in cur.description]
                results = []
                for row in cur.fetchall():
                    d = dict(zip(cols, row))
                    # Obtener metadatos adicionales de pages
                    meta = c.execute(
                        "SELECT extraction_method, quality_status FROM pages WHERE document_id=? AND page_number=?",
                        (d['document_id'], d['page_number'])
                    ).fetchone()
                    if meta:
                        d['extraction_method'] = meta[0]
                        d['quality_status'] = meta[1]
                    results.append(d)
                return results
            except Exception as e:
                logger.warning(f"Error FTS5, usando LIKE: {e}")
                pattern = f"%{query}%"
                cur = c.execute(
                    "SELECT document_id, page_number, text, extraction_method, quality_status FROM pages WHERE text LIKE ? LIMIT ?",
                    (pattern, limit)
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
    def log_processing_run(self, run_type, files_processed, pages_extracted, pages_ocr=0, pages_failed=0, error_summary=None, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            run_id = str(c.execute("""INSERT INTO processing_runs (run_type, files_processed, pages_extracted, pages_ocr, pages_failed, error_summary) 
                VALUES (?,?,?,?,?,?)""", (run_type, files_processed, pages_extracted, pages_ocr, pages_failed, error_summary)).lastrowid)
            self.conn.commit()
            logger.info(f"Lote: run_id={run_type}, files={files_processed}, pages={pages_extracted}")
            return run_id
    def log_job_status(self, job_id: str, status: str, progress: float = 0.0, current_step: str = "", elapsed_seconds: float = 0.0, estimated_total_seconds: float = None, error: str = None, extra: dict = None, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        """Registrar o actualizar estado de un job en job_history."""
        import json
        extra_json = json.dumps(extra) if extra else None
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO job_history (job_id, status, progress, current_step, elapsed_seconds, estimated_total_seconds, error, extra, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                    ON CONFLICT(job_id) DO UPDATE SET
                        status=excluded.status,
                        progress=excluded.progress,
                        current_step=excluded.current_step,
                        elapsed_seconds=excluded.elapsed_seconds,
                        estimated_total_seconds=excluded.estimated_total_seconds,
                        error=excluded.error,
                        extra=excluded.extra,
                        updated_at=datetime('now')
                """, (job_id, status, progress, current_step, elapsed_seconds, estimated_total_seconds, error, extra_json))
                self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error registrando job_status {job_id}: {e}")
                return False

    def save_job_state(self, job_state: 'JobState', conn=None) -> bool:
        c = conn if conn is not None else self.conn
        """Guardar estado de job usando el DTO JobState."""
        import json
        extra_json = json.dumps(job_state.extra) if job_state.extra else None
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO job_history (job_id, status, progress, current_step, elapsed_seconds, estimated_total_seconds, error, extra, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                    ON CONFLICT(job_id) DO UPDATE SET
                        status=excluded.status,
                        progress=excluded.progress,
                        current_step=excluded.current_step,
                        elapsed_seconds=excluded.elapsed_seconds,
                        estimated_total_seconds=excluded.estimated_total_seconds,
                        error=excluded.error,
                        extra=excluded.extra,
                        updated_at=datetime('now')
                """, (job_state.job_id, job_state.status, job_state.progress, job_state.current_step,
                      job_state.elapsed_seconds, job_state.estimated_total_seconds, job_state.error, extra_json))
                self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error guardando job_state {job_state.job_id}: {e}")
                return False

    def get_job_state(self, job_id: str, conn=None) -> Optional['JobState']:
        c = conn if conn is not None else self.conn
        """Obtener estado de job desde la base de datos."""
        with self._lock:
            try:
                row = c.execute(
                    "SELECT job_id, status, progress, current_step, elapsed_seconds, estimated_total_seconds, error, extra FROM job_history WHERE job_id=?",
                    (job_id,)).fetchone()
                if row is None:
                    return None
                import json
                extra = json.loads(row[7]) if row[7] else {}
                return JobState(
                    job_id=row[0],
                    status=row[1],
                    progress=row[2],
                    current_step=row[3],
                    elapsed_seconds=row[4],
                    estimated_total_seconds=row[5],
                    error=row[6],
                    extra=extra
                )
            except Exception as e:
                logger.warning(f"Error obteniendo job_state {job_id}: {e}")
                return None
    # --- Settings Management ---
    def get_setting(self, key: str, conn=None) -> Optional[str]:
        c = conn if conn is not None else self.conn
        """Obtener un valor de configuración."""
        with self._lock:
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row[0] if row else None

    def set_setting(self, key: str, value: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        """Establecer un valor de configuración."""
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, datetime('now'))
                    ON CONFLICT(key) DO UPDATE SET
                        value=excluded.value,
                        updated_at=datetime('now')
                """, (key, value))
                self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error setting setting {key}: {e}")
                return False

    # --- Provider Profiles Management ---
    def get_all_providers(self, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        """Obtener todos los perfiles de proveedores."""
        with self._lock:
            cur = c.execute("SELECT id, name, base_url, model, created_at, updated_at, authorized FROM provider_profiles")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_provider(self, provider_id: str, conn=None) -> Optional[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        """Obtener un proveedor por ID."""
        with self._lock:
            cur = c.execute("SELECT id, name, base_url, model, created_at, updated_at, authorized FROM provider_profiles WHERE id=?", (provider_id,))
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))

    def save_provider(self, provider_id: str, name: str, base_url: str, model: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        """Guardar o actualizar un proveedor."""
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO provider_profiles (id, name, base_url, model, updated_at)
                    VALUES (?, ?, ?, ?, datetime('now'))
                    ON CONFLICT(id) DO UPDATE SET
                        name=excluded.name,
                        base_url=excluded.base_url,
                        model=excluded.model,
                        updated_at=datetime('now')
                """, (provider_id, name, base_url, model))
                self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error saving provider {provider_id}: {e}")
                return False

    def delete_provider(self, provider_id: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        """Eliminar un proveedor."""
        with self._lock:
            try:
                c.execute("DELETE FROM provider_profiles WHERE id=?", (provider_id,))
                self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error deleting provider {provider_id}: {e}")
                return False

    def commit(self, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            if self.conn: self.conn.commit()

    def rebuild_fts_index(self, conn=None):
        c = conn if conn is not None else self.conn
        """Reconstruir índice FTS5 desde datos existentes en pages."""
        with self._lock:
            try:
                # Limpiar índice actual
                c.execute("DELETE FROM pages_fts")
                # Insertar todas las páginas con texto útil
                c.execute("""
                    INSERT INTO pages_fts(text, document_id, page_number)
                    SELECT text, document_id, page_number 
                    FROM pages 
                    WHERE text IS NOT NULL AND LENGTH(text) > 0
                """)
                self.conn.commit()
                count = c.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
                logger.info(f"Índice FTS5 reconstruido: {count} documentos")
                return count
            except Exception as e:
                logger.error(f"Error reconstruyendo FTS5: {e}")
                return 0

    def close(self, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            if self.conn: c.close()