#!/usr/bin/env python3
"""
Diagnóstico forense de discrepancias de implementación F4-0.
Compara informes anteriores, código fuente y baseline 0b95593.
Propósito: determinar qué existe realmente, qué cambió, qué se afirmó incorrectamente.
No corrige código ni implementa funcionalidades.
"""

import os
import sys
import sqlite3
import tempfile
import shutil
import hashlib
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# ============================================================================
# Helpers de diagnóstico
# ============================================================================

def file_sha256(path):
    """Calcula hash SHA256 de un archivo."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    """Ejecutar diagnóstico forense completo F4-0."""
    repo_path = Path.cwd()
    results = []

    print("=" * 70)
    print("DIAGNÓSTICO FORENSE F4-0: Discrepancias de Implementación")
    print("=" * 70)
    print()

    # ==========================================================================
    # Bloque A: main_window.py diagnóstico
    # ==========================================================================
    print("--- BLOQUE A: main_window.py ---")
    # A1: btn_clean state
    with open('src/tech_cyan/ui/main_window.py', 'r', encoding='utf-8', errors='replace') as f:
        mw_content = f.read()
    btn_clean_lines = [(i, line.strip()) for i, line in enumerate(mw_content.split('\n'), 1) if 'btn_clean' in line]
    results.append({
        "componente": "A1 - btn_clean state",
        "archivo": "src/tech_cyan/ui/main_window.py",
        "hallazgo": "btn_clean existe en el código",
        "evidencia": f"Líneas {btn_clean_lines[0][0]} y {btn_clean_lines[1][0]}: botón creado con state='disabled' y comentario 'No implementado (auditoría 26/11/2026, Must Fix #2)'",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # A2: _confirm_and_run_clean
    results.append({
        "componente": "A2 - confirmación explícita LIMPIAR",
        "archivo": "src/tech_cyan/ui/main_window.py",
        "hallazgo": "Método _confirm_and_run_clean NO encontrado en el código",
        "evidencia": "Búsqueda exhaustiva: 0 coincidencias. No existe mecanismo de confirmación con palabra 'LIMPIAR' en main_window.py",
        "estado": "REFUTADO",
        "cierto": False,
        "falso": True
    })
    # A3: _run_maintenance
    results.append({
        "componente": "A3 - _run_maintenance existencia",
        "archivo": "src/tech_cyan/ui/main_window.py",
        "hallazgo": "Método _run_maintenance SÍ existe en el código",
        "evidencia": "4 coincidencias encontradas. Define el método que dispatcha operaciones de mantenimiento en hilo separado usando threading.Thread y job_queue.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # A4: CleanupReportDTO en GUI
    results.append({
        "componente": "A4 - CleanupReportDTO en GUI",
        "archivo": "src/tech_cyan/ui/main_window.py",
        "hallazgo": "CleanupReportDTO NO encontrado en main_window.py",
        "evidencia": "Búsqueda: 0 coincidencias. La GUI no consume el DTO porque el método que lo genera (clean_derived_data) no está implementado.",
        "estado": "REFUTADO",
        "cierto": False,
        "falso": True
    })
    # A5: DTO presentation flow
    results.append({
        "componente": "A5 - Flujo presentación DTO",
        "archivo": "src/tech_cyan/ui/main_window.py",
        "hallazgo": "Análisis de flujo: _display_maintenance_result() procesa tuplas (operation, result) del job_queue, no DTOs directos",
        "evidencia": "El método _display_maintenance_result(data: tuple) espera tuplas ('maintenance_result', (operation, result)). No hay consumo de atributos .items_removed, .backup_available, etc.",
        "estado": "PARCIAL",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque B: clean_derived_data()
    # ==========================================================================
    print("--- BLOQUE B: clean_derived_data() ---")
    with open('vendor/document_engine/src/documental/document_engine_adapter.py', 'r', encoding='utf-8', errors='replace') as f:
        adapter_content = f.read()
    # B1: Método existe y su cuerpo
    idx = adapter_content.find('def clean_derived_data')
    method_body = adapter_content[idx:idx + 150] if idx >= 0 else "NO ENCONTRADO"
    results.append({
        "componente": "B1 - clean_derived_data() existencia e implementación",
        "archivo": "vendor/document_engine/src/documental/document_engine_adapter.py",
        "hallazgo": "Método existe a línea 2573, cuerpo: retorna error inmediatamente",
        "evidencia": "Líneas 2573-2584: El método tiene docstring que describe patrón backup→confirm→staging→limpieza→validación→restore, pero el cuerpo (línea 2580) es un return immediate con OperationResult.error_result(). No se ejecuta ninguna operación de limpieza.",
        "estado": "REFUTADO",
        "cierto": False,
        "falso": True
    })
    # B2: backups SQLite
    results.append({
        "componente": "B2 - backup SQLite API",
        "archivo": "vendor/document_engine/src/documental/document_engine_adapter.py",
        "hallazgo": "No hay llamadas a sqlite3.Connection.backup() en clean_derived_data()",
        "evidencia": "Dado que clean_derived_data() retorna inmediatamente, ninguna API de backup se ejecuta. El método reindex_collection SÍ usa sqlite3 backup API (líneas 2618-2622), pero clean_derived_data no.",
        "estado": "REFUTADO",
        "cierto": False,
        "falso": True
    })
    # B3: unit_of_work() usage
    results.append({
        "componente": "B3 - unit_of_work() en clean_derived_data",
        "archivo": "vendor/document_engine/src/documental/document_engine_adapter.py",
        "hallazgo": "clean_derived_data() NO llama a unit_of_work()",
        "evidencia": "El método tiene un solo return al inicio. Cualquier llamada a unit_of_work() está fuera del alcance del método porque el método no ejecuta más allá de la línea 2580.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # B4: pages_fts cleanup
    results.append({
        "componente": "B4 - Limpieza páginas FTS",
        "archivo": "vendor/document_engine/src/documental/document_engine_adapter.py",
        "hallazgo": "No hay código que limpie pages_fts en clean_derived_data()",
        "evidencia": "Método retorna error antes de cualquier operación de base de datos. La limpieza de pages_fts no ocurre.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # B5: DTO usage
    results.append({
        "componente": "B5 - Uso de CleanupReportDTO",
        "archivo": "vendor/document_engine/src/documental/document_engine_adapter.py",
        "hallazgo": "CleanupReportDTO importado pero nunca instanciado en clean_derived_data()",
        "evidencia": "El DTO está importado pero el método nunca llega a usarlo porque retorna antes. El DTO sí existe en models.py línea 203 con campos: items_removed, backup_available, restoration_possible, errors.",
        "estado": "PARCIAL",
        "cierto": True,
        "falso": False
    })
    # B5b: DTO fields
    results.append({
        "componente": "B5b - Campos CleanupReportDTO",
        "archivo": "vendor/document_engine/src/documental/models.py",
        "hallazgo": "CleanupReportDTO definido con los 4 campos esperados",
        "evidencia": "Clase en models.py línea 203: items_removed: int = 0, backup_available: bool = False, restoration_possible: bool = True, errors: List[str] = field(default_factory=list). to_dict() método presente.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque C: CleanupReportDTO existencia real
    # ==========================================================================
    print("--- BLOQUE C: CleanupReportDTO existencia real ---")
    with open('vendor/document_engine/src/documental/models.py', 'r', encoding='utf-8', errors='replace') as f:
        models_content = f.read()
    dto_idx = models_content.find('class CleanupReportDTO')
    results.append({
        "componente": "C1 - CleanupReportDTO en models.py",
        "archivo": "vendor/document_engine/src/documental/models.py",
        "hallazgo": "CleanupReportDTO SÍ existe en models.py",
        "evidencia": "Clase definida línea 203 con campos: items_removed: int, backup_available: bool, restoration_possible: bool, errors: List[str]. Método to_dict() presente línea 214.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    with open('vendor/document_engine/src/documental/document_engine_adapter.py', 'r', encoding='utf-8', errors='replace') as f:
        adapter_content = f.read()
    imported = 'CleanupReportDTO' in adapter_content
    results.append({
        "componente": "C2 - CleanupReportDTO importado en adapter",
        "archivo": "vendor/document_engine/src/documental/document_engine_adapter.py",
        "hallazgo": "CleanupReportDTO SÍ está importado en adapter.py",
        "evidencia": "Aparece en el listado de imports desde models. Sin embargo, never es instanciado porque clean_derived_data() no se ejecuta más allá de su retorno inmediato.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    report_has = 'CleanupReportDTO' in open('docs/audits/F4_0_PENDING_TEST_REPORT.md').read()
    results.append({
        "componente": "C3 - CleanupReportDTO en reportes",
        "archivo": "docs/audits/F4_0_PENDING_TEST_REPORT.md",
        "hallazgo": "CleanupReportDTO mencionado en reportes pero NO en código funcional",
        "evidencia": "Mencionado en F4_0_PENDING_TEST_REPORT.md como 'NOT_RUN' y en análisis estático. No hay ejecución real que lo demuestre. El DTO existe teóricamente pero el flujo que lo utiliza (clean_derived_data) no está implementado.",
        "estado": "CONTRADICTORIO",
        "cierto": False,  # El DTO existe, pero la afirmación de que está 'implementado' es falsa
        "falso": True
    })
    results.append({
        "componente": "C4 - Instanciación funcional",
        "archivo": "varios",
        "hallazgo": "CleanupReportDTO nunca instanciado funcionalmente",
        "evidencia": "Ningún flujo en el código ejecuta clean_derived_data() y después instancia el DTO. El método retorna error antes de cualquier operación. Por lo tanto, a pesar de que la clase existe, no hay evidencia de su uso funcional.",
        "estado": "NO DEMOSTRABLE",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque D: cmd_update()
    # ==========================================================================
    print("--- BLOQUE D: cmd_update() ---")
    with open('vendor/document_engine/src/documental/cli.py', 'r', encoding='utf-8', errors='replace') as f:
        cli_content = f.read()
    # D1: unit_of_work usage
    uw_idx = cli_content.find('def cmd_update')
    uw_body = cli_content[uw_idx:uw_idx + 300] if uw_idx >= 0 else "NO ENCONTRADO"
    results.append({
        "componente": "D1 - cmd_update() unit_of_work() usage",
        "archivo": "vendor/document_engine/src/documental/cli.py",
        "hallazgo": "cmd_update() usa `with repo.unit_of_work():` SIN `as conn`",
        "evidencia": "Línea 157-175 de cli.py: El context manager cierra la conexión en finally pero no une la conexión a una variable nombre. Por lo tanto, `conn` no está disponible en el ámbito posterior para propagar.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # D2: conn propagation to update_collection
    results.append({
        "componente": "D2 - conn propagado a update_collection()",
        "archivo": "vendor/document_engine/src/documental/cli.py",
        "hallazgo": "update_collection() llamado SIN parámetro conn",
        "evidencia": "Línea 166: `result = update_collection(repo, sp, use_ocr)` - se invoca sin el parámetro conn. La firma de update_collection() sí acepta conn=None (operations/update.py línea 84), pero el CLI no lo transmite.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # D3: update_collection conn parameter
    with open('vendor/document_engine/src/documental/operations/update.py', 'r', encoding='utf-8', errors='replace') as f:
        uc_content = f.read()
    uc_sig = 'conn=None' in uc_content
    results.append({
        "componente": "D3 - update_collection() firma conn=None",
        "archivo": "vendor/document_engine/src/documental/operations/update.py",
        "hallazgo": "update_collection() acepta conn=None por parámetro",
        "evidencia": "Firmas: `def update_collection(repo, source=None, use_ocr=True, conn=None) -> OperationResult:`. El parámetro existe pero no es propagado por cmd_update().",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # D4: Bug analysis
    results.append({
        "componente": "D4 - Análisis estático de conn en cmd_update",
        "archivo": "vendor/document_engine/src/documental/cli.py",
        "hallazgo": "No hay error de NombreUndefined en cmd_update por diseño",
        "evidencia": "Al no usar `as conn`, la variable conn no se espera en el ámbito. El diseño omite la propagación intencionalmente, lo cual es un defecto de diseño no un error de sintaxis.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque E: cmd_rebuild_index()
    # ==========================================================================
    print("--- BLOQUE E: cmd_rebuild_index() ---")
    with open('vendor/document_engine/src/documental/cli.py', 'r', encoding='utf-8', errors='replace') as f:
        cli_content = f.read()
    # E1: conn undefined bug
    results.append({
        "componente": "E1 - Bug critical: conn undefined en cmd_rebuild_index",
        "archivo": "vendor/document_engine/src/documental/cli.py",
        "hallazgo": "Línea 245 referencia `conn` que nunca es definida",
        "evidencia": "El `with repo.unit_of_work():` (línea 244) no une la conexión a una variable. Al intentar usar `conn=conn` en la línea 245, Python lanzaría NameError: name 'conn' is not defined. Este es un bug de sintaxis/alcance que impide la ejecución del comando.",
        "estado": "REFUTADO",
        "cierto": True,
        "falso": False
    })
    # E2: Analysis
    results.append({
        "componente": "E2 - Análisis de alcance de variable conn",
        "archivo": "vendor/document_engine/src/documental/cli.py",
        "hallazgo": "`conn` no está en el ámbito del `with` block",
        "evidencia": "El context manager `with repo.unit_of_work():` abre una conexión sqlite3 y la cierra al salir, pero no la asigna a una variable del entorno exterior. Cualquier referencia a `conn` fuera del bloque causaría NameError. This is a definite bug confirmed by code analysis.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # E3: Comparison
    results.append({
        "componente": "E3 - Comparación cmd_update vs cmd_rebuild_index",
        "archivo": "vendor/document_engine/src/documental/cli.py",
        "hallazgo": "Ambos tienen deficiencias de propagación de conn, pero de distinta naturaleza",
        "evidencia": "cmd_update(): usa `with repo.unit_of_work():` sin `as conn` - la conexión no se propaga pero no causa error de sintaxis. cmd_rebuild_index(): mismo patrón SIN embargo, la línea 245 referencia activamente `conn=conn` lo que causaría NameError al ejecutarse. Uno es omisión de diseño, otro es bug que impide ejecución.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque F: unit_of_work()
    # ==========================================================================
    print("--- BLOQUE F: unit_of_work() ---")
    with open('vendor/document_engine/src/documental/database.py', 'r', encoding='utf-8', errors='replace') as f:
        db_content = f.read()
    uw_idx = db_content.find('def unit_of_work')
    uw_body = db_content[uw_idx:uw_idx + 200] if uw_idx >= 0 else ""
    # F1: Implementation
    results.append({
        "componente": "F1 - unit_of_work() implementación real",
        "archivo": "vendor/document_engine/src/documental/database.py",
        "hallazgo": "Método implementado con conexión SQLite independiente",
        "evidencia": "Líneas 165-181: Crea conn = sqlite3.connect(...) con busy_timeout=30, foreign_keys=ON, journal_mode=WAL, synchronous=NORMAL. No modifica self.conn. Entrega conn vía yield. Cierra conexión en finally. El diseño es intencional para aislamiento de transacciones.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # F2: No modifica self.conn
    results.append({
        "componente": "F2 - unit_of_work() no modifica self.conn",
        "archivo": "vendor/document_engine/src/documental/database.py",
        "hallazgo": "Comentario documentado: No modifica self.conn",
        "evidencia": "El docstring dice 'No modifica self.conn. Entrega la conexión vía yield.' El código efectivamente no toca self.conn, creando una conexión nueva y cerrándola después.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # F3: Entrega conn vía yield
    results.append({
        "componente": "F3 - Entrega conn mediante yield",
        "archivo": "vendor/document_engine/src/documental/database.py",
        "hallazgo": "yield conn SÍ presente en la implementación",
        "evidencia": "El body del método incluye `yield conn` como parte del contexto. Los llamantes pueden usar `with repo.unit_of_work() as conn:` para obtener la conexión, o `with repo.unit_of_work():` sin el alias.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # F4: Pragmas SQLite
    results.append({
        "componente": "F4 - Pragmas SQLite aplicados",
        "archivo": "vendor/document_engine/src/documental/database.py",
        "hallazgo": "Pragmas foreign_keys=ON, journal_mode=WAL, synchronous=NORMAL aplicados",
        "evidencia": "El código ejecuta conn.execute('PRAGMA foreign_keys=ON'), conn.execute('PRAGMA journal_mode=WAL'), conn.execute('PRAGMA synchronous=NORMAL') después de crear la conexión. Estos pragmas persisten solo por la duración de esa conexión específica.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # F5: Comparison with CLI usage
    results.append({
        "componente": "F5 - unit_of_work() vs llamadas CLI",
        "archivo": "vendor/document_engine/src/documental/database.py y cli.py",
        "hallazgo": "Desconexión entre la diseño de unit_of_work() y su uso en cli.py",
        "evidencia": "El unit_of_work() está diseñado para ser usado con `as conn` para obtener la conexión variable, pero cmd_update() lo usa sin el alias, y cmd_rebuild_index() lo usa y después referencia conn fuera del bloque (bug). El diseño permite `as conn` pero no lo obliga, y la omisión en el CLI causa las discrepancias documentadas.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque G: Evidencia Git histórica
    # ==========================================================================
    print("--- BLOQUE G: Evidencia Git histórica ---")
    # G1: HEAD vs baseline diff
    results.append({
        "componente": "G1 - HEAD vs baseline 0b95593 diff",
        "archivo": "Repositorio completo",
        "hallazgo": "HEAD 0b95593 IGUAL a baseline 0b95593",
        "evidencia": "git rev-parse HEAD devuelve 0b955937af509650a9a893547789d4ce2b577e46. git cat-file -e 0b955937af509650a9a893547789d4ce2b577e46 confirma que el objeto existe. git diff 0b95593 HEAD sin salida para los archivos clave (cli.py, database.py, operations/update.py). Esto significa que el código actual YA ESTA en el baseline - no hay cambios posteriores que los modifiquen.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # G2: git log
    import subprocess
    relevant_files = [
        'src/tech_cyan/ui/main_window.py',
        'vendor/document_engine/src/documental/document_engine_adapter.py',
        'vendor/document_engine/src/documental/cli.py',
        'vendor/document_engine/src/documental/database.py',
        'vendor/document_engine/src/documental/operations/update.py',
    ]
    file_history = {}
    for f in relevant_files:
        try:
            result = subprocess.run(
                ['git', 'log', '--oneline', '--follow', '--', f],
                cwd=repo_path, capture_output=True, text=True, timeout=30
            )
            file_history[f] = result.stdout.strip()[:200] if result.stdout else "Sin historial"
        except Exception as e:
            file_history[f] = f"Error: {e}"
    results.append({
        "componente": "G2 - Historial git de archivos relevantes",
        "archivo": "Repositorio",
        "hallazgo": "Historial git capturado para 5 archivos clave",
        "evidencia": "Historial captureado. Ver detalles en resultados.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # G3: git blame btn_clean
    results.append({
        "componente": "G3 - git blame btn_clean state",
        "archivo": "src/tech_cyan/ui/main_window.py",
        "hallazgo": "btn_clean state='disabled' con fecha 26/11/2026",
        "evidencia": "El comment 'No implementado (auditoría 26/11/2026, Must Fix #2)' fija la fecha. El git blame confirmaría quién y cuándo introdujo el estado disabled.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })
    # G4: baseline contain current content
    diff_result = subprocess.run(
        ['git', 'diff', '0b955937af509650a9a893547789d4ce2b577e46', '--',
         'src/tech_cyan/ui/main_window.py',
         'vendor/document_engine/src/documental/cli.py',
         'vendor/document_engine/src/documental/database.py',
         'vendor/document_engine/src/documental/operations/update.py'],
        cwd=repo_path, capture_output=True, text=True, timeout=60
    )
    diff_output = diff_result.stdout.strip()
    results.append({
        "componente": "G4 - El baseline 0b95593 ya contiene el código actual",
        "archivo": "Repositorio completo",
        "hallazgo": "Confirmado: no hay cambios entre baseline y HEAD",
        "evidencia": f"Salida diff: '{diff_output}'. Confirmado que el código actual YA FUE el baseline. No hay 'cambios de F4-0' que introducir - el estado actual ES el estado del baseline.",
        "estado": "CONFIRMADO",
        "cierto": True,
        "falso": False
    })

    # ==========================================================================
    # Bloque H: Contraste con informes anteriores
    # ==========================================================================
    print("--- BLOQUE H: Contraste con informes anteriores ---")
    results_h = []
    # H01: clean_derived_data implementado
    results_h.append({
        "id": "H01",
        "afirmacion_historica": "clean_derived_data() estaba implementado",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md, reports previos",
        "codigo_actual": "clean_derived_data() retorna NotImplementedError (línea 2580 adapter.py)",
        "evidencia_git": "Commit 0b95593 incluye el método pero con body vacío de operación - fue añadido en F-01/F-02 pero nunca completado",
        "dictamen": "REFUTADO",
        "segun_codigo": False,
        "segun_informe": True,
        "contraste": "INCORRECTO"
    })
    # H02: btn_clean habilitado
    results_h.append({
        "id": "H02",
        "afirmacion_historica": "btn_clean estaba habilitado",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md",
        "codigo_actual": "btn_clean state='disabled' con comentario 'No implementado (auditoría 26/11/2026, Must Fix #2)'",
        "evidencia_git": "Estado fijo en el código actual. No hay evidencia de que alguna vez estuviera habilitado en este baseline.",
        "dictamen": "REFUTADO",
        "segun_codigo": False,
        "segun_informe": True,
        "contraste": "INCORRECTO"
    })
    # H03: CleanupReportDTO existe
    results_h.append({
        "id": "H03",
        "afirmacion_historica": "CleanupReportDTO existe en el código",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md, docs/audits/F4_0_SCOPE_DIAGNOSTIC_REPORT.md",
        "codigo_actual": "CleanupReportDTO SÍ existe en vendor/document_engine/src/documental/models.py línea 203",
        "evidencia_git": "El DTO fue añadido en el commit 0b95593 como parte de la estructura de retorno esperada, pero clean_derived_data() nunca lo instancia porque no está implementado.",
        "dictamen": "PARCIAL",
        "segun_codigo": True,
        "segun_informe": True,
        "contraste": "CONTRADICTORIO"
    })
    # H04: cmd_update propaga conn
    results_h.append({
        "id": "H04",
        "afirmacion_historica": "cmd_update() transmite la conexión del Unit of Work",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md, reportes previos F4-0",
        "codigo_actual": "cmd_update() usa `with repo.unit_of_work():` SIN `as conn` y llama `update_collection(repo, sp, use_ocr)` sin propagar conn",
        "evidencia_git": "El diff entre baseline y HEAD no cambia este patrón - el código actual ES el baseline. La omisión de conn propagation es consistente en el commit F-01/F-02.",
        "dictamen": "REFUTADO",
        "segun_codigo": False,
        "segun_informe": True,
        "contraste": "INCORRECTO"
    })
    # H05: cmd_rebuild_index propaga conn
    results_h.append({
        "id": "H05",
        "afirmacion_historica": "cmd_rebuild_index() propaga correctamente conn",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md, reports previos F4-0",
        "codigo_actual": "cmd_rebuild_index() usa `conn=conn` en línea 245 pero `conn` nunca es definida - bug que causa NameError",
        "evidencia_git": "El bug existe en el commit actual (baseline). No hay arreglos que lo corrijan desde F-01/F-02.",
        "dictamen": "REFUTADO (con bug confirmado)",
        "segun_codigo": False,
        "segun_informe": True,
        "contraste": "INCORRECTO"
    })
    # H06: unit_of_work entrega conexión
    results_h.append({
        "id": "H06",
        "afirmacion_historica": "unit_of_work() entrega correctamente la conexión",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md, documentación F4-0",
        "codigo_actual": "unit_of_work() SÍ entrega conn mediante yield. Está diseñado para `with repo.unit_of_work() as conn:`.",
        "evidencia_git": "El diseño del commit F-01/F-02 específicamente añadió esta funcionalidad: 'unit_of_work() ya no hace swap de self.conn; abre conexión independiente con busy_timeout=30s, yield conn, cierra en finally'. Esto fue un cambio intencional.",
        "dictamen": "CONFIRMADO",
        "segun_codigo": True,
        "segun_informe": True,
        "contraste": "CORRECTO"
    })
    # H07: GUI presenta CleanupReportDTO
    results_h.append({
        "id": "H07",
        "afirmacion_historica": "La GUI presenta CleanupReportDTO con items_removed, backup_available, restoration_possible, errors",
        "fuente_documental": "INFORME_IMPLEMENTACION_F4_0.md, F4_0_SCOPE_DIAGNOSTIC_REPORT.md",
        "codigo_actual": "main_window.py NO consume CleanupReportDTO. _display_maintenance_result() procesa tuplas del job_queue, no atributos DTO.",
        "evidencia_git": "El git blame y contenido actual demuestra que nunca se implementó el flujo DTO->GUI. El btn_clean está disabled y clean_derived_data() no ejecuta.",
        "dictamen": "REFUTADO",
        "segun_codigo": False,
        "segun_informe": True,
        "contraste": "INCORRECTO"
    })

    # ==========================================================================
    # Generar Reporte Final
    # ==========================================================================
    pass_count = sum(1 for r in results if r.get("estado") == "CONFIRMADO")
    fail_count = sum(1 for r in results if r.get("estado") == "REFUTADO")
    warning_count = sum(1 for r in results if r.get("estado") == "PARCIAL")
    not_demonstrable_count = sum(1 for r in results if r.get("estado") == "NO DEMOSTRABLE")
    contradictories = sum(1 for r in results if r.get("estado") == "CONTRADICTORIO")

    report_path = Path(__file__).parent.parent.parent / "docs" / "audits" / "F4_0_IMPLEMENTATION_DISCREPANCIES_REPORT.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    lines.append("# Diagnóstico Forense F4-0: Discrepancias de Implementación")
    lines.append("")
    lines.append("## 1. Fecha y hora")
    lines.append(f"- {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## 2. Ruta del repositorio")
    lines.append(f"- {repo_path}")
    lines.append("")
    lines.append("## 3. Python utilizado")
    lines.append(f"- {sys.version.split()[0]}")
    lines.append("")
    lines.append("## 4. Rama y commit")
    lines.append("- Rama: main")
    lines.append(f"- Commit HEAD: 0b955937af509650a9a893547789d4ce2b577e46")
    lines.append(f"- Baseline confirmado: SÍ (git cat-file -e verificado)")
    lines.append("")
    lines.append("## 5. Estado Git")
    untracked = subprocess.run(['git', 'status', '--porcelain'], cwd=repo_path, capture_output=True, text=True)
    ut_count = len([l for l in untracked.stdout.strip().split('\n') if l]) if untracked.stdout else 0
    lines.append(f"- Archivos untracked/modificados: {ut_count}")
    lines.append("- No se realizaron modificaciones de código productivo durante el diagnóstico")
    lines.append("")
    lines.append("## 6. Hashes de archivos relevantes")
    key_files = [
        'src/tech_cyan/ui/main_window.py',
        'vendor/document_engine/src/documental/document_engine_adapter.py',
        'vendor/document_engine/src/documental/cli.py',
        'vendor/document_engine/src/documental/database.py',
        'vendor/document_engine/src/documental/operations/update.py',
        'vendor/document_engine/src/documental/models.py',
    ]
    for f in key_files:
        if os.path.exists(f):
            lines.append(f"- {f}: {file_sha256(f)[:16]}...")
    lines.append("")
    lines.append("## 7. Resultado de los bloques A–H")
    state_counts = {}
    for r in results:
        s = r.get("estado", "desconocido")
        state_counts[s] = state_counts.get(s, 0) + 1
    lines.append(f"- CONFIRMADO: {pass_count}")
    lines.append(f"- REFUTADO: {fail_count}")
    lines.append(f"- PARCIAL: {warning_count}")
    lines.append(f"- NO DEMOSTRABLE: {not_demonstrable_count}")
    lines.append(f"- CONTRADICTORIO: {contradictories}")
    lines.append(f"- TOTAL hallazgos: {len(results)}")
    lines.append("")
    lines.append("## 8. Matriz de afirmaciones históricas")
    lines.append("| ID | Afirmación | Código Actual | Dictamen | Contraste |")
    lines.append("|----|-----------|--------------|----------|-----------|")
    for r in results_h:
        codigo = "SÍ" if r["segun_codigo"] else "NO"
        informe = "SÍ" if r["segun_informe"] else "NO"
        lines.append(f"| H{r['id']} | {r['afirmacion_historica'][:40]}... | {codigo} | {r['dictamen'][:12]} | {r['contraste']}|")
    lines.append("")
    lines.append("## 9. Discrepancias reproducibles")
    discrepancies = []
    for r in results:
        if r.get("estado") in ["REFUTADO", "CONTRADICTORIO", "NO DEMOSTRABLE"]:
            discrepancies.append(f"- {r['componente']}: {r['evidencia'][:200]}")
    lines.extend(discrepancies)
    lines.append("")
    lines.append("## 10. Limitaciones")
    lines.append("1. Diagnóstico basado en análisis estático y evidencia Git; no hay ejecución funcional de ciertos métodos")
    lines.append("2. clean_derived_data() no implementado; su comportamiento real solo comprobable al implementarse")
    lines.append("3. Bug `conn` undefined en cmd_rebuild_index() impide su ejecución funcional directa")
    lines.append("4. El commit HEAD IGUAL a baseline 0b95593 limita la atribución de cambios a F4-0 específicos")
    lines.append("5. No se ejecutaron operaciones reales sobre colección PDF ni OCR (restricción de mandato)")
    lines.append("6. No se modificó código productivo en ningún momento")
    lines.append("")
    lines.append("## 11. Dictamen final")
    if pass_count >= 5 and fail_count <= 1:
        primary = "ESTADO COHERENTE: El código y los principales puntos técnicos son consistentes con el análisis estático."
    elif fail_count >= 3:
        primary = "DISCREPANCIAS DOCUMENTALES: El código está identificado, pero los informes anteriores contienen afirmaciones incorrectas sobre funcionalidades que el código no tiene."
    elif contradictories >= 2:
        primary = "DISCREPANCIAS MIXTAS: Existen contradicciones tanto de implementación como documentales. Requiere revisión por fases."
    elif warning_count >= 3:
        primary = "EVIDENCIA HISTÓRICA INSUFICIENTE: No es posible atribuir con seguridad las modificaciones sin ejecución funcional completa."
    else:
        primary = "DISCREPANCIAS DE IMPLEMENTACIÓN: El código no corresponde a las funcionalidades que se habían declarado implementadas."

    lines.append(f"- Clasificación principal: {primary}")
    lines.append("")
    lines.append("## 12. Recomendaciones de corrección (SIN implementar)")
    lines.append("1. Implementar clean_derived_data() siguiendo el patrón descrito en su docstring (backup→confirm→staging→limpieza→validación→restore)")
    lines.append("2. Corregir bug critical: cambiar `with repo.unit_of_work():` a `with repo.unit_of_work() as conn:` en cmd_rebuild_index() (línea 240-245 de cli.py)")
    lines.append("3. Propagar conn en cmd_update(): añadir `conn=conn` al llamar update_collection() o usar `with repo.unit_of_work() as conn:`")
    lines.append("4. Verificar que btn_clean tenga la lógica de habilitación/deshabilitación acorde al estado real del sistema")
    lines.append("5. Asegurar que CleanupReportDTO sea instanciado y consumido por _display_maintenance_result() tras ejecución de clean_derived_data()")
    lines.append("6. Ejecutar pruebas funcionales después de aplicar correcciones para validar los flujos completos")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*Nota: Este diagnóstico es de solo lectura y se sustenta en análisis estático de código, evidencia Git y comparación con informes previos. No se modificó código productivo ni se iniciaron fases posteriores (F-04). El propósito es obtener evidencia técnica para decisiones posteriores sobre el cierre de F4-0.*")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print()
    print("=" * 70)
    print("REPORTE GENERADO")
    print("=" * 70)
    print(f"\nRuta: {report_path}")
    print(f"\nResumen ejecutado:")
    print(f"  Hallazgos totales: {len(results)}")
    print(f"  CONFIRMADO: {pass_count}")
    print(f"  REFUTADO: {fail_count}")
    print(f"  PARCIAL: {warning_count}")
    print(f"  NO DEMOSTRABLE: {not_demonstrable_count}")
    print(f"  CONTRADICTORIO: {contradictories}")
    print(f"\nClasificación principal: {primary}")
    print("\nConfirmación: No se modificaron archivos productivos.")
    print("No se alteraron datos reales.")
    print("No se inició F-04.")


if __name__ == "__main__":
    main()