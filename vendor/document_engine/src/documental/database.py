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
            
            # Asegurar tablas de historial existen (migración ligera)
            if create_if_missing:
                self._ensure_historial_tables()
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

    def _ensure_historial_tables(self):
        """Asegurar que las tablas de historial existan (migración ligera)."""
        with self._lock:
            # conversation_sessions
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_sessions (
                    session_id        TEXT PRIMARY KEY,
                    title             TEXT NOT NULL DEFAULT 'Nueva conversaci\u00f3n',
                    created_at        TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at        TEXT NOT NULL DEFAULT (datetime('now')),
                    message_count     INTEGER DEFAULT 0,
                    provider_mode     TEXT NOT NULL DEFAULT 'mock',
                    is_archived       INTEGER DEFAULT 0,
                    deleted_at        TEXT
                );
            """)

            # conversation_chats: chats dentro de sesiones (o independientes)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_chats (
                    chat_id        TEXT PRIMARY KEY,
                    session_id     TEXT REFERENCES conversation_sessions(session_id) ON DELETE CASCADE,
                    title          TEXT NOT NULL DEFAULT 'Nuevo chat',
                    provider_mode  TEXT NOT NULL DEFAULT 'mock',
                    is_archived    INTEGER DEFAULT 0,
                    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # conversation_messages: mensajes (pregunta/respuesta) por chat
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_messages (
                    message_id        TEXT PRIMARY KEY,
                    chat_id           TEXT NOT NULL REFERENCES conversation_chats(chat_id) ON DELETE CASCADE,
                    session_id        TEXT REFERENCES conversation_sessions(session_id) ON DELETE SET NULL,
                    role              TEXT NOT NULL,
                    content           TEXT NOT NULL,
                    evidence_json     TEXT,
                    citations_json    TEXT,
                    provider_mode     TEXT NOT NULL,
                    warnings_json     TEXT,
                    tokens_used       INTEGER,
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # search_history
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS search_history (
                    search_id         TEXT PRIMARY KEY,
                    query             TEXT NOT NULL,
                    search_type       TEXT,               -- 'quick'|'filtered'|'advanced'
                    filters_json      TEXT,
                    results_count     INTEGER DEFAULT 0,
                    provider_mode     TEXT NOT NULL DEFAULT 'mock',
                    warnings_json     TEXT,               -- JSON array de warnings
                    errors_json       TEXT,               -- JSON array de errores
                    clicked_doc_id    TEXT,
                    index_state       TEXT,               -- Versión/estado del índice usado
                    doc_ids_json      TEXT,               -- JSON array de document_ids encontrados
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # operation_history
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS operation_history (
                    operation_id      TEXT PRIMARY KEY,
                    operation_type    TEXT NOT NULL,
                    display_name      TEXT NOT NULL,
                    started_at        TEXT NOT NULL,
                    finished_at       TEXT,
                    duration_seconds  REAL,
                    status            TEXT NOT NULL,
                    result_summary    TEXT,
                    items_processed   INTEGER DEFAULT 0,
                    ocr_pages         INTEGER DEFAULT 0,
                    warnings_json     TEXT,
                    errors_json       TEXT,
                    error_code        TEXT,
                    triggered_by      TEXT DEFAULT 'user',
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # evidence_citations
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS evidence_citations (
                    evidence_id       TEXT PRIMARY KEY,
                    message_id        TEXT NOT NULL REFERENCES conversation_messages(message_id) ON DELETE CASCADE,
                    doc_index         INTEGER NOT NULL,
                    page_number       INTEGER,
                    section_text      TEXT,
                    source_hash       TEXT NOT NULL,
                    is_historical     INTEGER DEFAULT 0,
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # Índices
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_sess_updated ON conversation_sessions(updated_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_msgs_chat ON conversation_messages(chat_id, created_at);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_chats_session ON conversation_chats(session_id);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_chats_updated ON conversation_chats(updated_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_search_created ON search_history(created_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_ops_finished ON operation_history(finished_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_ops_type ON operation_history(operation_type);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_evidence_msg ON evidence_citations(message_id);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_evidence_doc ON evidence_citations(doc_index, source_hash);")

            # Migración: conversation_messages session_id -> chat_id
            self._migrate_messages_to_chats()

            # Migración: search_history new columns
            self._migrate_search_history_columns()

            self.conn.commit()

    def _migrate_messages_to_chats(self):
        """Migrar conversation_messages de session_id a chat_id para BDs existentes."""
        import uuid
        with self._lock:
            try:
                # Verificar si ya existe la columna chat_id
                cols = [r[1] for r in self.conn.execute("PRAGMA table_info(conversation_messages)")]
                if "chat_id" in cols:
                    return  # Ya migrado
                
                logger.info("Migrando conversation_messages: session_id -> chat_id")
                
                # 1. Añadir columna chat_id
                self.conn.execute("ALTER TABLE conversation_messages ADD COLUMN chat_id TEXT")
                
                # 2. Para cada sesión existente, crear un chat y migrar sus mensajes
                sessions = self.conn.execute("SELECT session_id, title, provider_mode FROM conversation_sessions WHERE is_archived = 0").fetchall()
                for session_id, title, provider_mode in sessions:
                    chat_id = uuid.uuid4().hex
                    self.conn.execute("""
                        INSERT INTO conversation_chats (chat_id, session_id, title, provider_mode)
                        VALUES (?, ?, ?, ?)
                    """, (chat_id, session_id, title or "Chat migrado", provider_mode or "mock"))
                    
                    # Migrar mensajes de esta sesión al nuevo chat
                    self.conn.execute("""
                        UPDATE conversation_messages 
                        SET chat_id = ? 
                        WHERE session_id = ?
                    """, (chat_id, session_id))
                
                # 3. Manejar mensajes huérfanos (sin sesión válida) - crear chat independiente
                orphan_count = self.conn.execute("""
                    SELECT COUNT(*) FROM conversation_messages WHERE chat_id IS NULL
                """).fetchone()[0]
                if orphan_count > 0:
                    chat_id = uuid.uuid4().hex
                    self.conn.execute("""
                        INSERT INTO conversation_chats (chat_id, session_id, title, provider_mode)
                        VALUES (?, NULL, ?, 'mock')
                    """, (chat_id, "Chat migrado (huérfano)"))
                    self.conn.execute("""
                        UPDATE conversation_messages 
                        SET chat_id = ? 
                        WHERE chat_id IS NULL
                    """, (chat_id,))
                
                # 4. Verificar que todos tienen chat_id
                remaining_null = self.conn.execute("SELECT COUNT(*) FROM conversation_messages WHERE chat_id IS NULL").fetchone()[0]
                if remaining_null == 0:
                    logger.info(f"Migración completada: {orphan_count} mensajes huérfanos migrados")
                else:
                    logger.warning(f"Quedan {remaining_null} mensajes sin chat_id")
                
            except Exception as e:
                logger.warning(f"Error en migración session_id -> chat_id: {e}")

    def _migrate_search_history_columns(self):
        """Migrar search_history para añadir nuevas columnas en BDs existentes."""
        with self._lock:
            try:
                cols = [r[1] for r in self.conn.execute("PRAGMA table_info(search_history)")]
                new_columns = [
                    ("search_type", "TEXT"),
                    ("warnings_json", "TEXT"),
                    ("errors_json", "TEXT"),
                    ("index_state", "TEXT"),
                    ("doc_ids_json", "TEXT"),
                ]
                for col_name, col_type in new_columns:
                    if col_name not in cols:
                        logger.info(f"Migrando search_history: añadiendo columna {col_name}")
                        self.conn.execute(f"ALTER TABLE search_history ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                logger.warning(f"Error en migración search_history columns: {e}")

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

            # Proveedores por defecto
            try:
                cur = self.conn.execute("SELECT COUNT(*) FROM provider_profiles")
                if cur.fetchone()[0] == 0:
                    self.conn.execute("""
                        INSERT INTO provider_profiles (id, name, base_url, model, authorized)
                        VALUES ('mock', 'Mock Provider', 'http://localhost', 'mock-model', 1)
                    """)
                    self.conn.execute("""
                        INSERT INTO provider_profiles (id, name, base_url, model, authorized)
                        VALUES ('api', 'API Provider', 'https://api.example.com', 'gpt-4', 0)
                    """)
            except Exception as e:
                logger.warning(f"Error creando proveedores por defecto: {e}")

            # --- Tablas de Historial (Tech Cyan) ---
            # conversation_sessions: sesiones temáticas de chat
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_sessions (
                    session_id        TEXT PRIMARY KEY,
                    title             TEXT NOT NULL DEFAULT 'Nueva conversaci\u00f3n',
                    created_at        TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at        TEXT NOT NULL DEFAULT (datetime('now')),
                    message_count     INTEGER DEFAULT 0,
                    provider_mode     TEXT NOT NULL DEFAULT 'mock',
                    is_archived       INTEGER DEFAULT 0,
                    deleted_at        TEXT
                );
            """)

            # conversation_messages: mensajes (pregunta/respuesta) por chat
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_messages (
                    message_id        TEXT PRIMARY KEY,
                    chat_id           TEXT NOT NULL REFERENCES conversation_chats(chat_id) ON DELETE CASCADE,
                    session_id        TEXT REFERENCES conversation_sessions(session_id) ON DELETE SET NULL,
                    role              TEXT NOT NULL,
                    content           TEXT NOT NULL,
                    evidence_json     TEXT,
                    citations_json    TEXT,
                    provider_mode     TEXT NOT NULL,
                    warnings_json     TEXT,
                    tokens_used       INTEGER,
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # search_history: historial de búsquedas realizadas
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS search_history (
                    search_id         TEXT PRIMARY KEY,
                    query             TEXT NOT NULL,
                    search_type       TEXT,               -- 'quick'|'filtered'|'advanced'
                    filters_json      TEXT,
                    results_count     INTEGER DEFAULT 0,
                    provider_mode     TEXT NOT NULL DEFAULT 'mock',
                    warnings_json     TEXT,               -- JSON array de warnings
                    errors_json       TEXT,               -- JSON array de errores
                    clicked_doc_id    TEXT,
                    index_state       TEXT,               -- Versión/estado del índice usado
                    doc_ids_json      TEXT,               -- JSON array de document_ids encontrados
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # operation_history: historial unificado de operaciones documentales
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS operation_history (
                    operation_id      TEXT PRIMARY KEY,
                    operation_type    TEXT NOT NULL,
                    display_name      TEXT NOT NULL,
                    started_at        TEXT NOT NULL,
                    finished_at       TEXT,
                    duration_seconds  REAL,
                    status            TEXT NOT NULL,
                    result_summary    TEXT,
                    items_processed   INTEGER DEFAULT 0,
                    ocr_pages         INTEGER DEFAULT 0,
                    warnings_json     TEXT,
                    errors_json       TEXT,
                    error_code        TEXT,
                    triggered_by      TEXT DEFAULT 'user',
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # conversation_chats: chats dentro de sesiones (o independientes)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_chats (
                    chat_id        TEXT PRIMARY KEY,
                    session_id     TEXT REFERENCES conversation_sessions(session_id) ON DELETE CASCADE,
                    title          TEXT NOT NULL DEFAULT 'Nuevo chat',
                    provider_mode  TEXT NOT NULL DEFAULT 'mock',
                    is_archived    INTEGER DEFAULT 0,
                    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # evidence_citations: referencias ligeras a documentos para respuestas
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS evidence_citations (
                    evidence_id       TEXT PRIMARY KEY,
                    message_id        TEXT NOT NULL REFERENCES conversation_messages(message_id) ON DELETE CASCADE,
                    doc_index         INTEGER NOT NULL,
                    page_number       INTEGER,
                    section_text      TEXT,
                    source_hash       TEXT NOT NULL,
                    is_historical     INTEGER DEFAULT 0,
                    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
                );
            """)

            # Índices para consultas frecuentes en Historial
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_sess_updated ON conversation_sessions(updated_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_msgs_chat ON conversation_messages(chat_id, created_at);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_chats_session ON conversation_chats(session_id);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_chats_updated ON conversation_chats(updated_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_search_created ON search_history(created_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_ops_finished ON operation_history(finished_at DESC);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_ops_type ON operation_history(operation_type);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_evidence_msg ON evidence_citations(message_id);")
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_evidence_doc ON evidence_citations(doc_index, source_hash);")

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
                        document_id UNINDEXED,
                        page_number UNINDEXED,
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
                            OR (p.text IS NULL AND p.extraction_method IS NULL AND p.quality_status IS NULL)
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
        """Búsqueda full-text usando FTS5. Retorna documentos agrupados con metadata.

        Agrupa por documento (COUNT páginas coincidentes, GROUP_CONCAT páginas, snippet).
        Ordena por relevancia (bm25/rank).
        """
        with self._lock:
            try:
                # FTS5 MATCH: construir consulta escapando términos
                fts_query = self._build_fts_query(query)
                
                sql = """
                    WITH matched_pages AS (
                        SELECT f.document_id, f.page_number, f.text,
                               d.filename, d.relative_path, d.page_count as total_pages,
                               rank
                        FROM pages_fts f
                        JOIN documents d ON d.document_id = f.document_id
                        WHERE pages_fts MATCH ?
                    ),
                    grouped AS (
                        SELECT 
                            document_id,
                            filename,
                            relative_path,
                            total_pages,
                            COUNT(*) as matching_pages,
                            GROUP_CONCAT(page_number) as pages_list,
                            MAX(CASE WHEN text IS NOT NULL AND text != '' THEN text END) as snippet_text
                        FROM matched_pages
                        GROUP BY document_id, filename, relative_path, total_pages
                        ORDER BY MIN(rank)
                        LIMIT ?
                    )
                    SELECT document_id, filename, relative_path, total_pages,
                           matching_pages, pages_list, snippet_text
                    FROM grouped
                """
                cur = c.execute(sql, (fts_query, limit))
                cols = [d[0] for d in cur.description]
                results = []
                for row in cur.fetchall():
                    d = dict(zip(cols, row))
                    # Parsear lista de páginas
                    pages_list = []
                    if d.get('pages_list'):
                        for pg in d['pages_list'].split(','):
                            pages_list.append({'page_number': int(pg)})
                    d['pages'] = pages_list
                    d['matching_pages'] = d.pop('matching_pages')
                    d['total_pages'] = d.pop('total_pages')
                    # Snippet: primer texto no vacío (máx 200 chars)
                    snippet = d.pop('snippet_text', '')
                    d['snippet'] = snippet[:200] if snippet else ''
                    results.append(d)
                return results
            except Exception as e:
                logger.warning(f"Error FTS5, usando LIKE: {e}")
                pattern = f"%{query}%"
                cur = c.execute(
                    """SELECT DISTINCT p.document_id, p.page_number, p.text, p.extraction_method, p.quality_status,
                              d.filename, d.relative_path, d.page_count
                       FROM pages p JOIN documents d ON d.document_id = p.document_id
                       WHERE p.text LIKE ? LIMIT ?""",
                    (f"%{query}%", limit)
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def _build_fts_query(self, query: str) -> str:
        """Construye consulta FTS5 escapando términos correctamente.
        
        - Prefijos (term*) -> sin comillas para búsqueda por prefijo
        - Frases entre comillas -> preservar como frase exacta
        - Términos regulares -> entre comillas para coincidencia exacta
        - Escapa comillas internas duplicándolas
        """
        import re
        
        # Primero, extraer frases entre comillas
        quoted_phrases = re.findall(r'"([^"]*)"', query)
        remaining_query = re.sub(r'"[^"]*"', ' ', query)
        
        # Extraer términos del resto
        terms = re.findall(r'[\wáéíóúüñÁÉÍÓÚÜÑ\*]+', remaining_query, re.UNICODE)
        
        parts = []
        
        # Agregar frases entre comillas (escapar comillas internas)
        for phrase in quoted_phrases:
            escaped = phrase.replace('"', '""')
            parts.append(f'"{escaped}"')
        
        # Agregar términos
        for term in terms:
            if term.endswith('*'):
                # Prefijo: no envolver en comillas
                parts.append(term)
            else:
                # Término regular: envolver en comillas para coincidencia exacta
                escaped = term.replace('"', '""')
                parts.append(f'"{escaped}"')
        
        if not parts:
            return '""'
        
        return ' '.join(parts)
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
        """Reconstruir índice FTS5 desde datos existentes en pages.
        
        Recrea la tabla virtual con el nuevo schema (UNINDEXED para document_id, page_number).
        """
        with self._lock:
            try:
                # Recrear tabla virtual con nuevo schema (UNINDEXED)
                c.execute("DROP TABLE IF EXISTS pages_fts")
                c.execute("""
                    CREATE VIRTUAL TABLE pages_fts USING fts5(
                        text,
                        document_id UNINDEXED,
                        page_number UNINDEXED,
                        tokenize='unicode61 remove_diacritics 2'
                    )
                """)
                # Insertar todas las páginas con texto útil
                c.execute("""
                    INSERT INTO pages_fts(text, document_id, page_number)
                    SELECT text, document_id, page_number 
                    FROM pages 
                    WHERE text IS NOT NULL AND LENGTH(text) > 0
                """)
                self.conn.commit()
                count = c.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
                # Contar documentos únicos indexados
                doc_count = c.execute("SELECT COUNT(DISTINCT document_id) FROM pages_fts").fetchone()[0]
                logger.info(f"Índice FTS5 reconstruido: {doc_count} documentos, {count} páginas")
                return count
            except Exception as e:
                logger.error(f"Error reconstruyendo FTS5: {e}")
                return 0

    # --- Conversation Sessions ---
    def create_conversation_session(self, session_id: str, title: str, provider_mode: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO conversation_sessions (session_id, title, provider_mode)
                    VALUES (?, ?, ?)
                """, (session_id, title, provider_mode))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error creando sesión conversación: {e}")
                return False

    def get_conversation_sessions(self, include_archived: bool = False, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                if include_archived:
                    sql = "SELECT * FROM conversation_sessions ORDER BY updated_at DESC"
                    params = ()
                else:
                    sql = "SELECT * FROM conversation_sessions WHERE is_archived = 0 ORDER BY updated_at DESC"
                    params = ()
                cur = c.execute(sql, params)
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error listando sesiones conversación: {e}")
                return []

    def get_conversation_session(self, session_id: str, conn=None) -> Optional[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("SELECT * FROM conversation_sessions WHERE session_id=?", (session_id,))
                row = cur.fetchone()
                if row is None:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
            except Exception as e:
                logger.warning(f"Error obteniendo sesión {session_id}: {e}")
                return None

    def update_conversation_session(self, session_id: str, conn=None, **fields) -> bool:
        if not fields:
            return True
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                set_clause = ", ".join(f"{k}=?" for k in fields.keys())
                values = list(fields.values()) + [session_id]
                c.execute(f"UPDATE conversation_sessions SET {set_clause}, updated_at=datetime('now') WHERE session_id=?", values)
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error actualizando sesión {session_id}: {e}")
                return False

    def delete_conversation_session(self, session_id: str, hard: bool = False, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                if hard:
                    c.execute("DELETE FROM conversation_sessions WHERE session_id=?", (session_id,))
                else:
                    c.execute("UPDATE conversation_sessions SET is_archived=1, deleted_at=datetime('now'), updated_at=datetime('now') WHERE session_id=?", (session_id,))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error eliminando sesión {session_id}: {e}")
                return False

    # Conversation Messages (legacy API - uses session_id)
    def add_conversation_message(self, message_id: str, session_id: str, role: str, content: str,
                                  evidence_json: Optional[str], citations_json: Optional[str],
                                  provider_mode: str, warnings_json: Optional[str],
                                  tokens_used: Optional[int], conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                # Buscar o crear chat para esta sesión
                cur = c.execute("SELECT chat_id FROM conversation_chats WHERE session_id=? AND is_archived=0 ORDER BY created_at LIMIT 1", (session_id,))
                row = cur.fetchone()
                if row:
                    chat_id = row[0]
                else:
                    # Crear chat por defecto para la sesión
                    import uuid
                    chat_id = uuid.uuid4().hex
                    c.execute("""
                        INSERT INTO conversation_chats (chat_id, session_id, title, provider_mode)
                        VALUES (?, ?, ?, ?)
                    """, (chat_id, session_id, "Chat principal", "mock"))
                
                c.execute("""
                    INSERT INTO conversation_messages
                    (message_id, chat_id, session_id, role, content, evidence_json, citations_json,
                     provider_mode, warnings_json, tokens_used)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (message_id, chat_id, session_id, role, content, evidence_json, citations_json,
                      provider_mode, warnings_json, tokens_used))
                # Actualizar contador y updated_at en la sesión
                c.execute("""
                    UPDATE conversation_sessions
                    SET message_count = message_count + 1, updated_at = datetime('now')
                    WHERE session_id = ?
                """, (session_id,))
                # Actualizar updated_at en el chat
                c.execute("UPDATE conversation_chats SET updated_at=datetime('now') WHERE chat_id=?", (chat_id,))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error añadiendo mensaje a sesión {session_id}: {e}")
                return False

    def get_conversation_messages(self, session_id: str, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("""
                    SELECT cm.* FROM conversation_messages cm
                    JOIN conversation_chats cc ON cm.chat_id = cc.chat_id
                    WHERE cc.session_id = ?
                    ORDER BY cm.created_at ASC
                """, (session_id,))
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo mensajes sesión {session_id}: {e}")
                return []

    # Conversation Chats
    def create_chat(self, chat_id: str, session_id: Optional[str], title: str, provider_mode: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO conversation_chats (chat_id, session_id, title, provider_mode)
                    VALUES (?, ?, ?, ?)
                """, (chat_id, session_id, title, provider_mode))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error creando chat: {e}")
                return False

    def get_chat(self, chat_id: str, conn=None) -> Optional[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("SELECT * FROM conversation_chats WHERE chat_id=?", (chat_id,))
                row = cur.fetchone()
                if row is None:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
            except Exception as e:
                logger.warning(f"Error obteniendo chat {chat_id}: {e}")
                return None

    def update_chat(self, chat_id: str, conn=None, **fields) -> bool:
        if not fields:
            return True
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                set_clause = ", ".join(f"{k}=?" for k in fields.keys())
                values = list(fields.values()) + [chat_id]
                c.execute(f"UPDATE conversation_chats SET {set_clause}, updated_at=datetime('now') WHERE chat_id=?", values)
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error actualizando chat {chat_id}: {e}")
                return False

    def delete_chat(self, chat_id: str, hard: bool = False, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                if hard:
                    c.execute("DELETE FROM conversation_chats WHERE chat_id=?", (chat_id,))
                else:
                    c.execute("UPDATE conversation_chats SET is_archived=1, updated_at=datetime('now') WHERE chat_id=?", (chat_id,))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error eliminando chat {chat_id}: {e}")
                return False

    def list_chats(self, session_id: Optional[str] = None, include_archived: bool = False, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                if session_id is not None:
                    if include_archived:
                        sql = "SELECT * FROM conversation_chats WHERE session_id=? ORDER BY updated_at DESC"
                        params = (session_id,)
                    else:
                        sql = "SELECT * FROM conversation_chats WHERE session_id=? AND is_archived=0 ORDER BY updated_at DESC"
                        params = (session_id,)
                else:
                    if include_archived:
                        sql = "SELECT * FROM conversation_chats WHERE session_id IS NULL ORDER BY updated_at DESC"
                        params = ()
                    else:
                        sql = "SELECT * FROM conversation_chats WHERE session_id IS NULL AND is_archived=0 ORDER BY updated_at DESC"
                        params = ()
                cur = c.execute(sql, params)
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error listando chats: {e}")
                return []

    def get_conversation_messages_by_chat(self, chat_id: str, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("""
                    SELECT * FROM conversation_messages
                    WHERE chat_id = ?
                    ORDER BY created_at ASC
                """, (chat_id,))
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo mensajes chat {chat_id}: {e}")
                return []

    def add_conversation_message_by_chat(self, message_id: str, chat_id: str, role: str, content: str,
                                          evidence_json: Optional[str], citations_json: Optional[str],
                                          provider_mode: str, warnings_json: Optional[str],
                                          tokens_used: Optional[int], conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                # Obtener session_id del chat
                cur = c.execute("SELECT session_id FROM conversation_chats WHERE chat_id=?", (chat_id,))
                row = cur.fetchone()
                session_id = row[0] if row else None
                
                c.execute("""
                    INSERT INTO conversation_messages
                    (message_id, chat_id, session_id, role, content, evidence_json, citations_json,
                     provider_mode, warnings_json, tokens_used)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (message_id, chat_id, session_id, role, content, evidence_json, citations_json,
                      provider_mode, warnings_json, tokens_used))
                # Actualizar updated_at en el chat
                c.execute("UPDATE conversation_chats SET updated_at=datetime('now') WHERE chat_id=?", (chat_id,))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error añadiendo mensaje a chat {chat_id}: {e}")
                return False

    # Evidence Citations
    def add_evidence_citation(self, evidence_id: str, message_id: str, doc_index: int, 
                               page_number: int, section_text: str, source_hash: str, 
                               is_historical: int, conn=None) -> str:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO evidence_citations 
                    (evidence_id, message_id, doc_index, page_number, section_text, source_hash, is_historical)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (evidence_id, message_id, doc_index, page_number, section_text, source_hash, is_historical))
                if conn is None:
                    self.conn.commit()
                return evidence_id
            except Exception as e:
                logger.warning(f"Error añadiendo evidencia: {e}")
                return None

    def get_evidence_citations_by_message(self, message_id: str, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("""
                    SELECT * FROM evidence_citations
                    WHERE message_id = ?
                    ORDER BY created_at ASC
                """, (message_id,))
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo evidencias por mensaje {message_id}: {e}")
                return []

    def get_evidence_citations_by_doc(self, doc_index: int, source_hash: str, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("""
                    SELECT * FROM evidence_citations
                    WHERE doc_index = ? AND source_hash = ?
                    ORDER BY created_at ASC
                """, (doc_index, source_hash))
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo evidencias por doc {doc_index}: {e}")
                return []

    def delete_evidence_citations_by_message(self, message_id: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("DELETE FROM evidence_citations WHERE message_id=?", (message_id,))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error eliminando evidencias por mensaje {message_id}: {e}")
                return False

    def mark_citations_historical(self, doc_index: int, old_source_hash: str, conn=None) -> int:
        """Marcar citas como históricas cuando el documento cambia."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("""
                    UPDATE evidence_citations 
                    SET is_historical=1 
                    WHERE doc_index=? AND source_hash=? AND is_historical=0
                """, (doc_index, old_source_hash))
                if conn is None:
                    self.conn.commit()
                return cur.rowcount
            except Exception as e:
                logger.warning(f"Error marcando citas históricas: {e}")
                return 0

    # Search History
    def add_search_history(self, search_id: str, query: str, filters_json: Optional[str],
                            results_count: int, provider_mode: str, clicked_doc_id: Optional[str],
                            search_type: Optional[str] = None, warnings_json: Optional[str] = None,
                            errors_json: Optional[str] = None, index_state: Optional[str] = None,
                            doc_ids_json: Optional[str] = None, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO search_history 
                    (search_id, query, search_type, filters_json, results_count, provider_mode, 
                     warnings_json, errors_json, clicked_doc_id, index_state, doc_ids_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (search_id, query, search_type, filters_json, results_count, provider_mode,
                      warnings_json, errors_json, clicked_doc_id, index_state, doc_ids_json))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error añadiendo búsqueda a historial: {e}")
                return False

    def get_search_history(self, limit: int = 50, offset: int = 0,
                            search_type: Optional[str] = None,
                            date_from: Optional[str] = None,
                            date_to: Optional[str] = None,
                            query_contains: Optional[str] = None,
                            conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                # Build dynamic query with optional filters
                where_clauses = []
                params = []
                
                if search_type:
                    where_clauses.append("search_type = ?")
                    params.append(search_type)
                if date_from:
                    where_clauses.append("date(datetime(created_at, 'localtime')) >= date(?)")
                    params.append(date_from)
                if date_to:
                    where_clauses.append("date(datetime(created_at, 'localtime')) <= date(?)")
                    params.append(date_to)
                if query_contains:
                    where_clauses.append("query LIKE ?")
                    params.append(f"%{query_contains}%")
                
                where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
                
                query = f"""
                    SELECT * FROM search_history
                    {where_sql}
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                """
                params.extend([limit, offset])
                
                cur = c.execute(query, params)
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo historial búsquedas: {e}")
                return []

    def delete_search_history(self, search_id: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("DELETE FROM search_history WHERE search_id=?", (search_id,))
                if conn is None:
                    self.conn.commit()
                return cur.rowcount > 0
            except Exception as e:
                logger.warning(f"Error eliminando búsqueda {search_id}: {e}")
                return False

    def clear_search_history(self, conn=None) -> int:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("DELETE FROM search_history")
                if conn is None:
                    self.conn.commit()
                return cur.rowcount
            except Exception as e:
                logger.warning(f"Error limpiando historial búsquedas: {e}")
                return 0

    def clear_conversation_sessions(self, conn=None) -> int:
        """Elimina todas las sesiones de conversación con claves foráneas activadas (CASCADE)."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                # Activar claves foráneas para esta conexión
                c.execute("PRAGMA foreign_keys = ON")
                # Contar sesiones antes de borrar
                cur = c.execute("SELECT COUNT(*) FROM conversation_sessions")
                count = cur.fetchone()[0]
                # Borrar sesiones (CASCADE elimina chats, mensajes, citas)
                c.execute("DELETE FROM conversation_sessions")
                # Por si quedaron filas huérfanas (session_id SET NULL en mensajes):
                c.execute("DELETE FROM conversation_chats")
                c.execute("DELETE FROM conversation_messages")
                c.execute("DELETE FROM evidence_citations")
                if conn is None:
                    self.conn.commit()
                logger.info(f"Limpieza completa: {count} sesiones eliminadas con cascada")
                return count
            except Exception as e:
                logger.warning(f"Error limpiando sesiones de conversación: {e}")
                return 0

    def get_index_state(self, conn=None) -> Optional[str]:
        """Obtiene el estado/versión actual del índice."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("SELECT value FROM meta WHERE key='index_state'")
                row = cur.fetchone()
                return row[0] if row else None
            except Exception as e:
                logger.warning(f"Error obteniendo index_state: {e}")
                return None

    # Operation History
    def add_operation_history(self, operation_id: str, operation_type: str, display_name: str,
                               started_at: str, status: str, conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("""
                    INSERT INTO operation_history (operation_id, operation_type, display_name, started_at, status)
                    VALUES (?, ?, ?, ?, ?)
                """, (operation_id, operation_type, display_name, started_at, status))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error añadiendo operación a historial: {e}")
                return False

    def finish_operation_history(self, operation_id: str, finished_at: str, duration_seconds: Optional[float],
                                  status: str, result_summary: str, items_processed: int, ocr_pages: int,
                                  warnings_json: Optional[str], errors_json: Optional[str],
                                  error_code: Optional[str], conn=None) -> bool:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("""
                    UPDATE operation_history
                    SET finished_at=?, duration_seconds=?, status=?, result_summary=?,
                        items_processed=?, ocr_pages=?, warnings_json=?, errors_json=?, error_code=?
                    WHERE operation_id=?
                """, (finished_at, duration_seconds, status, result_summary,
                      items_processed, ocr_pages, warnings_json, errors_json, error_code, operation_id))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error finalizando operación {operation_id}: {e}")
                return False

    def delete_operation_history(self, operation_id: str, conn=None) -> bool:
        """Eliminar un registro de operación del historial.

        Eliminación física: la tabla operation_history no tiene columnas de
        archivado, por lo que no se ofrece soft delete (requeriría migración).
        Retorna True solo si se eliminó una fila real.
        """
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("DELETE FROM operation_history WHERE operation_id=?", (operation_id,))
                if conn is None:
                    self.conn.commit()
                return cur.rowcount > 0
            except Exception as e:
                logger.warning(f"Error eliminando operación {operation_id}: {e}")
                return False

    def clear_operation_history(self, conn=None) -> int:
        """Eliminar todo el historial de operaciones. Retorna el número de filas eliminadas."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("DELETE FROM operation_history")
                if conn is None:
                    self.conn.commit()
                return cur.rowcount
            except Exception as e:
                logger.warning(f"Error limpiando historial de operaciones: {e}")
                return 0

    def get_operation_history(self, operation_type: Optional[str] = None, limit: int = 50, offset: int = 0, conn=None) -> List[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                if operation_type:
                    cur = c.execute("""
                        SELECT * FROM operation_history
                        WHERE operation_type = ?
                        ORDER BY finished_at DESC NULLS LAST, created_at DESC
                        LIMIT ? OFFSET ?
                    """, (operation_type, limit, offset))
                else:
                    cur = c.execute("""
                        SELECT * FROM operation_history
                        ORDER BY finished_at DESC NULLS LAST, created_at DESC
                        LIMIT ? OFFSET ?
                    """, (limit, offset))
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo historial operaciones: {e}")
                return []

    def get_operation_detail(self, operation_id: str, conn=None) -> Optional[Dict[str, Any]]:
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("SELECT * FROM operation_history WHERE operation_id=?", (operation_id,))
                row = cur.fetchone()
                if row is None:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
            except Exception as e:
                logger.warning(f"Error obteniendo operación {operation_id}: {e}")
                return None

    # Operation Status
    def set_operation_status(self, operation_id: str, status: str, conn=None) -> bool:
        """Actualizar el estado de una operación."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                c.execute("UPDATE operation_history SET status=? WHERE operation_id=?", (status, operation_id))
                if conn is None:
                    self.conn.commit()
                return True
            except Exception as e:
                logger.warning(f"Error actualizando status operación {operation_id}: {e}")
                return False

    def get_operation_status(self, operation_id: str, conn=None) -> Optional[str]:
        """Obtener el estado actual de una operación."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("SELECT status FROM operation_history WHERE operation_id=?", (operation_id,))
                row = cur.fetchone()
                return row[0] if row else None
            except Exception as e:
                logger.warning(f"Error obteniendo status operación {operation_id}: {e}")
                return None

    def get_orphan_operations(self, conn=None) -> List[Dict[str, Any]]:
        """Obtener operaciones huérfanas (RUNNING sin finished_at)."""
        c = conn if conn is not None else self.conn
        with self._lock:
            try:
                cur = c.execute("""
                    SELECT operation_id, operation_type, display_name, started_at, status
                    FROM operation_history
                    WHERE status='running' AND finished_at IS NULL
                """)
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception as e:
                logger.warning(f"Error obteniendo operaciones huérfanas: {e}")
                return []

    def close(self, conn=None):
        c = conn if conn is not None else self.conn
        with self._lock:
            if self.conn:
                c.close()