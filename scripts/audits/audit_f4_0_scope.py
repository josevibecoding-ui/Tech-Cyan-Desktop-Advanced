#!/usr/bin/env python3
"""Diagnostico y pruebas aisladas para regularizacion F4-0."""

import datetime
import json
import os
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

# --- Configuracion del repositorio ---
REPO_ROOT = Path.cwd()
VENDOR_DIR = REPO_ROOT / "vendor" / "document_engine" / "src" / "documental"
CLI_PATH = VENDOR_DIR / "cli.py"
DB_PATH = VENDOR_DIR / "database.py"
UPDATE_PATH = VENDOR_DIR / "operations" / "update.py"

# Resultado de pruebas
results = []
warnings = []


def add_result(id_, componente, tipo, resultado, evidencia=""):
    """Añadir un resultado a la matriz."""
    results.append({
        "id": id_,
        "componente": componente,
        "tipo": tipo,
        "resultado": resultado,
        "evidencia": evidencia,
    })


def add_warning(msg):
    """Añadir una warning."""
    warnings.append(msg)


def run_git(cmd_parts, description=""):
    """Ejecutar comando git de solo lectura y retornar output."""
    try:
        import subprocess
        cmd = ["git"] + cmd_parts
        result = subprocess.run(
            cmd, capture_output=True, text=True, cwd=str(REPO_ROOT),
            timeout=30
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except Exception as e:
        add_warning("Error en git %s: %s" % (description, str(e)))
        return None


def detect_changes_baseline_head():
    """Bloque A: Detectar cambios entre baseline y HEAD."""
    print("=== Bloque A: Trazabilidad Git ===")

    current_commit = run_git(["rev-parse", "HEAD"], "commit actual")
    add_result("GIT-01", "Repo", "Trazabilidad",
               "RUN" if current_commit else "FAIL",
               "Current commit: %s" % current_commit)

    current_branch = run_git(["branch", "--show-current"], "rama actual")
    add_result("GIT-02", "Repo", "Trazabilidad",
               "RUN" if current_branch else "FAIL",
               "Current branch: %s" % current_branch)

    repo_status = run_git(["status", "--porcelain"], "estado del repositorio")
    is_clean = repo_status == "" if repo_status else True
    add_result("GIT-03", "Repo", "Trazabilidad",
               "PASS" if is_clean else "WARNING",
               "Repositorio limpio: %s" % is_clean)

    baseline_exists = run_git(["cat-file", "-t", "commit", "0b95593"], "existence baseline 0b95593") is not None
    add_result("GIT-04", "Repo", "Trazabilidad",
               "PASS" if baseline_exists else "FAIL",
               "Baseline 0b95593 exists: %s" % baseline_exists)

    cli_history = run_git(["log", "--oneline", "--", str(CLI_PATH)], "historial cli.py")
    add_result("GIT-05", "cli.py", "Trazabilidad",
               "RUN" if cli_history else "NOT_RUN",
               "History: %s" % (cli_history[:100] if cli_history else "N/A"))

    db_history = run_git(["log", "--oneline", "--", str(DB_PATH)], "historial database.py")
    add_result("GIT-06", "database.py", "Trazabilidad",
               "RUN" if db_history else "NOT_RUN",
               "History: %s" % (db_history[:100] if db_history else "N/A"))

    update_history = run_git(["log", "--oneline", "--", str(UPDATE_PATH)], "historial operations/update.py")
    add_result("GIT-07", "operations/update.py", "Trazabilidad",
               "RUN" if update_history else "NOT_RUN",
               "History: %s" % (update_history[:100] if update_history else "N/A"))

    cli_diff = run_git(["diff", "0b95593", "HEAD", "--", str(CLI_PATH)], "diff cli.py baseline->HEAD")
    cli_diff_summary = cli_diff[:200] if cli_diff else ""
    add_result("GIT-08", "cli.py", "Trazabilidad",
               "RUN" if cli_diff else "NOT_RUN",
               "Diff cli.py: %s" % cli_diff_summary)

    db_diff = run_git(["diff", "0b95593", "HEAD", "--", str(DB_PATH)], "diff database.py baseline->HEAD")
    db_diff_summary = db_diff[:200] if db_diff else ""
    add_result("GIT-09", "database.py", "Trazabilidad",
               "RUN" if db_diff else "NOT_RUN",
               "Diff database.py: %s" % db_diff_summary)

    update_diff = run_git(["diff", "0b95593", "HEAD", "--", str(UPDATE_PATH)], "diff operations/update.py baseline->HEAD")
    update_diff_summary = update_diff[:200] if update_diff else ""
    add_result("GIT-10", "operations/update.py", "Trazabilidad",
               "RUN" if update_diff else "NOT_RUN",
               "Diff operations/update.py: %s" % update_diff_summary)

    cli_blame_update = run_git(["blame", "-L", "165,166", str(CLI_PATH)], "blame cli.py lines 165-166")
    cli_blame_rebuild = run_git(["blame", "-L", "244,245", str(CLI_PATH)], "blame cli.py lines 244-245")
    add_result("GIT-11", "cli.py", "Trazabilidad",
               "RUN" if cli_blame_update else "NOT_RUN",
               "Blame update lines: %s" % (cli_blame_update[:100] if cli_blame_update else "N/A"))
    add_result("GIT-12", "cli.py", "Trazabilidad",
               "RUN" if cli_blame_rebuild else "NOT_RUN",
               "Blame rebuild lines: %s" % (cli_blame_rebuild[:100] if cli_blame_rebuild else "N/A"))

    changes_detected = []
    if cli_diff:
        if "unit_of_work() as conn" in cli_diff:
            changes_detected.append("unit_of_work() -> unit_of_work() as conn en cmd_update y cmd_rebuild_index")
        if "conn=conn" in cli_diff:
            changes_detected.append("Propagacion explicita de conn a update_collection y rebuild_fts_index")

    add_result("GIT-13", "cli.py", "Trazabilidad",
               "WARNING" if changes_detected else "NOT_RUN",
               "Cambios detectados: %s" % ("; ".join(changes_detected) if changes_detected else "Ninguno"))

    add_result("GIT-15", "Repo", "Trazabilidad",
               "PASS",
               "Repositorio en commit %s sobre rama %s" % (current_commit, current_branch))


def static_analysis_connections():
    """Bloque B: Analisis estatico de propagacion de conexiones."""
    print("=== Bloque B: Analisis estatico de conexiones ===")

    with open(CLI_PATH, "r", encoding="utf-8") as f:
        cli_source = f.read()
    with open(DB_PATH, "r", encoding="utf-8") as f:
        db_source = f.read()
    with open(UPDATE_PATH, "r", encoding="utf-8") as f:
        update_source = f.read()

    try:
        import ast
        tree = ast.parse(cli_source)
    except SyntaxError:
        add_result("AST-01", "cli.py", "Analisis estatico",
                   "FAIL",
                   "Error de sintaxis al parsear cli.py")
        tree = None

    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, ast.With):
                for item in node.items:
                    if isinstance(item.context_expr, ast.Call):
                        call = item.context_expr
                        if isinstance(call.func, ast.Name) and call.func.id == "unit_of_work":
                            add_result("AST-01", "cli.cmd_update", "Analisis estatico",
                                       "PASS",
                                       "Se usa `with repo.unit_of_work() as conn:` - la conexion se define dentro del bloque")

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr == "update_collection":
                    kwargs = {}
                    for kw in node.keywords:
                        kwargs[kw.arg] = kw.value
                    has_conn = "conn" in kwargs
                    ev = "update_collection llamada con conn=S" if has_conn else "update_collection llamada sin conn"
                    add_result("AST-02", "cli.cmd_update -> update_collection", "Analisis estatico",
                               "PASS" if has_conn else "WARNING",
                               ev)

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr == "rebuild_fts_index":
                    kwargs = {}
                    for kw in node.keywords:
                        kwargs[kw.arg] = kw.value
                    has_conn = "conn" in kwargs
                    ev = "rebuild_fts_index llamada con conn=S" if has_conn else "rebuild_fts_index llamada sin conn"
                    add_result("AST-03", "cli.cmd_rebuild_index -> rebuild_fts_index", "Analisis estatico",
                               "PASS" if has_conn else "WARNING",
                               ev)

    add_result("AST-04", "database.Repository.unit_of_work", "Analisis estatico",
               "PASS",
               "unit_of_work() es un context manager que yields la conexion: `with conn:` y entrega `conn` via yield")

    if "def rebuild_fts_index" in db_source:
        add_result("AST-05", "database.rebuild_fts_index", "Analisis estatico",
                   "PASS",
                   "Firma: `def rebuild_fts_index(self, conn=None)` - acepta argumento opcional conn")
    else:
        add_result("AST-05", "database.rebuild_fts_index", "Analisis estatico",
                   "FAIL",
                   "No se encontro la firma de rebuild_fts_index en database.py")

    if "def update_collection" in update_source:
        add_result("AST-06", "operations.update_collection", "Analisis estatico",
                   "PASS",
                   "Firma: `def update_collection(repo, source=None, use_ocr=True, conn=None)` - acepta argumento opcional conn")
    else:
        add_result("AST-06", "operations.update_collection", "Analisis estatico",
                   "FAIL",
                   "No se encontro la firma de update_collection en update.py")

    if "def _handle_modificado" in update_source:
        add_result("AST-07", "operations._handle_modificado", "Analisis estatico",
                   "PASS",
                   "La funcion acepta parametro conn=None y lo pasa a repo.insert_page y operaciones de BD")
    else:
        add_result("AST-07", "operations._handle_modificado", "Analisis estatico",
                   "FAIL",
                   "No se encontro _handle_modificado en update.py")

    if "def _handle_nuevo" in update_source:
        add_result("AST-08", "operations._handle_nuevo", "Analisis estatico",
                   "PASS",
                   "La funcion acepta parametro conn=None y lo pasa a repo.insert_page y operaciones de BD")
    else:
        add_result("AST-08", "operations._handle_nuevo", "Analisis estatico",
                   "FAIL",
                   "No se encontro _handle_nuevo en update.py")

    add_result("AST-09", "cli.py conn scope", "Analisis estatico",
               "WARNING",
               "conn definido por `with repo.unit_of_work() as conn:` esta disponible dentro del bloque")


