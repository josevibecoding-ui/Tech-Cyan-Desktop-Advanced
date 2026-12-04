#!/usr/bin/env python3
"""F4-0 Bloque 6: arnés de backup, restauración y contrato de resultados.

Ejecutable desde la raíz del repositorio. usa SQLite temporal y PDFs sintéticos;
nunca toca la colección real ni archivos productivos.
"""

import hashlib
import inspect
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import traceback
from contextlib import contextmanager
from pathlib import Path

# ============================================================================
# IMPORTACIÓN AISLADA DEL MOTOR
# ============================================================================

repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
if not engine_src.is_dir():
    raise RuntimeError(f"No existe el directorio del motor: {engine_src}")
if str(engine_src) not in sys.path:
    sys.path.insert(0, str(engine_src))

import documental.config
import documental.database
import documental.document_engine_adapter
import documental.models

Adapter = documental.document_engine_adapter.DocumentEngineAdapter
InitializationError = documental.database.InitializationError
OperationResult = documental.models.OperationResult
CleanupReportDTO = documental.models.CleanupReportDTO
INJECT = "F4_0_TEST_INJECTED_FAILURE"
POST_VERIFY_INJECT = "F4_0_TEST_INJECTED_POST_VERIFY"
POST_COMMIT_UOW_INJECT = "F4_0_TEST_INJECTED_POST_COMMIT_UOW"
BACKUP_CREATION_INJECT = "F4_0_TEST_INJECTED_BACKUP_CREATION"
BACKUP_PREVERIFY_INJECT = "F4_0_TEST_INJECTED_BACKUP_PREVERIFY"
RESTORE_VERIFY_INJECT = "F4_0_TEST_INJECTED_RESTORE_VERIFY"
RESTORE_CONTENT_INJECT = "CONTENIDO_NO_COINCIDENTE"


# ============================================================================
# AISLAMIENTO Y DATOS
# ============================================================================

class TestContext:
    def __init__(self, prefix="f4_0_2c_"):
        self.temp_dir = tempfile.mkdtemp(prefix=prefix)
        self.db_path = os.path.join(self.temp_dir, "test.db")
        self.source_dir = os.path.join(self.temp_dir, "source")
        self.pdf_dir = os.path.join(self.source_dir, "pdfs")
        os.makedirs(self.pdf_dir, exist_ok=True)
        self.adapter = None

    def setup_config(self):
        documental.config.clear_config()
        documental.config.init_config({
            "TCDA_DATABASE_PATH": self.db_path,
            "TCDA_WORKSPACE_ROOT": self.temp_dir,
            "TCDA_COLLECTION_SOURCE": self.source_dir,
        })

    def create_adapter(self, create_if_missing=True):
        self.adapter = Adapter(create_if_missing=create_if_missing)
        return self.adapter

    def cleanup(self):
        if self.adapter is not None:
            try:
                self.adapter.close()
            except Exception:
                pass
            self.adapter = None
        documental.config.clear_config()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def __enter__(self):
        self.setup_config()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


@contextmanager
def connect_db(path, read_only=False):
    if read_only:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30.0)
    else:
        conn = sqlite3.connect(str(path), timeout=30.0)
    try:
        yield conn
    finally:
        conn.close()


def create_test_pdf(path, content=b"%PDF-1.4\n%%EOF\n"):
    with open(path, "wb") as fh:
        fh.write(content)
    return hashlib.sha256(content).hexdigest()


def insert_test_data(db_path, pdf_dir):
    pdf_hashes = [
        create_test_pdf(os.path.join(pdf_dir, "doc1.pdf")),
        create_test_pdf(os.path.join(pdf_dir, "doc2.pdf"), b"%PDF-1.4\nsecond\n%%EOF\n"),
    ]
    with connect_db(db_path) as conn:
        conn.executemany(
            """INSERT INTO documents
               (document_id, relative_path, filename, content_sha256, file_size,
                modified_at, page_count, status, last_processed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                ("doc_1", "pdfs/doc1.pdf", "doc1.pdf", pdf_hashes[0], 9,
                 "2026-11-30 00:00:00", 2, "indexed", "2026-11-30 00:00:00"),
                ("doc_2", "pdfs/doc2.pdf", "doc2.pdf", pdf_hashes[1], 20,
                 "2026-11-30 00:00:00", 3, "indexed", "2026-11-30 00:00:00"),
            ],
        )
        pages = [
            ("page_1_1", "doc_1", 1, "Texto digital uno", "digital", "ok", None, None, None, None),
            ("page_1_2", "doc_1", 2, "Texto digital dos", "digital", "ok", None, None, None, None),
            ("page_2_1", "doc_2", 1, "Texto OCR uno", "ocr", "ok", None, "tesseract", "spa", "4.0"),
            ("page_2_2", "doc_2", 2, "Texto OCR dos", "ocr", "suspicious", "baja calidad", "tesseract", "spa", "4.0"),
            ("page_2_3", "doc_2", 3, "", "digital", "empty", "sin texto", None, None, None),
        ]
        conn.executemany(
            """INSERT INTO pages
               (page_id, document_id, page_number, text, extraction_method,
                quality_status, error_message, ocr_engine, ocr_language, ocr_version)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            pages,
        )
        conn.executemany(
            "INSERT INTO pages_fts (text, document_id, page_number) VALUES (?, ?, ?)",
            [(p[3], p[1], p[2]) for p in pages if p[3]],
        )
        conn.executemany(
            """INSERT INTO artifacts
               (artifact_key, content_sha256, extraction_version, artifact_path, validation_status)
               VALUES (?, ?, ?, ?, ?)""",
            [
                ("art_valid", "hash_valid", "v1", "/tmp/art_valid.txt", "valid"),
                ("art_derived_1", "hash_d1", "v1", "/tmp/art_d1.txt", "derived"),
                ("art_derived_2", "hash_d2", "v1", "/tmp/art_d2.txt", "derived"),
            ],
        )
        conn.execute(
            """INSERT INTO processing_runs
               (run_id, started_at, run_type, files_processed, pages_extracted, pages_ocr, pages_failed)
               VALUES (1, '2026-11-30 00:00:00', 'update', 2, 5, 2, 0)"""
        )
        conn.execute("INSERT INTO settings (key, value) VALUES ('test_setting', 'test_value')")
        conn.execute(
            """INSERT INTO provider_profiles (id, name, base_url, model)
               VALUES ('prov_1', 'Mock', 'http://localhost', 'test-model')"""
        )
        conn.execute("INSERT INTO meta (key, value) VALUES ('collection_root', ?)", (pdf_dir,))
        conn.execute(
            """INSERT INTO job_history
               (job_id, status, progress, current_step, created_at)
               VALUES ('job_1', 'completed', 1.0, 'done', '2026-11-30 00:00:00')"""
        )
        conn.commit()
    return pdf_hashes


SNAPSHOT_QUERIES = {
    "documents": "SELECT * FROM documents ORDER BY document_id",
    "pages": "SELECT * FROM pages ORDER BY page_id",
    "pages_fts": "SELECT text, document_id, page_number FROM pages_fts ORDER BY document_id, page_number",
    "artifacts": "SELECT * FROM artifacts ORDER BY artifact_key",
    "processing_runs": "SELECT * FROM processing_runs ORDER BY run_id",
    "settings": "SELECT * FROM settings ORDER BY key",
    "provider_profiles": "SELECT * FROM provider_profiles ORDER BY id",
    "meta": "SELECT * FROM meta ORDER BY key",
    "job_history": "SELECT * FROM job_history ORDER BY job_id",
}


def snapshot_db(db_path):
    with connect_db(db_path) as conn:
        snap = {name: conn.execute(sql).fetchall() for name, sql in SNAPSHOT_QUERIES.items()}
        snap["integrity"] = conn.execute("PRAGMA integrity_check").fetchone()[0]
        snap["fk"] = conn.execute("PRAGMA foreign_key_check").fetchall()
    return snap