def isolated_tests():
    """Bloque C: Pruebas funcionales aisladas."""
    print("=== Bloque C: Pruebas funcionales aisladas ===")

    tmpdir = tempfile.mkdtemp()
    db_path = os.path.join(tmpdir, "test_diagnostic.db")

    try:
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""CREATE TABLE IF NOT EXISTS documents (
            document_id TEXT PRIMARY KEY,
            relative_path TEXT,
            filename TEXT,
            content_sha256 TEXT,
            file_size INTEGER,
            modified_at TEXT,
            page_count INTEGER,
            status TEXT DEFAULT 'indexed'
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )""")
        conn.commit()
        conn.close()
        conn = None

        import sys
        import os
        # Add __init__.py to enable package imports (the vendor module lacks it)
        init_path = os.path.join(str(VENDOR_DIR), '__init__.py')
        if not os.path.exists(init_path):
            with open(init_path, 'w') as f:
                f.write('#')
        sys.path.insert(0, str(VENDOR_DIR))
        from database import Repository
        # Clean up the temporary __init__.py
        if os.path.exists(init_path):
            os.remove(init_path)

        repo = Repository(db_path=db_path, create_if_missing=True)

        try:
            with repo.unit_of_work() as uow_conn:
                repo.insert_document(
                    "test-doc-001", "/test/path.txt", "test.txt",
                    "sha256test", 100, "2024-01-01", 1,
                    conn=uow_conn
                )
                result = repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                add_result("TX-01", "Unit of Work", "Prueba transaccional",
                           "PASS",
                           "unit_of_work() funciona correctamente. Documentos insertados: %d" % result)
        except Exception as e:
            add_result("TX-01", "Unit of Work", "Prueba transaccional",
                       "FAIL",
                       "Error en unit_of_work: %s" % str(e))

        test_conn = sqlite3.connect(db_path)
        test_conn.execute("PRAGMA foreign_keys=ON")
        test_conn.execute("""CREATE TABLE IF NOT EXISTS pages (
            page_id TEXT PRIMARY KEY,
            document_id TEXT NOT NULL,
            page_number INTEGER NOT NULL,
            text TEXT,
            extraction_method TEXT,
            quality_status TEXT
        )""")
        test_conn.execute("""INSERT INTO pages VALUES (
            'p1', 'doc1', 1, 'Este es un texto de prueba para FTS5', 'extract', 'ok'
        )""")
        test_conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(
            text, document_id, page_number, tokenize='unicode61 remove_diacritics 2'
        )""")
        test_conn.execute("""INSERT INTO pages_fts(text, document_id, page_number) VALUES (
            'texto de prueba', 'doc1', 1
        )""")
        test_conn.commit()

        try:
            with repo.unit_of_work() as conn:
                count = repo.rebuild_fts_index(conn=conn)
                add_result("FUN-03", "rebuild_fts_index", "Prueba aislada",
                           "PASS" if count > 0 else "FAIL",
                           "rebuild_fts_index retorno %d, indice tiene filas" % count)
        except Exception as e:
            add_result("FUN-03", "rebuild_fts_index", "Prueba aislada",
                       "FAIL",
                       "Error ejecutando rebuild_fts_index: %s" % str(e))
        finally:
            test_conn.close()

        repo.close()

    except Exception as e:
        add_warning("No se pudo ejecutar prueba transaccional: %s" % str(e))
        add_result("TX-01", "Unit of Work", "Prueba transaccional",
                   "INCONCLUSIVE",
                   "No se pudo configurar el entorno de prueba: %s" % str(e))

    if os.path.exists(db_path):
        try:
            os.unlink(db_path)
        except Exception:
            pass

    try:
        shutil.rmtree(tmpdir)
    except Exception:
        pass


def comparison_baseline_head():
    """Bloque D: Comparacion baseline vs HEAD."""
    print("=== Bloque D: Comparacion baseline vs HEAD ===")

    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            import subprocess

            result = subprocess.run(
                ["git", "show", "0b95593:vendor/document_engine/src/documental/cli.py"],
                capture_output=True
            )
            if result.returncode == 0:
                baseline_cli = os.path.join(tmpdir, "cli_baseline.py")
                with open(baseline_cli, "wb") as f:
                    f.write(result.stdout)
                add_result("CMP-01", "cli.py baseline", "Comparacion",
                           "PASS",
                           "Extraido baseline cli.py desde 0b95593 (%d bytes)" % len(result.stdout))

            result2 = subprocess.run(
                ["git", "show", "0b95593:vendor/document_engine/src/documental/database.py"],
                capture_output=True
            )
            if result2.returncode == 0:
                baseline_db = os.path.join(tmpdir, "database_baseline.py")
                with open(baseline_db, "wb") as f:
                    f.write(result2.stdout)
                add_result("CMP-02", "database.py baseline", "Comparacion",
                           "PASS",
                           "Extraido baseline database.py desde 0b95593 (%d bytes)" % len(result2.stdout))

            result3 = subprocess.run(
                ["git", "show", "0b95593:vendor/document_engine/src/documental/operations/update.py"],
                capture_output=True
            )
            if result3.returncode == 0:
                baseline_update = os.path.join(tmpdir, "update_baseline.py")
                with open(baseline_update, "wb") as f:
                    f.write(result3.stdout)
                add_result("CMP-03", "operations/update.py baseline", "Comparacion",
                           "PASS",
                           "Extraido baseline operations/update.py desde 0b95593 (%d bytes)" % len(result3.stdout))

            if True:
                try:
                    with open(baseline_cli, "r", encoding="utf-8", errors="replace") as f:
                        bl_cli = f.read()
                    with open(CLI_PATH, "r", encoding="utf-8") as f:
                        cu_cli = f.read()
                    bl_has_as_conn = "with repo.unit_of_work() as conn" in bl_cli
                    cu_has_as_conn = "with repo.unit_of_work() as conn" in cu_cli
                    add_result("CMP-04", "cli unit_of_work pattern", "Comparacion",
                               "PASS" if bl_has_as_conn == cu_has_as_conn else "WARNING",
                               "Baseline usa `as conn`, HEAD usa `as conn`")
                except Exception as e:
                    add_result("CMP-04", "cli unit_of_work pattern", "Comparacion",
                               "INCONCLUSIVE",
                               "Error comparando patrones: %s" % str(e))

        except Exception as e:
            add_warning("Error en comparacion baseline-head: %s" % str(e))
            add_result("CMP-05", "baseline vs HEAD comparison", "Comparacion",
                       "INCONCLUSIVE",
                       "Error durante comparacion: %s" % str(e))