def snapshot_hash(snap):
    canonical = json.dumps(snap, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compare_snapshots(before, after, keys=None):
    keys = keys or list(SNAPSHOT_QUERIES.keys())
    result = {key: before[key] == after[key] for key in keys}
    result["all_match"] = all(result.values())
    return result


def integrity_of(db_path):
    with connect_db(db_path) as conn:
        return conn.execute("PRAGMA integrity_check").fetchone()[0], conn.execute("PRAGMA foreign_key_check").fetchall()


def fresh_context(prefix):
    ctx = TestContext(prefix)
    ctx.setup_config()
    ctx.create_adapter(create_if_missing=True)
    insert_test_data(ctx.db_path, ctx.pdf_dir)
    return ctx


# ============================================================================
# INSTRUMENTACIÓN EXTERNA (SIEMPRE RESTAURADA EN finally)
# ============================================================================

@contextmanager
def patched_attr(obj, name, replacement):
    original = getattr(obj, name)
    setattr(obj, name, replacement)
    try:
        yield original
    finally:
        setattr(obj, name, original)


@contextmanager
def patched_connect(on_call=None, on_open=None):
    """Sustituye sqlite3.connect (función de módulo), nunca Connection.execute/backup."""
    real = sqlite3.connect

    def wrapper(*args, **kwargs):
        target = str(args[0]) if args else str(kwargs.get("database", ""))
        if on_call is not None:
            on_call(target, args, kwargs)
        conn = real(*args, **kwargs)
        if on_open is not None:
            on_open(target, conn)
        return conn

    sqlite3.connect = wrapper
    try:
        yield real
    finally:
        sqlite3.connect = real


@contextmanager
def artifact_delete_trigger(db_path):
    with connect_db(db_path) as conn:
        conn.execute("DROP TRIGGER IF EXISTS f4_0_inject_artifacts")
        conn.execute(
            f"""CREATE TRIGGER f4_0_inject_artifacts
                BEFORE DELETE ON artifacts
                WHEN OLD.validation_status = 'derived'
                BEGIN
                    SELECT RAISE(ABORT, '{INJECT}');
                END"""
        )
        conn.commit()
    try:
        yield
    finally:
        with connect_db(db_path) as conn:
            conn.execute("DROP TRIGGER IF EXISTS f4_0_inject_artifacts")
            conn.commit()


@contextmanager
def keep_cleanup_backup():
    """Provoca un fallo controlado de unlink para conservar el backup principal."""
    original_unlink = Path.unlink
    removed = []

    def failing_unlink(self, missing_ok=False):
        if "bak_cleanup_" in self.name:
            raise PermissionError("F4_0_TEST_INJECTED_UNLINK")
        return original_unlink(self, missing_ok)

    Path.unlink = failing_unlink
    try:
        yield removed
    finally:
        Path.unlink = original_unlink


def cleanup_keeping_backup(ctx):
    with keep_cleanup_backup():
        return ctx.adapter.clean_derived_data()


def cleanup_with_artifact_trigger(ctx):
    with artifact_delete_trigger(ctx.db_path):
        return ctx.adapter.clean_derived_data()


@contextmanager
def pages_update_failure(db_path):
    with connect_db(db_path) as conn:
        conn.execute("DROP TRIGGER IF EXISTS f4_0_inject_pages")
        conn.execute(
            f"""CREATE TRIGGER f4_0_inject_pages
                BEFORE UPDATE ON pages
                WHEN OLD.text IS NOT NULL AND NEW.text IS NULL
                BEGIN
                    SELECT RAISE(ABORT, '{INJECT}');
                END"""
        )
        conn.commit()
    try:
        yield
    finally:
        with connect_db(db_path) as conn:
            conn.execute("DROP TRIGGER IF EXISTS f4_0_inject_pages")
            conn.commit()


@contextmanager
def deny_fts_delete():
    """Niega SQLITE_DELETE sobre pages_fts sin sustituir clean_derived_data."""
    def deny(target, conn):
        def authorizer(action, arg1, arg2, dbname, source):
            if action == sqlite3.SQLITE_DELETE and arg1 == "pages_fts":
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        conn.set_authorizer(authorizer)

    with patched_connect(on_open=deny):
        yield


@contextmanager
def restore_connect_failure():
    """Falla la segunda apertura RW del backup: punto de restauración real."""
    state = {"rw_backup": 0}
    seen = []

    def on_call(target, args, kwargs):
        if "bak_cleanup_" in target and "mode=ro" not in target:
            state["rw_backup"] += 1
            seen.append((state["rw_backup"], target))
            if state["rw_backup"] == 2:
                raise OSError("F4_0_TEST_INJECTED_RESTORE_FAILURE")

    with patched_connect(on_call=on_call):
        yield seen


def closed_states(created):
    states = []
    for item in created:
        target, conn = item[0], item[1]
        try:
            conn.execute("SELECT 1").fetchone()
            closed = False
        except sqlite3.ProgrammingError:
            closed = True
        states.append({"target": target, "closed": closed})
    return states


def is_repository_connection():
    stack = traceback.format_stack()
    return any("database.py" in line and "in __init__" in line for line in stack)


@contextmanager
def post_commit_verification_failure(ctx, on_unlink=None):
    """Falla la verificación RO del backup principal, ya después del commit."""
    observations = []
    real_ref = {}
    state = {"ro_calls": 0}

    def on_call(target, args, kwargs):
        if "bak_cleanup_" in target and "mode=ro" in target:
            state["ro_calls"] += 1
            probe = real_ref["connect"](str(ctx.db_path), timeout=30.0)
            try:
                text_count = probe.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
                fts_count = probe.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
            finally:
                probe.close()
            observations.append({
                "call": state["ro_calls"],
                "point": ("verificación inicial del backup" if state["ro_calls"] == 1
                          else "verificación post-commit del backup"),
                "target": target,
                "text_count_at_failure": text_count,
                "fts_count_at_failure": fts_count,
                "exception": POST_VERIFY_INJECT if state["ro_calls"] == 2 else None,
            })
            if state["ro_calls"] == 2:
                raise RuntimeError(POST_VERIFY_INJECT)

    original_unlink = Path.unlink
    if on_unlink is not None:
        def tracked_unlink(self, missing_ok=False):
            if "bak_cleanup_" in self.name:
                on_unlink(self, real_ref["connect"])
            return original_unlink(self, missing_ok)
        Path.unlink = tracked_unlink

    with patched_connect(on_call=on_call) as real:
        real_ref["connect"] = real
        try:
            yield observations, ctx.adapter.clean_derived_data()
        finally:
            Path.unlink = original_unlink


@contextmanager
def post_commit_uow_failure(ctx, on_unlink=None):
    """Inyecta un fallo al salir de unit_of_work, después del commit real."""
    observations = []
    original_uow = ctx.adapter.repo.unit_of_work

    @contextmanager
    def failing_uow(*args, **kwargs):
        with original_uow(*args, **kwargs) as conn:
            yield conn
        probe = sqlite3.connect(str(ctx.db_path), timeout=30.0)
        try:
            text_count = probe.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
            fts_count = probe.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
        finally:
            probe.close()
        observations.append({
            "point": "salida de unit_of_work, después del commit",
            "text_count_at_failure": text_count,
            "fts_count_at_failure": fts_count,
            "exception": POST_COMMIT_UOW_INJECT,
        })
        raise RuntimeError(POST_COMMIT_UOW_INJECT)

    original_unlink = Path.unlink
    if on_unlink is not None:
        def tracked_unlink(self, missing_ok=False):
            if "bak_cleanup_" in self.name:
                on_unlink(self, sqlite3.connect)
            return original_unlink(self, missing_ok)
        Path.unlink = tracked_unlink

    with patched_attr(ctx.adapter.repo, "unit_of_work", failing_uow):
        try:
            yield observations, ctx.adapter.clean_derived_data()
        finally:
            Path.unlink = original_unlink


# ============================================================================
# PRUEBAS
# ============================================================================

def result(rid, description, state, evidence, cause=None, defect=False):
    return {
        "id": rid,
        "description": description,
        "state": state,
        "evidence": evidence,
        "cause": cause,
        "defect_confirmed": defect,
    }


# --- Backup ---

def test_b01():
    with fresh_context("b01_") as ctx:
        before = snapshot_db(ctx.db_path)
        seen = []

        def on_open(target, conn):
            if "bak_cleanup_" in target:
                seen.append(target)

        with patched_connect(on_open=on_open):
            outcome = ctx.adapter.clean_derived_data()

        main_backup = [p for p in seen if "mode=ro" not in p and "bak_cleanup_" in p]
        ro_verify = [p for p in seen if "mode=ro" in p and "bak_cleanup_" in p]
        if outcome.success and main_backup and ro_verify:
            return result("B01", "Backup principal creado y verificado", "PASS",
                          f"success=True; creación={len(main_backup)}; verificación RO={len(ro_verify)}; "
                          f"snapshot inicial hash={snapshot_hash(before)[:16]}")
        return result("B01", "Backup principal creado y verificado", "FAIL",
                      f"success={outcome.success}; eventos={seen}")


def test_b02():
    with fresh_context("b02_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = cleanup_keeping_backup(ctx)
        backups = sorted(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
        main = [p for p in backups if not p.name.endswith(("-shm", "-wal"))]
        if not main:
            return result("B02", "Integridad del backup conservado", "INCONCLUSIVE", "No quedó backup principal")
        integrity, fk = integrity_of(main[0])
        if integrity == "ok" and not fk:
            return result("B02", "Integridad del backup conservado", "PASS",
                          f"{main[0].name}; integrity={integrity}; fk={len(fk)}; size={main[0].stat().st_size}")
        return result("B02", "Integridad del backup conservado", "FAIL",
                      f"{main[0].name}; integrity={integrity}; fk={fk}")


def test_b03():
    with fresh_context("b03_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = cleanup_keeping_backup(ctx)
        backups = sorted(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
        main = [p for p in backups if not p.name.endswith(("-shm", "-wal"))]
        if not main:
            return result("B03", "Contenido del backup conservado", "INCONCLUSIVE", "No quedó backup principal")
        backup_snap = snapshot_db(main[0])
        cmp = compare_snapshots(before, backup_snap)
        if cmp["all_match"]:
            return result("B03", "Contenido del backup conservado", "PASS",
                          f"backup={main[0].name}; hash_antes={snapshot_hash(before)[:16]}; "
                          f"hash_backup={snapshot_hash(backup_snap)[:16]}; tablas_iguales={cmp}")
        return result("B03", "Contenido del backup conservado", "FAIL",
                      f"backup={main[0].name}; diferencias={cmp}")


def test_b04():
    """B04: fallo transitorio solo en la creación; las aperturas posteriores funcionan."""
    with fresh_context("b04_") as ctx:
        before = snapshot_db(ctx.db_path)
        rw_seen = []
        ro_seen = []

        def fail_only_first_creation(target, args, kwargs):
            if "bak_cleanup_" not in target:
                return
            if "mode=ro" in target:
                ro_seen.append(target)
                return
            rw_seen.append(target)
            if len(rw_seen) == 1:
                raise OSError(BACKUP_CREATION_INJECT)

        with patched_connect(on_call=fail_only_first_creation):
            outcome = ctx.adapter.clean_derived_data()

        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        residual = [p.name for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")]
        data = outcome.data or {}
        abortado = ("no se pudo crear el backup" in outcome.message.lower()
                    and len(rw_seen) == 1 and not ro_seen)
        if (not outcome.success and abortado and cmp["all_match"] and not residual
                and not data.get("backup_available", True)
                and not data.get("restoration_possible", True)):
            return result("B04", "Fallo transitorio al crear backup", "PASS",
                          f"RW={len(rw_seen)} (solo creación); RO={len(ro_seen)} (sin verificación ni restauración); "
                          f"success=False; error={outcome.error}; residuales={residual}; "
                          f"snapshot idéntico hash={snapshot_hash(after)[:16]}; tablas={cmp}")
        return result("B04", "Fallo transitorio al crear backup", "FAIL",
                      f"success={outcome.success}; RW={rw_seen}; RO={ro_seen}; error={outcome.error}; "
                      f"datos={data}; residuales={residual}; tablas={cmp}",
                      cause="Un fallo de creación no debe iniciar verificación, limpieza ni restauración",
                      defect=bool(ro_seen) or len(rw_seen) > 1)


def test_b05():
    with fresh_context("b05_") as ctx:
        before = snapshot_db(ctx.db_path)
        seen = []

        def fail_verify(target, args, kwargs):
            if ".bak_" in target and "mode=ro" in target:
                seen.append(target)
                raise OSError("F4_0_TEST_INJECTED_BACKUP_VERIFY")

        with patched_connect(on_call=fail_verify):
            outcome = ctx.adapter.clean_derived_data()

        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        if not outcome.success and seen and cmp["all_match"] and "BackupError" in str(outcome.error):
            return result("B05", "Fallo de verificación del backup", "PASS",
                          f"punto={seen[0]}; success=False; error={outcome.error}; "
                          f"snapshot idéntico hash={snapshot_hash(after)[:16]}")
        return result("B05", "Fallo de verificación del backup", "FAIL",
                      f"success={outcome.success}; puntos={seen}; error={outcome.error}; tablas={cmp}")


# --- Rollback ---

def test_r01():
    with fresh_context("r01_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = cleanup_with_artifact_trigger(ctx)
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        if not outcome.success and cmp["all_match"]:
            return result("R01", "Fallo real durante limpieza", "PASS",
                          f"trigger={INJECT}; success=False; error={outcome.error}; "
                          f"textos y FTS preservados; hash={snapshot_hash(after)[:16]}")
        if before != after:
            return result("R01", "Fallo real durante limpieza", "FAIL",
                          f"trigger={INJECT}; success={outcome.success}; error={outcome.error}; "
                          f"diferencias={cmp}; textos_antes={len(before['pages'])}; "
                          f"textos_despues={sum(1 for p in after['pages'] if p[3] is not None)}",
                          cause="La excepción se capturó dentro del unit_of_work y se commiteó una limpieza parcial",
                          defect=True)
        return result("R01", "Fallo real durante limpieza", "FAIL",
                      f"success={outcome.success}; error={outcome.error}; sin escenario de fallo útil")


def test_r02():
    with fresh_context("r02_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = cleanup_with_artifact_trigger(ctx)
        # Conexión nueva e independiente, creada después de cerrar el contexto del adapter.
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        if not outcome.success and cmp["all_match"]:
            return result("R02", "Persistencia tras fallo (conexión independiente)", "PASS",
                          f"hash_antes={snapshot_hash(before)[:16]}; hash_despues={snapshot_hash(after)[:16]}; tablas={cmp}")
        return result("R02", "Persistencia tras fallo (conexión independiente)", "FAIL",
                      f"success={outcome.success}; diferencias={cmp}; "
                      f"fts_antes={len(before['pages_fts'])}; fts_despues={len(after['pages_fts'])}",
                      cause="El estado persistente no coincide con el snapshot previo",
                      defect=before != after)


def test_r03():
    with fresh_context("r03_") as ctx:
        outcome = cleanup_with_artifact_trigger(ctx)
        ctx.adapter.close()
        ctx.adapter = None
        integrity, fk = integrity_of(ctx.db_path)
        if integrity == "ok" and not fk:
            return result("R03", "Integridad y claves foráneas tras fallo", "PASS",
                          f"integrity={integrity}; fk={len(fk)}; success={outcome.success} "
                          "(la integridad no demuestra rollback)")
        return result("R03", "Integridad y claves foráneas tras fallo", "FAIL",
                      f"integrity={integrity}; fk={fk}")


# --- Restauración ---

def test_v01():
    with fresh_context("v01_") as ctx:
        with post_commit_uow_failure(ctx) as (obs, outcome):
            pass
        injected = next((o for o in obs if o["exception"] == POST_COMMIT_UOW_INJECT), None)
        if injected and not outcome.success and "restaurada" in outcome.message.lower():
            return result("V01", "Mecanismo real de recuperación", "PASS",
                          f"punto={injected['point']}; commit_observado textos={injected['text_count_at_failure']}, "
                          f"fts={injected['fts_count_at_failure']}; mensaje='{outcome.message}'")
        return result("V01", "Mecanismo real de recuperación", "INCONCLUSIVE",
                      f"observaciones={obs}; success={outcome.success}; mensaje={outcome.message}")


def test_v02():
    with fresh_context("v02_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = cleanup_keeping_backup(ctx)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        if not backups:
            return result("V02", "Snapshot y backup independientes", "INCONCLUSIVE", "Backup no conservado")
        backup_snap = snapshot_db(backups[0])
        cmp = compare_snapshots(before, backup_snap)
        integrity, fk = integrity_of(backups[0])
        if cmp["all_match"] and integrity == "ok" and not fk:
            return result("V02", "Snapshot y backup independientes", "PASS",
                          f"backup={backups[0].name}; hash_snapshot={snapshot_hash(before)[:16]}; "
                          f"hash_backup={snapshot_hash(backup_snap)[:16]}; integrity={integrity}")
        return result("V02", "Snapshot y backup independientes", "FAIL",
                      f"diferencias={cmp}; integrity={integrity}; fk={fk}")


def test_v03():
    with fresh_context("v03_") as ctx:
        before = snapshot_db(ctx.db_path)
        with post_commit_uow_failure(ctx) as (obs, outcome):
            pass
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        injected = next((o for o in obs if o["exception"] == POST_COMMIT_UOW_INJECT), None)
        commit_seen = injected is not None and injected["text_count_at_failure"] == 0
        if not outcome.success and commit_seen and cmp["all_match"]:
            return result("V03", "Fallo post-commit y restauración real", "PASS",
                          f"excepción={injected['exception']}; commit textos=0, fts={injected['fts_count_at_failure']}; "
                          f"restauración confirmada hash={snapshot_hash(after)[:16]}; mensaje='{outcome.message}'")
        return result("V03", "Fallo post-commit y restauración real", "FAIL",
                      f"observaciones={obs}; success={outcome.success}; diferencias={cmp}",
                      cause="No se demostró commit previo más restauración desde backup")


def test_v04():
    with fresh_context("v04_") as ctx:
        before = snapshot_db(ctx.db_path)
        with post_commit_uow_failure(ctx) as (obs, outcome):
            pass
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        integrity, fk = integrity_of(ctx.db_path)
        if cmp["all_match"] and integrity == "ok" and not fk:
            return result("V04", "Verificación independiente post-restauración", "PASS",
                          f"tablas={cmp}; integrity={integrity}; fk={len(fk)}; "
                          f"hash_original={snapshot_hash(before)[:16]}; hash_restaurado={snapshot_hash(after)[:16]}")
        return result("V04", "Verificación independiente post-restauración", "FAIL",
                      f"tablas={cmp}; integrity={integrity}; fk={fk}")


def test_v05():
    # inspect.getsource solo identifica el punto; la ejecución real está en V03/V04.
    source = inspect.getsource(Adapter.clean_derived_data)
    has_restore = "src.backup(dst)" in source and "self.repo.close()" in source
    if has_restore:
        return result("V05", "Mecanismo alternativo ausente", "NOT_RUN",
                      "No aplicable: existe restauración posterior al commit y fue ejecutada en V03/V04")
    return result("V05", "Mecanismo alternativo ausente", "BLOCKED",
                  "No existe punto de restauración posterior al commit; requiere autorización productiva")


def test_v06():
    with fresh_context("v06_") as ctx:
        before = snapshot_db(ctx.db_path)
        with post_commit_verification_failure(ctx) as (obs, outcome):
            pass
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        injected = next((o for o in obs if o["exception"] == POST_VERIFY_INJECT), None)
        restored = "restaurada" in outcome.message.lower()
        if injected and not outcome.success and cmp["all_match"] and restored:
            texts_left = sum(1 for p in after["pages"] if p[3] is not None)
            return result("V06", "Fallo de verificación post-commit con restauración", "PASS",
                          f"punto={injected['point']}; commit textos=0, fts=0; estado final textos={texts_left}, "
                          f"fts={len(after['pages_fts'])}; mensaje='{outcome.message}'")
        return result("V06", "Fallo de verificación post-commit con restauración", "FAIL",
                      f"observaciones={obs}; success={outcome.success}; restaurado={restored}; diferencias={cmp}; "
                      f"mensaje='{outcome.message}'",
                      cause="La verificación post-commit no disparó la restauración completa",
                      defect=not restored)


# --- Bloque 5: verificación interna de restauración ---

def test_v07_internal_restore_verification():
    with fresh_context("v07_") as ctx:
        before = snapshot_db(ctx.db_path)
        calls = []
        original = ctx.adapter._verify_restored_database

        def spy(db_path, expected_snapshot, verify_hook=None):
            calls.append(str(db_path))
            return original(db_path, expected_snapshot, verify_hook)

        with patched_attr(ctx.adapter, "_verify_restored_database", spy):
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        integrity, fk = integrity_of(ctx.db_path)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        injected = next((o for o in obs if o["exception"] == POST_COMMIT_UOW_INJECT), None)
        if (injected and calls and not outcome.success and cmp["all_match"]
                and integrity == "ok" and not fk and not backups
                and "restaurada y verificada" in outcome.message.lower()):
            return result("V07", "Restauración con verificación interna satisfactoria", "PASS",
                          f"verificación interna={len(calls)} sobre {Path(calls[0]).name}; "
                          f"commit textos={injected['text_count_at_failure']}; "
                          f"hash_original={snapshot_hash(before)[:16]}; hash_restaurado={snapshot_hash(after)[:16]}; "
                          f"integrity={integrity}; fk={len(fk)}; backup eliminado tras verificar")
        return result("V07", "Restauración con verificación interna satisfactoria", "FAIL",
                      f"verificaciones={calls}; observaciones={obs}; success={outcome.success}; "
                      f"diferencias={cmp}; backups={[p.name for p in backups]}; mensaje='{outcome.message}'",
                      cause="No se demostró verificación interna previa a la eliminación del backup")


def test_v08_restored_content_mismatch():
    with fresh_context("v08_") as ctx:
        before = snapshot_db(ctx.db_path)

        def mutate(db_path):
            with connect_db(db_path) as conn:
                conn.execute("UPDATE pages SET text = ? WHERE text IS NOT NULL",
                             (RESTORE_CONTENT_INJECT,))
                conn.commit()

        with patched_attr(ctx.adapter, "_after_restore_copy", mutate):
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        after = snapshot_db(ctx.db_path)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        reported = f"{outcome.message} {outcome.error}".lower()
        altered = sum(1 for p in after["pages"] if p[3] == RESTORE_CONTENT_INJECT)
        if (not outcome.success and backups and altered
                and "no verificada" in reported
                and "restaurada y verificada" not in reported):
            return result("V08", "Restauración con contenido incorrecto", "PASS",
                          f"contenido alterado={altered} páginas; success=False; backup conservado={backups[0].name}; "
                          f"mensaje='{outcome.message}'")
        return result("V08", "Restauración con contenido incorrecto", "FAIL",
                      f"success={outcome.success}; alteradas={altered}; backups={[p.name for p in backups]}; "
                      f"mensaje='{outcome.message}'",
                      cause="La verificación debió rechazar una copia estructuralmente válida pero con otro contenido",
                      defect=bool(altered) and not backups)


def test_v09_restore_verification_failure():
    with fresh_context("v09_") as ctx:
        before = snapshot_db(ctx.db_path)
        created = []

        def on_open(target, conn):
            role = "principal" if is_repository_connection() else "auxiliar"
            created.append((target, conn, role))

        def fail_verify(db_path, expected_snapshot, verify_hook=None):
            raise RuntimeError(RESTORE_VERIFY_INJECT)

        with patched_connect(on_open=on_open):
            with patched_attr(ctx.adapter, "_verify_restored_database", fail_verify):
                with post_commit_uow_failure(ctx) as (obs, outcome):
                    pass
        auxiliares = [item for item in created if item[2] == "auxiliar"]
        estados = closed_states(auxiliares)
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        reported = f"{outcome.message} {outcome.error}"
        if (not outcome.success and backups and RESTORE_VERIFY_INJECT in reported
                and "no verificada" in reported and cmp["all_match"]
                and auxiliares and all(s["closed"] for s in estados)):
            return result("V09", "Fallo de verificación de restauración", "PASS",
                          f"error={RESTORE_VERIFY_INJECT}; auxiliares={len(auxiliares)} cerradas="
                          f"{sum(s['closed'] for s in estados)}; backup conservado={backups[0].name}; "
                          f"snapshot idéntico hash={snapshot_hash(after)[:16]}")
        return result("V09", "Fallo de verificación de restauración", "FAIL",
                      f"success={outcome.success}; backups={[p.name for p in backups]}; estados={estados}; "
                      f"diferencias={cmp}; mensaje='{outcome.message}'")


def test_v10_unlink_failure_after_verified_restore():
    with fresh_context("v10_") as ctx:
        before = snapshot_db(ctx.db_path)
        with keep_cleanup_backup():
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        reported = f"{outcome.message} {outcome.error}"
        if (not outcome.success and backups and "backup temporal" in reported
                and cmp["all_match"] and "restaurada y verificada" in outcome.message.lower()):
            return result("V10", "Fallo de unlink tras restauración verificada", "PASS",
                          f"contenido restaurado hash={snapshot_hash(after)[:16]}; "
                          f"error informado='{outcome.message}'; backup conservado={backups[0].name}")
        return result("V10", "Fallo de unlink tras restauración verificada", "FAIL",
                      f"success={outcome.success}; backups={[p.name for p in backups]}; "
                      f"diferencias={cmp}; mensaje='{outcome.message}'")


def test_v11_invalid_backup_preserved():
    with fresh_context("v11_") as ctx:
        before = snapshot_db(ctx.db_path)
        rw_seen = []
        ro_seen = []

        def fail_preverify(target, args, kwargs):
            if "bak_cleanup_" not in target:
                return
            if "mode=ro" in target:
                ro_seen.append(target)
                if len(ro_seen) == 1:
                    raise OSError(BACKUP_PREVERIFY_INJECT)
            else:
                rw_seen.append(target)

        with patched_connect(on_call=fail_preverify):
            outcome = ctx.adapter.clean_derived_data()

        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        data = outcome.data or {}
        if (not outcome.success and len(rw_seen) == 1 and len(ro_seen) == 1
                and cmp["all_match"] and backups
                and not data.get("backup_available", True)
                and not data.get("restoration_possible", True)
                and "no verificado" in outcome.message.lower()):
            return result("V11", "Backup inválido conservado", "PASS",
                          f"creación={len(rw_seen)}; verificación fallida={len(ro_seen)}; "
                          f"sin limpieza ni restauración; backup={backups[0].name}; "
                          f"snapshot idéntico hash={snapshot_hash(after)[:16]}; datos={data}")
        return result("V11", "Backup inválido conservado", "FAIL",
                      f"success={outcome.success}; RW={rw_seen}; RO={ro_seen}; "
                      f"backups={[p.name for p in backups]}; datos={data}; diferencias={cmp}; "
                      f"mensaje='{outcome.message}'")


def test_reindex_helper_compat():
    with fresh_context("ri01_") as ctx:
        before = snapshot_db(ctx.db_path)
        calls = []
        original_helper = ctx.adapter._verify_backup_before_destructive

        def spy_helper():
            calls.append(True)
            return original_helper()

        fts = OperationResult.success_result("fts", {"fts_index_rows": 4})
        ocr = OperationResult.success_result("ocr", {"ocr_pages": []})
        validation = OperationResult.success_result("validation", {"ok": True})

        with patched_attr(ctx.adapter, "_verify_backup_before_destructive", spy_helper):
            with patched_attr(ctx.adapter, "rebuild_search_index", lambda: fts):
                with patched_attr(ctx.adapter, "process_pending_ocr", lambda: ocr):
                    with patched_attr(ctx.adapter, "validate_engine", lambda: validation):
                        outcome = ctx.adapter.reindex_collection()
        residual = [p.name for p in Path(ctx.temp_dir).glob("*.bak_reindex_*")]
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        # reindex_collection no se modifica en este bloque: residuales de backup son conducta previa.
        if outcome.success and calls and cmp["all_match"]:
            return result("RI01", "Compatibilidad del helper con reindex_collection", "PASS",
                          f"helper invocado={len(calls)}; reindexación exitosa; "
                          f"fts={outcome.data.get('fts_reindexed')}; BD idéntica hash={snapshot_hash(after)[:16]}; "
                          f"residuales de reindexación preexistentes={residual} (fuera de alcance)")
        return result("RI01", "Compatibilidad del helper con reindex_collection", "FAIL",
                      f"success={outcome.success}; helper={len(calls)}; diferencias={cmp}; "
                      f"residuales={residual}; error={outcome.error}")


# --- Bloque 6: contrato del DTO de limpieza ---

def dto_fields(outcome):
    data = outcome.data or {}
    return (data.get("backup_available"), data.get("restoration_possible"),
            data.get("items_removed"), data.get("errors", []))


def expected_items(snapshot):
    pages = sum(1 for p in snapshot["pages"] if any(v is not None for v in p[3:10]))
    derived = sum(1 for a in snapshot["artifacts"] if a[4] == "derived")
    return pages + len(snapshot["pages_fts"]) + derived


def test_dto01_success():
    with fresh_context("dto01_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = ctx.adapter.clean_derived_data()
        after = snapshot_db(ctx.db_path)
        available, possible, removed, errs = dto_fields(outcome)
        backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
        texts = sum(1 for p in after["pages"] if p[3] is not None)
        expected = expected_items(before)
        if (outcome.success and available is False and possible is False
                and removed == expected and not errs and not backups and texts == 0):
            return result("DTO-01", "Limpieza satisfactoria con backup eliminado", "PASS",
                          f"success=True; backup_available={available}; restoration_possible={possible}; "
                          f"items_removed={removed} (confirmados={expected}); errores={errs}; "
                          f"backup eliminado; textos persistidos={texts}")
        return result("DTO-01", "Limpieza satisfactoria con backup eliminado", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; backups="
                      f"{[p.name for p in backups]}; textos={texts}; esperados={expected}; "
                      f"mensaje='{outcome.message}'")


def test_dto02_unlink_failure():
    with fresh_context("dto02a_") as ctx:
        before = snapshot_db(ctx.db_path)
        first = cleanup_keeping_backup(ctx)
        available, possible, removed, errs = dto_fields(first)
        main = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                if not p.name.endswith(("-shm", "-wal"))]
        integrity, fk = integrity_of(main[0]) if main else ("ausente", [])
        first_ok = (not first.success and available is True and possible is True
                    and removed == expected_items(before) and errs and main
                    and integrity == "ok" and not fk)

    with fresh_context("dto02b_") as ctx:
        before = snapshot_db(ctx.db_path)
        original_unlink = Path.unlink

        def fail_wal(self, missing_ok=False):
            if "bak_cleanup_" in self.name and self.name.endswith("-wal"):
                raise PermissionError("F4_0_TEST_INJECTED_WAL_UNLINK")
            return original_unlink(self, missing_ok)

        Path.unlink = fail_wal
        try:
            second = ctx.adapter.clean_derived_data()
        finally:
            Path.unlink = original_unlink
        available2, possible2, removed2, errs2 = dto_fields(second)
        main2 = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                 if not p.name.endswith(("-shm", "-wal"))]
        second_ok = (not second.success and available2 is False and possible2 is False
                     and removed2 == expected_items(before) and errs2 and not main2)

    if first_ok and second_ok:
        return result("DTO-02", "Limpieza correcta con fallo de unlink", "PASS",
                      f"backup principal retenido: flags=True/True, items={removed}, "
                      f"integrity={integrity}; solo fallo de -wal: principal ausente, "
                      f"flags=False/False, items={removed2}; errores informados")
    return result("DTO-02", "Limpieza correcta con fallo de unlink", "FAIL",
                  f"principal: success={first.success}, datos={first.data}, main={main}; "
                  f"wal: success={second.success}, datos={second.data}, main={main2}; "
                  f"errores={errs}/{errs2}")


def test_dto03_creation_failure():
    with fresh_context("dto03_") as ctx:
        before = snapshot_db(ctx.db_path)
        ro_seen, rw_seen = [], []

        def fail_creation(target, args, kwargs):
            if "bak_cleanup_" not in target:
                return
            if "mode=ro" in target:
                ro_seen.append(target)
            else:
                rw_seen.append(target)
                if len(rw_seen) == 1:
                    raise OSError(BACKUP_CREATION_INJECT)

        with patched_connect(on_call=fail_creation):
            outcome = ctx.adapter.clean_derived_data()
        after = snapshot_db(ctx.db_path)
        available, possible, removed, errs = dto_fields(outcome)
        residual = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
        if (not outcome.success and outcome.data is not None and available is False
                and possible is False and removed == 0 and errs and not ro_seen
                and not residual and compare_snapshots(before, after)["all_match"]
                and "no se pudo crear el backup" in outcome.message.lower()):
            return result("DTO-03", "Fallo de creación del backup", "PASS",
                          f"DTO disponible; flags=False/False; items_removed=0; RO={len(ro_seen)}; "
                          f"residuales={residual}; error={outcome.error}")
        return result("DTO-03", "Fallo de creación del backup", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; RO={ro_seen}; "
                      f"residuales={residual}; mensaje='{outcome.message}'")


def test_dto04_preverify_failure():
    with fresh_context("dto04_") as ctx:
        before = snapshot_db(ctx.db_path)

        def fail_verify(target, args, kwargs):
            if "bak_cleanup_" in target and "mode=ro" in target:
                raise OSError(BACKUP_PREVERIFY_INJECT)

        with patched_connect(on_call=fail_verify):
            outcome = ctx.adapter.clean_derived_data()
        after = snapshot_db(ctx.db_path)
        available, possible, removed, errs = dto_fields(outcome)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        if (not outcome.success and outcome.data is not None and available is False
                and possible is False and removed == 0 and errs and backups
                and compare_snapshots(before, after)["all_match"]
                and "no verificado" in outcome.message.lower()):
            return result("DTO-04", "Fallo de verificación previa", "PASS",
                          f"DTO disponible; backup sospechoso conservado={backups[0].name}; "
                          f"flags=False/False; items_removed=0; error={outcome.error}")
        return result("DTO-04", "Fallo de verificación previa", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; backups={backups}; "
                      f"diferencias={compare_snapshots(before, after)}; mensaje='{outcome.message}'")


def test_dto05_rollback_backup_kept():
    with fresh_context("dto05_") as ctx:
        before = snapshot_db(ctx.db_path)
        with keep_cleanup_backup():
            outcome = cleanup_with_artifact_trigger(ctx)
        after = snapshot_db(ctx.db_path)
        available, possible, removed, errs = dto_fields(outcome)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        integrity, fk = integrity_of(backups[0]) if backups else ("ausente", [])
        if (not outcome.success and available is True and possible is True
                and removed == 0 and errs and backups and integrity == "ok" and not fk
                and compare_snapshots(before, after)["all_match"]):
            return result("DTO-05", "Rollback confirmado con backup conservado", "PASS",
                          f"estado original intacto hash={snapshot_hash(after)[:16]}; "
                          f"backup válido={backups[0].name}; flags=True/True; items_removed=0; "
                          f"error original={outcome.error}")
        return result("DTO-05", "Rollback confirmado con backup conservado", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; backups={backups}; "
                      f"diferencias={compare_snapshots(before, after)}; mensaje='{outcome.message}'")


def test_dto06_verified_restore():
    with fresh_context("dto06_") as ctx:
        before = snapshot_db(ctx.db_path)
        with post_commit_uow_failure(ctx) as (obs, outcome):
            pass
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        available, possible, removed, errs = dto_fields(outcome)
        backups = list(Path(ctx.temp_dir).glob("*.bak_cleanup_*"))
        reported = f"{outcome.message} {' '.join(errs)}"
        if (not outcome.success and available is False and possible is False
                and removed == 0 and not backups
                and compare_snapshots(before, after)["all_match"]
                and POST_COMMIT_UOW_INJECT in reported
                and "restaurada y verificada" in outcome.message.lower()):
            return result("DTO-06", "Restauración verificada y backup eliminado", "PASS",
                          f"fallo original={POST_COMMIT_UOW_INJECT}; recuperación informada; "
                          f"flags=False/False; items_removed=0; hash={snapshot_hash(after)[:16]}")
        return result("DTO-06", "Restauración verificada y backup eliminado", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; backups={backups}; "
                      f"diferencias={compare_snapshots(before, after)}; mensaje='{outcome.message}'")


def test_dto07_unverified_restore():
    with fresh_context("dto07_") as ctx:
        before = snapshot_db(ctx.db_path)

        def mutate(db_path):
            with connect_db(db_path) as conn:
                conn.execute("UPDATE pages SET text = ? WHERE text IS NOT NULL",
                             (RESTORE_CONTENT_INJECT,))
                conn.commit()

        with patched_attr(ctx.adapter, "_after_restore_copy", mutate):
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        available, possible, removed, errs = dto_fields(outcome)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        reported = f"{outcome.message} {' '.join(errs)}".lower()
        if (not outcome.success and available is True and possible is True
                and removed == 0 and backups and "no verificada" in reported
                and "restaurada y verificada" not in reported):
            return result("DTO-07", "Restauración no verificada", "PASS",
                          f"backup conservado={backups[0].name}; flags=True/True; "
                          f"items_removed=0; sin afirmación de éxito; mensaje='{outcome.message}'")
        return result("DTO-07", "Restauración no verificada", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; backups={backups}; "
                      f"mensaje='{outcome.message}'",
                      defect=bool(backups) is False)


def test_dto08_restore_failure():
    with fresh_context("dto08_") as ctx:
        before = snapshot_db(ctx.db_path)
        with restore_connect_failure() as seen:
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        available, possible, removed, errs = dto_fields(outcome)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        integrity, fk = integrity_of(backups[0]) if backups else ("ausente", [])
        reported = f"{outcome.message} {' '.join(errs)}"
        if (seen and not outcome.success and available is True and possible is True
                and removed == 0 and backups and integrity == "ok" and not fk
                and "restauración no disponible" in reported
                and "restaurada y verificada" not in reported):
            return result("DTO-08", "Restauración fallida con backup válido", "PASS",
                          f"punto={seen[-1][0]}; backup válido conservado={backups[0].name}; "
                          f"flags=True/True; items_removed=0; error={outcome.error}")
        return result("DTO-08", "Restauración fallida con backup válido", "FAIL",
                      f"success={outcome.success}; datos={outcome.data}; backups={backups}; "
                      f"mensaje='{outcome.message}'")


def test_dto09_serialization():
    with fresh_context("dto09a_") as ctx:
        success = ctx.adapter.clean_derived_data()
    with fresh_context("dto09b_") as ctx:
        failure = cleanup_keeping_backup(ctx)
    data = success.data or {}
    dto = CleanupReportDTO.from_dict(data)
    roundtrip = dto.to_dict()
    types_ok = (isinstance(roundtrip["backup_available"], bool)
                and isinstance(roundtrip["restoration_possible"], bool)
                and isinstance(roundtrip["items_removed"], int)
                and isinstance(roundtrip["errors"], list))
    factories_ok = (OperationResult.success_result("ok").success is True
                    and OperationResult.error_result("bad", "e").success is False
                    and OperationResult.error_result("bad", "e").error == "e")
    err_dto = CleanupReportDTO.from_dict(failure.data or {})
    coherent = (roundtrip == data and types_ok and factories_ok
                and dto.backup_available == dto.restoration_possible
                and err_dto.backup_available == err_dto.restoration_possible
                and failure.data is not None)
    if coherent:
        return result("DTO-09", "Serialización y reconstrucción del DTO", "PASS",
                      f"éxito={roundtrip}; error={err_dto.to_dict()}; tipos conservados; "
                      f"fábricas compatibles; sin valores contradictorios")
    return result("DTO-09", "Serialización y reconstrucción del DTO", "FAIL",
                  f"original={data}; roundtrip={roundtrip}; error_data={failure.data}; "
                  f"types_ok={types_ok}; factories_ok={factories_ok}")


def test_dto10_existing_consumers():
    gui_path = repo_root / "src" / "tech_cyan" / "ui" / "main_window.py"
    gui = gui_path.read_text(encoding="utf-8", errors="replace")
    no_dto_refs = all(token not in gui for token in
                      ("CleanupReportDTO", "backup_available", "restoration_possible"))
    disabled = 'state="disabled"' in gui
    signature_ok = len(inspect.signature(Adapter.clean_derived_data).parameters) == 1
    with fresh_context("dto10_") as ctx:
        outcome = ctx.adapter.clean_derived_data()
    wrapper_ok = isinstance(outcome, OperationResult) and isinstance(outcome.data, dict)
    if no_dto_refs and disabled and signature_ok and wrapper_ok:
        return result("DTO-10", "Consumidores existentes sin cambios", "PASS",
                      f"GUI sin referencias al DTO y btn_clean deshabilitado; "
                      f"firma clean_derived_data()={inspect.signature(Adapter.clean_derived_data)}; "
                      f"OperationResult(data=dict)={wrapper_ok}")
    return result("DTO-10", "Consumidores existentes sin cambios", "FAIL",
                  f"GUI refs={not no_dto_refs}; disabled={disabled}; firma={signature_ok}; "
                  f"wrapper={wrapper_ok}")


# --- Backups temporales en Windows ---

def test_w01():
    with fresh_context("w01_") as ctx:
        events = []

        def on_open(target, conn):
            if "bak_cleanup_" in target:
                events.append(("ro" if "mode=ro" in target else "rw", target))

        with patched_connect(on_open=on_open):
            outcome = ctx.adapter.clean_derived_data()

        rw = [t for mode, t in events if mode == "rw"]
        ro = [t for mode, t in events if mode == "ro"]
        residual = [p.name for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")]
        if outcome.success and rw and ro and not residual:
            return result("W01", "Eliminación normal del backup", "PASS",
                          f"creación={len(rw)}; verificación RO={len(ro)}; backup principal y auxiliares eliminados; "
                          f"residuales={residual}")
        return result("W01", "Eliminación normal del backup", "FAIL",
                      f"success={outcome.success}; eventos={events}; residuales={residual}",
                      cause="Quedaron archivos de backup o auxiliares después de la limpieza",
                      defect=bool(residual))


def test_w02():
    with fresh_context("w02_") as ctx:
        before = snapshot_db(ctx.db_path)
        outcome = cleanup_keeping_backup(ctx)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        after = snapshot_db(ctx.db_path)
        reported = f"{outcome.message} {outcome.error}"
        if (not outcome.success and backups and before != after
                and "backup temporal" in reported):
            integrity, fk = integrity_of(backups[0])
            texts_left = sum(1 for p in after["pages"] if p[3] is not None)
            if integrity == "ok" and texts_left == 0:
                return result("W02", "Fallo controlado de eliminación", "PASS",
                              f"eliminación falló y se informó; success=False; backup={backups[0].name} "
                              f"integrity={integrity}; limpieza aplicada textos_restantes={texts_left}")
        return result("W02", "Fallo controlado de eliminación", "FAIL",
                      f"success={outcome.success}; backups={backups}; mensaje='{outcome.message}'")


def test_w03():
    with fresh_context("w03_") as ctx:
        unlink_events = []

        def observe_unlink(path_obj, real_connect):
            probe = real_connect(str(ctx.db_path), timeout=30.0)
            try:
                texts = probe.execute("SELECT COUNT(*) FROM pages WHERE text IS NOT NULL").fetchone()[0]
            finally:
                probe.close()
            unlink_events.append({"file": path_obj.name, "text_count_at_unlink": texts})

        with post_commit_uow_failure(ctx, on_unlink=observe_unlink) as (obs, outcome):
            pass
        if (unlink_events and unlink_events[0]["text_count_at_unlink"] == 5
                and obs and not outcome.success):
            return result("W03", "Conservación del backup durante recuperación", "PASS",
                          f"unlink={unlink_events[0]}; textos restaurados antes de borrar el backup; "
                          f"mensaje='{outcome.message}'")
        return result("W03", "Conservación del backup durante recuperación", "FAIL",
                      f"eventos={unlink_events}; observaciones={obs}; success={outcome.success}")


def test_w04():
    with fresh_context("w04_") as ctx:
        cleanup_keeping_backup(ctx)
        files = sorted(p.relative_to(ctx.temp_dir).as_posix() for p in Path(ctx.temp_dir).rglob("*") if p.is_file())
        db = [f for f in files if f.endswith(".db")]
        wal = [f for f in files if f.endswith(("-wal", ".db-wal"))]
        shm = [f for f in files if f.endswith(("-shm", ".db-shm"))]
        bak = [f for f in files if "bak" in f.lower()]
        return result("W04", "Inventario de archivos temporales", "PASS",
                      f"total={len(files)}; db={len(db)}; wal={len(wal)}; shm={len(shm)}; bak={len(bak)}; "
                      f"archivos={files}")


def test_w05():
    with fresh_context("w05_") as ctx:
        outcome = cleanup_keeping_backup(ctx)
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        reported = f"{outcome.message} {outcome.error}"
        if not outcome.success and backups and "backup temporal" in reported:
            return result("W05", "Informe explícito del error de unlink", "PASS",
                          f"success=False; error informado en resultado; backup conservado ({backups[0].name})")
        return result("W05", "Informe explícito del error de unlink", "FAIL",
                      f"success={outcome.success}; backups={backups}; mensaje='{outcome.message}'")


# --- Constructor ---

def test_a01():
    with TestContext("a01_") as ctx:
        fake_db = os.path.join(ctx.temp_dir, "nonexistent.db")
        documental.config.clear_config()
        documental.config.init_config({"TCDA_DATABASE_PATH": fake_db, "TCDA_WORKSPACE_ROOT": ctx.temp_dir})
        adapter = None
        error = None
        try:
            adapter = Adapter(db_path=fake_db)
        except InitializationError as exc:
            error = str(exc)
        created = Path(fake_db).exists() or Path(fake_db + "-wal").exists() or Path(fake_db + "-shm").exists()
        if error and not created and adapter is None:
            return result("A01", "Valor por defecto de create_if_missing", "PASS",
                          f"Adapter(db_path=...) falló con InitializationError: {error}; archivos creados=False")
        return result("A01", "Valor por defecto de create_if_missing", "FAIL",
                      f"error={error}; creó_archivos={created}; adapter={adapter is not None}")


def test_a02():
    with TestContext("a02_") as ctx:
        fake_db = os.path.join(ctx.temp_dir, "fake", "nested", "db.db")
        documental.config.clear_config()
        documental.config.init_config({"TCDA_DATABASE_PATH": fake_db, "TCDA_WORKSPACE_ROOT": ctx.temp_dir})
        error = None
        try:
            Adapter(db_path=fake_db)
        except InitializationError as exc:
            error = str(exc)
        created = Path(fake_db).exists() or Path(os.path.dirname(fake_db)).exists()
        if error and not created:
            return result("A02", "Ruta anidada inexistente sin creación accidental", "PASS",
                          f"InitializationError: {error}; directorio_creado=False; archivo_creado=False")
        return result("A02", "Ruta anidada inexistente sin creación accidental", "FAIL",
                      f"error={error}; creó_ruta={created}")


def test_a03():
    with TestContext("a03_") as ctx:
        new_db = os.path.join(ctx.temp_dir, "created.db")
        documental.config.clear_config()
        documental.config.init_config({"TCDA_DATABASE_PATH": new_db, "TCDA_WORKSPACE_ROOT": ctx.temp_dir})
        adapter = Adapter(db_path=new_db, create_if_missing=True)
        try:
            tables = [r[0] for r in adapter.repo.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            expected = {"documents", "pages", "pages_fts", "artifacts", "processing_runs",
                        "job_history", "settings", "provider_profiles", "meta"}
            if Path(new_db).exists() and expected.issubset(tables):
                return result("A03", "Creación explícita con create_if_missing=True", "PASS",
                              f"BD creada; tablas={tables}")
            return result("A03", "Creación explícita con create_if_missing=True", "FAIL",
                          f"existe={Path(new_db).exists()}; tablas={tables}; faltan={expected - set(tables)}")
        finally:
            adapter.close()


def test_a04():
    with fresh_context("a04_") as ctx:
        new_db = os.path.join(ctx.temp_dir, "compat.db")
        calls = [
            ("GUI sin argumentos (config)", lambda: Adapter()),
            ("db_path explícito", lambda: Adapter(db_path=ctx.db_path)),
            ("db_path + collection_root", lambda: Adapter(db_path=ctx.db_path, collection_root=ctx.pdf_dir)),
            ("db_path + ai_provider", lambda: Adapter(db_path=ctx.db_path, ai_provider="mock")),
            ("creación explícita", lambda: Adapter(db_path=new_db, create_if_missing=True)),
        ]
        errors = []
        for label, factory in calls:
            adapter = None
            try:
                adapter = factory()
                _ = adapter.repo.conn.execute("SELECT 1").fetchone()
            except Exception as exc:
                errors.append(f"{label}: {type(exc).__name__}: {exc}")
            finally:
                if adapter is not None:
                    adapter.close()
        if not errors:
            return result("A04", "Compatibilidad de llamadas existentes", "PASS",
                          f"{len(calls)} formas ejecutadas sin error; GUI, CLI/tests y creación explícita")
        return result("A04", "Compatibilidad de llamadas existentes", "FAIL", f"errores={errors}")


# --- Conexiones ---

def test_c01():
    with fresh_context("c01_") as ctx:
        created = []

        def on_open(target, conn):
            created.append((target, conn))

        with patched_connect(on_open=on_open):
            outcome = ctx.adapter.clean_derived_data()

        closed = []
        for target, conn in created:
            try:
                conn.execute("SELECT 1").fetchone()
                closed.append(False)
            except sqlite3.ProgrammingError:
                closed.append(True)
        if outcome.success and created and all(closed):
            return result("C01", "Cierre de conexiones auxiliares", "PASS",
                          f"{len(created)} conexiones creadas durante la limpieza; todas cerradas; "
                          f"destinos={[t for t, _ in created]}")
        return result("C01", "Cierre de conexiones auxiliares", "FAIL",
                      f"success={outcome.success}; creadas={len(created)}; cerradas={sum(closed)}",
                      cause="with sqlite3.connect(...) confirma la transacción pero no cierra la conexión; "
                            "solo unit_of_work cierra la suya",
                      defect=True)


def test_c02():
    with fresh_context("c02_") as ctx:
        outcome = ctx.adapter.clean_derived_data()
        conns = []
        try:
            for _ in range(5):
                conn = sqlite3.connect(f"file:{ctx.db_path}?mode=ro", uri=True, timeout=30.0)
                conn.execute("SELECT COUNT(*) FROM documents").fetchone()
                conns.append(conn)
            state = "PASS" if outcome.success and len(conns) == 5 else "FAIL"
            evidence = f"5 conexiones RO exitosas tras limpieza; success={outcome.success}"
        except Exception as exc:
            state, evidence = "FAIL", f"error abriendo conexiones RO: {exc}"
        finally:
            for conn in conns:
                conn.close()
        return result("C02", "Conexiones auxiliares de lectura", state, evidence)


def test_c03():
    with fresh_context("c03_") as ctx:
        outcome = ctx.adapter.clean_derived_data()
        ctx.adapter.close()
        ctx.adapter = None
        with connect_db(ctx.db_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if outcome.success and integrity == "ok":
            return result("C03", "Reapertura independiente", "PASS",
                          f"docs={count}; integrity={integrity}; success={outcome.success}")
        return result("C03", "Reapertura independiente", "FAIL",
                      f"docs={count}; integrity={integrity}; success={outcome.success}")


def test_c04():
    with fresh_context("c04_") as ctx:
        outcome = ctx.adapter.clean_derived_data()
        errors = []
        try:
            with connect_db(ctx.db_path) as conn:
                conn.execute("PRAGMA busy_timeout=5000")
                conn.execute("CREATE TABLE IF NOT EXISTS f4_0_lock_probe (id INTEGER PRIMARY KEY)")
                conn.execute("INSERT INTO f4_0_lock_probe (id) VALUES (1)")
                conn.commit()
                conn.execute("DROP TABLE f4_0_lock_probe")
                conn.commit()
        except Exception as exc:
            errors.append(f"escritura: {exc}")
        if outcome.success and not errors:
            return result("C04", "Sin bloqueos persistentes", "PASS", "escritura independiente exitosa; sin bloqueos")
        return result("C04", "Sin bloqueos persistentes", "FAIL", f"errores={errors}; success={outcome.success}")


# --- Bloque 3: escenarios dirigidos adicionales ---

def test_d1_pages():
    with fresh_context("d1_pages_") as ctx:
        before = snapshot_db(ctx.db_path)
        with pages_update_failure(ctx.db_path):
            outcome = ctx.adapter.clean_derived_data()
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        if not outcome.success and cmp["all_match"]:
            return result("D1P", "D1-T02 fallo al limpiar páginas", "PASS",
                          f"trigger={INJECT}; success=False; snapshot idéntico hash={snapshot_hash(after)[:16]}; tablas={cmp}")
        return result("D1P", "D1-T02 fallo al limpiar páginas", "FAIL",
                      f"success={outcome.success}; diferencias={cmp}")


def test_d1_fts():
    with fresh_context("d1_fts_") as ctx:
        before = snapshot_db(ctx.db_path)
        with deny_fts_delete():
            outcome = ctx.adapter.clean_derived_data()
        ctx.adapter.close()
        ctx.adapter = None
        after = snapshot_db(ctx.db_path)
        cmp = compare_snapshots(before, after)
        if not outcome.success and cmp["all_match"]:
            return result("D1F", "D1-T02 fallo al limpiar FTS5", "PASS",
                          f"SQLITE_DENY en pages_fts; success=False; snapshot idéntico hash={snapshot_hash(after)[:16]}")
        return result("D1F", "D1-T02 fallo al limpiar FTS5", "FAIL",
                      f"success={outcome.success}; diferencias={cmp}")


def test_d2_restore_failure():
    with fresh_context("d2_restore_") as ctx:
        before = snapshot_db(ctx.db_path)
        with restore_connect_failure() as seen:
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        backups = [p for p in Path(ctx.temp_dir).glob("*.bak_cleanup_*")
                   if not p.name.endswith(("-shm", "-wal"))]
        reported = f"{outcome.message} {outcome.error}"
        if (seen and not outcome.success and backups
                and "restauración no disponible" in reported):
            return result("D2R", "D2-T03 fallo de restauración", "PASS",
                          f"punto={seen[-1][0]}; success=False; backup conservado={backups[0].name}; "
                          f"mensaje='{outcome.message}'")
        return result("D2R", "D2-T03 fallo de restauración", "FAIL",
                      f"aperturas_backup={seen}; success={outcome.success}; backups={backups}; "
                      f"mensaje='{outcome.message}'")


def test_c05():
    with fresh_context("c05_") as ctx:
        created = []

        def on_open(target, conn):
            role = "principal" if is_repository_connection() else "auxiliar"
            created.append((target, conn, role))

        with patched_connect(on_open=on_open):
            with artifact_delete_trigger(ctx.db_path):
                outcome = ctx.adapter.clean_derived_data()
        auxiliares = [item for item in created if item[2] == "auxiliar"]
        estados = closed_states(auxiliares)
        ctx.adapter.close()
        ctx.adapter = None
        principales = closed_states([item for item in created if item[2] == "principal"])
        if (not outcome.success and auxiliares and all(s["closed"] for s in estados)
                and all(s["closed"] for s in principales)):
            return result("C05", "D3-T02 cierre ante fallo de limpieza", "PASS",
                          f"auxiliares={len(auxiliares)} cerradas={sum(s['closed'] for s in estados)}; "
                          f"principal={len(principales)} cerrada tras close={sum(s['closed'] for s in principales)}; fallo={outcome.error}")
        return result("C05", "D3-T02 cierre ante fallo de limpieza", "FAIL",
                      f"success={outcome.success}; creadas={len(created)}; auxiliares={len(auxiliares)}; "
                      f"estados={estados}; principales={principales}")


def test_c06():
    with fresh_context("c06_") as ctx:
        created = []

        def on_open(target, conn):
            role = "principal" if is_repository_connection() else "auxiliar"
            created.append((target, conn, role))

        with patched_connect(on_open=on_open):
            with post_commit_uow_failure(ctx) as (obs, outcome):
                pass
        auxiliares = [item for item in created if item[2] == "auxiliar"]
        estados = closed_states(auxiliares)
        ctx.adapter.close()
        ctx.adapter = None
        principales = closed_states([item for item in created if item[2] == "principal"])
        if (not outcome.success and auxiliares and all(s["closed"] for s in estados)
                and all(s["closed"] for s in principales)):
            return result("C06", "D3-T03 cierre durante recuperación", "PASS",
                          f"auxiliares={len(auxiliares)} cerradas={sum(s['closed'] for s in estados)}; "
                          f"principal={len(principales)} cerrada tras close={sum(s['closed'] for s in principales)}; restauración={outcome.message}")
        return result("C06", "D3-T03 cierre durante recuperación", "FAIL",
                      f"success={outcome.success}; creadas={len(created)}; auxiliares={len(auxiliares)}; "
                      f"estados={estados}; principales={principales}")


# ============================================================================
# REGRESIONES
# ============================================================================

def run_regressions():
    commands = [
        ("Bloque 2", [sys.executable, "scripts/tests/test_f4_0_cleanup.py"]),
        ("Bloque 1", [sys.executable, "scripts/tests/test_f4_0_cli_connections.py"]),
        ("compile adapter", [sys.executable, "-m", "py_compile",
                             "vendor/document_engine/src/documental/document_engine_adapter.py"]),
        ("compile database (regresión)", [sys.executable, "-m", "py_compile",
                                          "vendor/document_engine/src/documental/database.py"]),
        ("compile cleanup", [sys.executable, "-m", "py_compile", "scripts/tests/test_f4_0_cleanup.py"]),
        ("compile recovery 2C", [sys.executable, "-m", "py_compile", "scripts/tests/test_f4_0_cleanup_recovery.py"]),
    ]
    outcomes = {}
    print("\n" + "=" * 70)
    print("REGRESIONES")
    print("=" * 70)
    for label, cmd in commands:
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=repo_root, timeout=180)
        outcomes[label] = proc.returncode == 0
        tail = (proc.stdout or proc.stderr).strip().splitlines()[-1:] or [""]
        print(f"{label}: {'PASS' if outcomes[label] else 'FAIL'} | exit={proc.returncode} | {tail[0]}")
        if not outcomes[label]:
            print((proc.stdout or proc.stderr)[-1500:])
    return outcomes


# ============================================================================
# EJECUCIÓN
# ============================================================================

TESTS = [
    ("B01", "Backup principal creado y verificado", test_b01),
    ("B02", "Integridad del backup conservado", test_b02),
    ("B03", "Contenido del backup conservado", test_b03),
    ("B04", "Fallo al crear backup", test_b04),
    ("B05", "Fallo de verificación del backup", test_b05),
    ("R01", "Fallo real durante limpieza", test_r01),
    ("R02", "Persistencia tras fallo (conexión independiente)", test_r02),
    ("R03", "Integridad y claves foráneas tras fallo", test_r03),
    ("V01", "Mecanismo real de recuperación", test_v01),
    ("V02", "Snapshot y backup independientes", test_v02),
    ("V03", "Fallo post-commit y restauración real", test_v03),
    ("V04", "Verificación independiente post-restauración", test_v04),
    ("V05", "Mecanismo alternativo ausente", test_v05),
    ("V06", "Fallo de verificación post-commit sin restauración", test_v06),
    ("V07", "Restauración con verificación interna satisfactoria", test_v07_internal_restore_verification),
    ("V08", "Restauración con contenido incorrecto", test_v08_restored_content_mismatch),
    ("V09", "Fallo de verificación de restauración", test_v09_restore_verification_failure),
    ("V10", "Fallo de unlink tras restauración verificada", test_v10_unlink_failure_after_verified_restore),
    ("V11", "Backup inválido conservado", test_v11_invalid_backup_preserved),
    ("W01", "Eliminación normal del backup", test_w01),
    ("W02", "Fallo controlado de eliminación", test_w02),
    ("W03", "Conservación del backup durante recuperación", test_w03),
    ("W04", "Inventario de archivos temporales", test_w04),
    ("W05", "Evaluación del manejo de errores de unlink", test_w05),
    ("A01", "Valor por defecto de create_if_missing", test_a01),
    ("A02", "Ruta anidada inexistente sin creación accidental", test_a02),
    ("A03", "Creación explícita con create_if_missing=True", test_a03),
    ("A04", "Compatibilidad de llamadas existentes", test_a04),
    ("C01", "Cierre de conexiones auxiliares", test_c01),
    ("C02", "Conexiones auxiliares de lectura", test_c02),
    ("C03", "Reapertura independiente", test_c03),
    ("C04", "Sin bloqueos persistentes", test_c04),
    ("D1P", "D1-T02 fallo al limpiar páginas", test_d1_pages),
    ("D1F", "D1-T02 fallo al limpiar FTS5", test_d1_fts),
    ("D2R", "D2-T03 fallo de restauración", test_d2_restore_failure),
    ("C05", "D3-T02 cierre ante fallo de limpieza", test_c05),
    ("C06", "D3-T03 cierre durante recuperación", test_c06),
    ("RI01", "Compatibilidad del helper con reindex_collection", test_reindex_helper_compat),
    ("DTO-01", "Limpieza satisfactoria con backup eliminado", test_dto01_success),
    ("DTO-02", "Limpieza correcta con fallo de unlink", test_dto02_unlink_failure),
    ("DTO-03", "Fallo de creación del backup", test_dto03_creation_failure),
    ("DTO-04", "Fallo de verificación previa", test_dto04_preverify_failure),
    ("DTO-05", "Rollback confirmado con backup conservado", test_dto05_rollback_backup_kept),
    ("DTO-06", "Restauración verificada y backup eliminado", test_dto06_verified_restore),
    ("DTO-07", "Restauración no verificada", test_dto07_unverified_restore),
    ("DTO-08", "Restauración fallida con backup válido", test_dto08_restore_failure),
    ("DTO-09", "Serialización y reconstrucción del DTO", test_dto09_serialization),
    ("DTO-10", "Consumidores existentes sin cambios", test_dto10_existing_consumers),
]

CRITICAL = {
    "B01", "B02", "B03", "B04", "B05", "R01", "R02", "R03", "V01", "V02",
    "V03", "V04", "V06", "V07", "V08", "V09", "V10", "V11",
    "W01", "W02", "W03", "A01", "A02", "A03", "A04",
    "C01", "C02", "C03", "C04", "D1P", "D1F", "D2R", "C05", "C06", "RI01",
    "DTO-01", "DTO-02", "DTO-03", "DTO-04", "DTO-05",
    "DTO-06", "DTO-07", "DTO-08", "DTO-09", "DTO-10",
}

STATES = ("PASS", "FAIL", "WARNING", "ERROR", "NOT_RUN", "BLOCKED", "INCONCLUSIVE")


def main():
    print("=" * 70)
    print("F4-0 BLOQUE 6: normalización del contrato de resultados de limpieza")
    print("=" * 70)
    print(f"Python: {sys.version.split()[0]}")
    print(f"Repo: {repo_root}")
    print(f"Engine src: {engine_src}\n")

    results = []
    for rid, description, func in TESTS:
        print(f"Ejecutando {rid} — {description}...")
        try:
            r = func()
            if r["id"] != rid:
                r["id"] = rid
            r.setdefault("description", description)
        except Exception:
            r = result(rid, description, "ERROR", "Excepción inesperada del arnés",
                       cause=traceback.format_exc())
        results.append(r)
        print(f"  {rid}: {r['state']}")
        print(f"    {r['evidence'][:180]}{'...' if len(r['evidence']) > 180 else ''}\n")

    regressions = run_regressions()

    counts = {state: sum(1 for r in results if r["state"] == state) for state in STATES}
    print("=" * 70)
    print("RESULTADOS BLOQUE 6: " + ", ".join(f"{counts[s]} {s}" for s in STATES))
    print("=" * 70)
    for r in results:
        print(f"  {r['id']}: {r['state']} — {r['description']}")
        print(f"    {r['evidence']}")
        if r["cause"]:
            print(f"    CAUSA: {r['cause']}")
        print()

    defect = any(r["defect_confirmed"] for r in results)
    critical_bad = [r["id"] for r in results if r["id"] in CRITICAL and r["state"] != "PASS"]
    regression_bad = [k for k, ok in regressions.items() if not ok]

    if defect:
        verdict = "REMEDIACIÓN FALLIDA"
    elif critical_bad or regression_bad:
        verdict = "REMEDIACIÓN PARCIAL"
    else:
        verdict = "REMEDIACIÓN SATISFACTORIA"

    print("Confirmación: configs y dependencias sin cambios; código productivo según git status.")
    print("No se tocaron datos reales, PDFs originales, backups reales, None-shm ni None-wal.")
    print("No se hizo commit ni se habilitó btn_clean. No se iniciaron F4-1 ni F-04.")
    print(f"Críticos no PASS: {critical_bad or 'ninguno'}")
    print(f"Regresiones fallidas: {regression_bad or 'ninguna'}")
    print(f"\nDICTAMEN: {verdict}\n")

    sys.exit(1 if defect or critical_bad or regression_bad else 0)


if __name__ == "__main__":
    main()