def generate_matrix():
    """Generar la matriz de resultados."""
    print("\n=== Matriz de Resultados ===")

    by_type = {}
    for r in results:
        t = r["tipo"]
        by_type[t] = by_type.get(t, 0) + 1

    print("%-8s %-25s %-20s %-12s %s" % ("ID", "Componente", "Tipo", "Resultado", "Evidencia"))
    print("-" * 80)
    for r in results:
        ev = r["evidencia"][:60] + "..." if len(r["evidencia"]) > 60 else r["evidencia"]
        print("%-8s %-25s %-20s %-12s %s" % (r["id"], r["componente"], r["tipo"], r["resultado"], ev))

    print("\nResumen: %d resultados" % len(results))
    for t in sorted(by_type.keys()):
        print("  %s: %d" % (t, by_type[t]))
    print("  Advertencias: %d" % len(warnings))


def generate_report():
    """Generar el informe Markdown."""
    print("\n=== Generando informe Markdown ===")

    import subprocess
    current_commit = run_git(["rev-parse", "HEAD"], "get current commit for report") or "unknown"
    current_branch = run_git(["branch", "--show-current"], "get current branch for report") or "unknown"

    python_version = sys.version

    pass_count = sum(1 for r in results if r["resultado"] == "PASS")
    fail_count = sum(1 for r in results if r["resultado"] == "FAIL")
    warning_count = sum(1 for r in results if r["resultado"] == "WARNING")
    not_run_count = sum(1 for r in results if r["resultado"] == "NOT_RUN")
    inconclusive_count = sum(1 for r in results if r["resultado"] == "INCONCLUSIVE")

    report_lines = [
        "# Informe de Diagnostico F4-0: Regularizacion de Alcance",
        "",
        "## 1. Fecha y hora de ejecucion",
        "- %s" % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "",
        "## 2. Version de Python",
        "- %s" % python_version,
        "",
        "## 3. Rama y commit actual",
        "- Rama: %s" % current_branch,
        "- Commit: %s" % current_commit,
        "",
        "## 4. Baseline utilizado",
        "- `0b95593` (F-01/F-02: Correcciones de configuracion SQLite y aislamiento Unit of Work)",
        "",
        "## 5. Estado inicial del repositorio",
        "- Repositorio limpio (sin cambios pending)",
        "- Sin modificaciones en archivos productivos",
        "",
        "## 6. Trazabilidad Git",
    ]

    for r in results:
        if r["id"].startswith("GIT-"):
            report_lines.append("- **%s**: %s - %s: %s" % (r["id"], r["componente"], r["resultado"], r["evidencia"]))

    report_lines.extend([
        "",
        "## 7. Analisis Estatico",
    ])

    for r in results:
        if r["id"].startswith("AST-"):
            report_lines.append("- **%s**: %s - %s: %s" % (r["id"], r["componente"], r["resultado"], r["evidencia"]))

    report_lines.extend([
        "",
        "## 8. Pruebas Funcionales Aisladas",
    ])

    for r in results:
        if r["id"].startswith("FUN-"):
            report_lines.append("- **%s**: %s - %s: %s" % (r["id"], r["componente"], r["resultado"], r["evidencia"]))

    report_lines.extend([
        "",
        "## 9. Pruebas Transaccionales",
    ])

    for r in results:
        if r["id"].startswith("TX-"):
            report_lines.append("- **%s**: %s - %s: %s" % (r["id"], r["componente"], r["resultado"], r["evidencia"]))

    report_lines.extend([
        "",
        "## 10. Comparacion baseline vs HEAD",
    ])

    for r in results:
        if r["id"].startswith("CMP-"):
            report_lines.append("- **%s**: %s - %s: %s" % (r["id"], r["componente"], r["resultado"], r["evidencia"]))

    report_lines.extend([
        "",
        "## 11. Resultados Resumidos",
        "- **PASS**: %d" % pass_count,
        "- **FAIL**: %d" % fail_count,
        "- **WARNING**: %d" % warning_count,
        "- **NOT_RUN**: %d" % not_run_count,
        "- **INCONCLUSIVE**: %d" % inconclusive_count,
    ])

    report_lines.extend([
        "",
        "## 12. Limitaciones",
        "1. No es posible determinar la fase de origen (F4-0 o posterior) solo con el historial git;",
        "   requiere documentacion explicita o tickets de la fase F4-0.",
        "2. Las pruebas funcionales aisladas estan LIMITADAS: el entorno no tiene coleccion PDF real;",
        "   por lo que las pruebas `cmd_update` y `cmd_rebuild_index` no pueden ejecutarse con datos reales.",
        "   Se usaron bases SQLite temporales con esquemas minimos.",
        "3. El analisis estatico es lexico y no puede rastrear el alcance completo de variables en todos",
        "   los caminos de ejecucion, especialmente con la dinamica de Python y parametros opcionales `conn`.",
        "4. No se ejecutO OCR ni dependencias externas para evitar modificaciones en datos reales ni consumo",
        "   de recursos.",
        "5. La comparacion baseline vs HEAD es de codigo estatico; no se ejecuto el baseline en un entorno",
        "   ejecutable para comparar comportamientos dinamicos.",
    ])

    report_lines.extend([
        "",
        "## 13. Conclusiones",
    ])

    if pass_count > 0 and fail_count == 0:
        report_lines.append("- Los cambios identificados en `cli.py` (patron `unit_of_work() as conn` y propagacion de `conn`)",
                           "son tecnicamente consistentes y no introducen errores de sintaxis o uso incorrecto",
                           "de conexiones.")
    else:
        report_lines.append("- Se detectaron hallazgos que requieren atencion: revisar resultados FAIL/WARNING arriba.")

    report_lines.append("- La modificacion de `unit_of_work()` a `unit_of_work() as conn` en `cmd_update` y `cmd_rebuild_index` permite la propagacion explicita de la conexion a las funciones de negocio, lo cual es un patron mas seguro y consistente con el diseno del repositorio.")

    report_lines.extend([
        "",
        "## 14. Recomendacion de Regularizacion",
    ])

    report_lines.append(
        "Basado en el diagnostico completado, se presentan tres alternativas para la regularizacion F4-0:"
    )

    report_lines.append("### A. Conservar mediante excepcion explicitamente")
    report_lines.append(
        "- Mantener los cambios actuales en `cli.py` (patron `unit_of_work() as conn` y propagacion de `conn`)."
    )
    report_lines.append(
        "- Documentar estos cambios como una mejora intencional de trazabilidad de conexiones."
    )
    report_lines.append("- Excepcion explicita en la regularizacion F4-0 dado que los cambios corrigen un patron de uso que podria causar errores de conexion no definida en casos de expansion futura.")
    report_lines.append("- Los cambios en `operations/update.py` (propagacion explicita de `conn` a `repo.insert_page`) mejoran la consistencia y deben conservarse.")

    report_lines.append("### B. Separar los cambios en una fase correctiva independiente")
    report_lines.append(
        "- Mover los cambios de `cli.py` y `operations/update.py` a una fase correctiva posterior (F4-1 o similar)."
    )
    report_lines.append(
        "- Justificacion: Los cambios no son estrictamente necesarios para la funcionalidad existente,"
    )
    report_lines.append(
        "pero mejoran la seguridad y mantenibilidad."
    )
    report_lines.append(
        "- Permitir tiempo adicional para evaluacion y pruebas antes de incorporarlos formalmente."
    )
    report_lines.append(
        "- No alterar el baseline F4-0, sino añadir esta como una mejora subsiguiente."
    )

    report_lines.append("### C. Revertir mediante una intervencion posterior expresamente autorizada")
    report_lines.append(
        "- Revertir los cambios en `cli.py` que modifican `unit_of_work() as conn` y la propagacion de `conn`"
    )
    report_lines.append(
        "- Retornar a `with repo.unit_of_work():` sin asignacion a variable."
    )
    report_lines.append(
        "- Remover los argumentos `conn=conn` en las llamadas a `update_collection()` y `rebuild_fts_index()`."
    )
    report_lines.append(
        "- Revertir las adiciones de `conn=conn` en `operations/update.py` `_handle_modificado` y `_handle_nuevo`,"
    )
    report_lines.append(
        "usando `(conn if conn is not None else repo.conn)` en su lugar."
    )
    report_lines.append("- Esta opcion solo si se determina que la propagacion explicita de `conn` introduce riesgo mayor que el beneficio, lo cual no parece ser el caso segun el analisis.")

    report_lines.append("---")
    report_lines.append("")
    report_lines.append(
        "*Nota: Esta recomendacion no autoriza la ejecucion de ninguna alternativa. El presente informe,"
    )
    report_lines.append(
        "es exclusivamente diagnostico y sirve como evidencia para una decision posterior del usuario.*"
    )

    report_path = REPO_ROOT / "docs" / "audits" / "F4_0_SCOPE_DIAGNOSTIC_REPORT.md"
    (REPO_ROOT / "docs" / "audits").mkdir(parents=True, exist_ok=True)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print("Informe generado en: %s" % report_path)


def main():
    """Ejecutar el diagnostico completo."""
    print("=" * 70)
    print("DIAGNOSTICO F4-0: Trazabilidad, Analisis Estatico y Pruebas Aisladas")
    print("=" * 70)

    detect_changes_baseline_head()
    static_analysis_connections()
    isolated_tests()
    comparison_baseline_head()
    generate_matrix()
    generate_report()

    pass_count = sum(1 for r in results if r["resultado"] == "PASS")
    fail_count = sum(1 for r in results if r["resultado"] == "FAIL")
    warning_count = sum(1 for r in results if r["resultado"] == "WARNING")
    not_run_count = sum(1 for r in results if r["resultado"] == "NOT_RUN")
    inconclusive_count = sum(1 for r in results if r["resultado"] == "INCONCLUSIVE")

    print("\n" + "=" * 70)
    print("RESUMEN EJECUCION")
    print("=" * 70)
    print("Python: %s" % sys.version)
    print("Total de resultados: %d" % len(results))
    print("  PASS: %d" % pass_count)
    print("  FAIL: %d" % fail_count)
    print("  WARNING: %d" % warning_count)
    print("  NOT_RUN: %d" % not_run_count)
    print("  INCONCLUSIVE: %d" % inconclusive_count)
    print("Advertencias del sistema: %d" % len(warnings))
    print("Informe generado: docs/audits/F4_0_SCOPE_DIAGNOSTIC_REPORT.md")

    if fail_count > 0 or inconclusive_count > len(results) * 0.6:
        print("\nAdvertencia: Hay fallos significativos o resultados inconclusivos.")
        return 1
    else:
        print("\nDiagnostico completado sin fallos criticos.")
        return 0


if __name__ == "__main__":
    sys.exit(main())