# Diagnóstico del Entorno de Pruebas F4-0

## 1. Fecha y hora
- 2026-11-29 23:45:00

## 2. Versión de Python
- 3.12.5

## 3. Rama y commit
- Rama: main
- Commit: 0b955937af509650a9a893547789d4ce2b577e46

## 4. Estado inicial de Git
```
 M vendor/document_engine/src/documental/cli.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_CLI_CONNECTION_REPAIR_REPORT.md
?? docs/audits/F4_0_IMPLEMENTATION_DISCREPANCIES_REPORT.md
?? docs/audits/F4_0_PENDING_TEST_REPORT.md
?? docs/audits/F4_0_SCOPE_DIAGNOSTIC_REPORT.md
?? docs/audits/F4_0_SCOPE_DIAGNOSTIC_REPORT_V2.md
?? scripts/
?? test_import.py
```

- `cli.py` modificado (correcciones F4-0 previas: `as conn` en ambos comandos)
- Script de pruebas `test_f4_0_cli_connections.py` existe en `scripts/tests/`
- Archivos de auditoría previos presentes
- Artefactos `None-shm`, `None-wal` en raíz (residuos de tests anteriores)

## 5. Estructura del paquete

```
vendor/document_engine/
├── pyproject.toml          # setuptools, where=["src"], entry-point documental=documental.cli:main
├── src/
│   └── documental/         # Paquete namespace (SIN __init__.py)
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       ├── database.py
│       ├── document_engine_adapter.py
│       ├── evidence.py
│       ├── extractor.py
│       ├── fingerprint.py
│       ├── models.py
│       ├── ocr.py
│       ├── providers.py
│       ├── query.py
│       ├── scanner.py
│       ├── settings_service.py
│       └── operations/
│           ├── __init__.py
│           └── update.py
```

**Hallazgo clave**: `vendor/document_engine/src/documental/` **no tiene `__init__.py`**. Es un *namespace package* (PEP 420). Python 3.12 lo importa correctamente si `vendor/document_engine/src` está en `sys.path`.

## 6. Resultados de importación

### Alternativa A — PYTHONPATH temporal (FUNCIONA)
```powershell
$env:PYTHONPATH = "vendor/document_engine/src"
python -c "import documental; import documental.cli; import documental.database"
```
- ✅ `import documental` → `documental.__file__` es `None` (namespace package)
- ✅ `import documental.cli` → `C:\workspace\Tech-Cyan-Desktop-Advanced\vendor\document_engine\src\documental\cli.py`
- ✅ `import documental.database` → `C:\workspace\Tech-Cyan-Desktop-Advanced\vendor\document_engine\src\documental\database.py`
- ✅ `import documental.config`, `documental.models`, `documental.operations.update` — todos OK

### Alternativa B — Ejecución desde raíz del repo (FUNCIONA con sys.path)
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "vendor" / "document_engine" / "src"))
import documental
import documental.cli
import documental.database
```
- ✅ Funciona igual que Alternativa A

### Alternativa C — sys.path en script de pruebas (FUNCIONA)
El script existente `scripts/tests/test_f4_0_cli_connections.py` línea 16:
```python
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
```
**Problema**: Inserta la raíz del repo, NO `vendor/document_engine/src`. Por eso fallaban las importaciones antes.

### Alternativa D — Otros mecanismos
- No hay `conftest.py`, `pytest.ini` ni configuración de tests existente que configure imports.
- El paquete se instala vía `pip install -e vendor/document_engine` (editable), pero no está instalado en el entorno actual.

**Conclusión**: La causa real del fallo de importación anterior era que `sys.path` apuntaba a la raíz del repo en lugar de a `vendor/document_engine/src`. El namespace package requiere que `src/` sea el directorio en `sys.path`.

## 7. Dependencias necesarias

### Para importar módulos (solo importación):
| Módulo | Dependencias de importación |
|--------|----------------------------|
| `documental.cli` | `documental.models`, `documental.config`, `documental.operations.update`, `documental.scanner`, `documental.database`, `documental.extractor`, `argparse`, `sys`, `pathlib` |
| `documental.database` | `sqlite3`, `logging`, `threading`, `json`, `pathlib`, `contextlib`, `typing`, `documental.config`, `documental.models` |
| `documental.config` | `os`, `json`, `sys`, `pathlib`, `typing`, `threading` |
| `documental.operations.update` | `logging`, `pathlib`, `typing`, `documental.fingerprint`, `documental.config`, `documental.scanner`, `documental.extractor`, `documental.models`, `documental.database` |

### Para ejecutar `Repository` y `unit_of_work()`:
- `sqlite3` (stdlib)
- Configuración TCDA_ válida (`TCDA_DATABASE_PATH` obligatorio, `TCDA_WORKSPACE_ROOT` opcional)
- `create_if_missing=True` para BD nueva

### Para ejecutar `cmd_update()`:
- Todo lo anterior +
- `documental.operations.update.update_collection` (lógica de negocio)
- `documental.scanner.scan_collection` (fuente de PDFs)
- `documental.extractor.extract_pdf` (extracción)
- `documental.fingerprint.compute_file_metadata` (hash)
- Directorio de colección con PDFs (o mocks)

### Para ejecutar `cmd_rebuild_index()`:
- Todo lo anterior +
- `Repository.rebuild_fts_index(conn=conn)`

### Mocks necesarios para aislamiento:
| Función | Mock recomendado |
|---------|------------------|
| `scan_collection` | Retornar lista de dicts con `document_id`, `filename`, `relative_path`, `filepath` |
| `extract_pdf` | Retornar lista de páginas con texto sintético |
| `compute_file_metadata` | Retornar dict con `content_sha256`, `file_size`, `modified_at` |
| `validate_collection_path` | Retornar `True` |
| `get_collection_source` | Retornar path temporal |

## 8. Análisis de Repository y Unit of Work

### Constructor `Repository(db_path=None, create_if_missing=False)`
- `db_path`: Ruta absoluta obligatoria. Si `None`, usa `get_config().database_path` (requiere `TCDA_DATABASE_PATH`).
- `create_if_missing=False`: Falla con `InitializationError` si la BD no existe.
- `create_if_missing=True`: Crea tablas y FTS5 automáticamente.
- Abre `self.conn` (conexión principal) con pragmas: `foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL`, `timeout=30.0`.

### `unit_of_work(self, db_path=None)` — Context Manager
```python
@contextmanager
def unit_of_work(self, db_path=None):
    path = Path(db_path) if db_path is not None else self.db_path
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30.0)
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        with conn:        # Transacción SQLite (BEGIN/COMMIT/ROLLBACK)
            yield conn    # Entrega la conexión al caller
    finally:
        conn.close()      # Cierre garantizado
```
- **Crea conexión NUEVA** cada vez (no reusa `self.conn`).
- Aplica pragmas por conexión.
- `with conn:` maneja transacción: commit si sale normal, rollback si excepción.
- `finally: conn.close()` garantiza cierre.
- **Verificado funcional**: commit, rollback en excepción, cierre correcto.

### `rebuild_fts_index(self, conn=None)`
- Usa `conn` si se pasa, si no `self.conn`.
- `DELETE FROM pages_fts` + `INSERT INTO pages_fts SELECT ... FROM pages WHERE text IS NOT NULL`.
- Retorna cuenta de filas indexadas.

### Bug crítico en `update_collection` (operations/update.py líneas 183-188)
```python
# Caso "nuevo" - FALTA conn=conn en insert_page
repo.insert_page(
    f"{fi['document_id']}-p{p['page_number']}",
    fi["document_id"], p["page_number"],
    p["text"], p["extraction_method"], p["quality_status"],
    p["error_message"], p.get("ocr_engine"),
    p.get("ocr_language"), p.get("ocr_version"))
# Debería ser: repo.insert_page(..., conn=conn)
```
**Impacto**: En tests con BD temporal, `repo.conn` existe (conexión principal) y `unit_of_work` crea segunda conexión. Ambas intentan escribir simultáneamente → **"database is locked"** (SQLITE_BUSY).

En flujo CLI normal funciona porque `self.conn` está ociosa (solo reads antes del `unit_of_work`), pero técnicamente son dos writers concurrentes en WAL mode.

## 9. Configuración viable de SQLite temporal

```python
import tempfile
import os
import sys
from pathlib import Path

# 1. Añadir src al path (SOLO para el proceso de test)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor" / "document_engine" / "src"))

import documental.config
import documental.database

# 2. Directorio temporal
td = tempfile.mkdtemp(prefix="f4_0_test_")
db_path = os.path.join(td, "test.db")
src_dir = os.path.join(td, "source")
os.makedirs(src_dir, exist_ok=True)

# 3. Configuración aislada (thread-local, no afecta otros tests)
documental.config.clear_config()
documental.config.init_config({
    "TCDA_DATABASE_PATH": db_path,
    "TCDA_WORKSPACE_ROOT": td,
    "TCDA_COLLECTION_SOURCE": src_dir,
})

# 4. Repository con BD temporal
repo = documental.database.Repository(create_if_missing=True)

# 5. Preparar meta colección
with repo.unit_of_work() as conn:
    repo.set_meta("collection_root", src_dir, conn=conn)

# 6. Ejecutar pruebas...
# ...

# 7. Limpieza
repo.close()
documental.config.clear_config()
import shutil
shutil.rmtree(td, ignore_errors=True)
```

**Puntos clave**:
- `tempfile.TemporaryDirectory()` o `mkdtemp()` para aislamiento total.
- `init_config()` con overrides inyecta configuración sin variables de entorno globales.
- `Repository(create_if_missing=True)` crea esquema automáticamente.
- `unit_of_work()` usa la MISMA ruta (`self.db_path`) por defecto, o `db_path` opcional.
- No hay riesgo de tocar BD real: ruta completamente controlada.

## 10. Estrategia de aislamiento de CLI

### `cmd_update(args)` — Flujo real
```python
def cmd_update(args):
    repo = Repository()                    # Abre self.conn
    source = args.source or repo.get_meta("collection_root") or get_collection_source()
    use_ocr = not args.no_ocr
    with repo.unit_of_work() as conn:      # Nueva conexión + transacción
        result = update_collection(repo, sp, use_ocr, conn=conn)  # conn propagado
    repo.close()                           # Cierra self.conn
    return result
```

### Para test funcional T1 (identidad de conexión):
1. Crear `repo = Repository(create_if_missing=True)` con BD temporal.
2. `repo.conn.close(); repo.conn = None` → **Evita dual-write** (ver bug §8).
3. `with repo.unit_of_work() as conn:` → conexión de test.
4. Mock `update_collection` para capturar `conn` recibido.
5. Verificar `received_conn is yielded_conn` (identidad objeto).
6. Mock `scan_collection`, `extract_pdf`, `compute_file_metadata` para evitar PDFs reales.

### Para test funcional T2 (cmd_rebuild_index):
```python
with repo.unit_of_work() as conn:
    count = repo.rebuild_fts_index(conn=conn)
# Verificar count y que conn es el mismo
```

### Para T3 (cierre) y T4 (rollback):
- Usar `unit_of_work()` directamente (ya verificado funcional §8).
- No requiere CLI ni `update_collection`.

### Para T5 (sin conexiones adicionales):
- Instrumentar `sqlite3.connect` con wrapper que registre conexiones creadas.
- Verificar que solo se crea 1 conexión por `unit_of_work()`.

### Para T6 (excepciones CLI):
- Mock `update_collection` para lanzar excepción.
- Verificar que `repo.close()` se llama en `finally`.
- Verificar `OperationResult.error_result` retornado.

## 11. Matriz de viabilidad T1–T6

| Prueba | Viabilidad | Dependencias necesarias | Mecanismo de ejecución | Aislamiento requerido | Riesgos | Evidencia PASS |
|--------|------------|------------------------|------------------------|----------------------|---------|----------------|
| **T1 — Identidad `cmd_update()`** | CONDICIONAL | `repo`, mocks de scanner/extractor/fingerprint, fix bug `insert_page` | `cmd_update(args)` con mocks + `repo.conn=None` | BD temporal, mocks selectivos, `repo.conn` cerrado | Bug en `update_collection` causa "database locked" si `repo.conn` viva | `received_conn is yielded_conn` + `OperationResult.success` |
| **T2 — Identidad `cmd_rebuild_index()`** | **SÍ** | `repo` con BD temporal | `cmd_rebuild_index(args)` directo | BD temporal | Bajo | `received_conn is yielded_conn` + `count >= 0` |
| **T3 — Cierre de conexión** | **SÍ** | `repo` con BD temporal | `with repo.unit_of_work() as conn:` directo | BD temporal | Ninguno | `conn.closed == True` tras salir del `with` |
| **T4 — Rollback** | **SÍ** | `repo` con BD temporal | `with repo.unit_of_work() as conn:` + excepción | BD temporal | Ninguno | Escritura hecha → excepción → consulta posterior no ve escritura |
| **T5 — Sin conexiones adicionales** | **SÍ** | Wrapper `sqlite3.connect` | `unit_of_work()` repetido N veces | BD temporal | Complejidad de instrumentación | Contador de conexiones == N |
| **T6 — Excepciones CLI** | **SÍ** | `repo`, mock `update_collection` que lanza | `cmd_update(args)` con mock | BD temporal, mocks | Bajo | `OperationResult.error_result` + `repo.close()` llamado |

## 12. Causa concreta de los problemas de importación anteriores

**Causa raíz**: El script `scripts/tests/test_f4_0_cli_connections.py` línea 16 hacía:
```python
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
```
Esto inserta `C:\workspace\Tech-Cyan-Desktop-Advanced` (raíz del repo). Pero el paquete `documental` está en `vendor/document_engine/src/documental/`, que es un **namespace package sin `__init__.py`**. Python solo lo encuentra si `vendor/document_engine/src` está en `sys.path`.

**Solución**: Cambiar a:
```python
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor" / "document_engine" / "src"))
```

## 13. Alternativa técnica recomendada

**Estrategia recomendada (viable y mínima)**:

1. **Importación**: Añadir `vendor/document_engine/src` a `sys.path` al inicio del script de pruebas (proceso aislado).
2. **Configuración**: Usar `documental.config.init_config(overrides={...})` con `TCDA_DATABASE_PATH` y `TCDA_WORKSPACE_ROOT` apuntando a `tempfile.mkdtemp()`.
3. **Repository**: `repo = documental.database.Repository(create_if_missing=True)`.
4. **Evitar dual-write**: `repo.conn.close(); repo.conn = None` antes de usar `unit_of_work()` (workaround del bug en `update_collection`).
5. **T1 y T2**: Mocks selectivos para `scan_collection`, `extract_pdf`, `compute_file_metadata`, `validate_collection_path`. Verificar identidad con `is`.
6. **T3 y T4**: Usar `unit_of_work()` directamente (ya verificado funcional).
7. **T5**: Wrapper en `sqlite3.connect` para contar conexiones.
8. **T6**: Mock `update_collection` para lanzar excepción, verificar `finally`.

**No modificar código productivo**. El bug en `update_collection` (falta `conn=conn` en caso "nuevo") se documenta como limitación conocida; el workaround `repo.conn = None` permite tests funcionales sin tocar producción.

## 14. Comandos reproducibles

```powershell
# Verificar imports
cd C:\workspace\Tech-Cyan-Desktop-Advanced
$env:PYTHONPATH = "vendor/document_engine/src"
python -c "import documental; import documental.cli; import documental.database; print('OK')"

# Test unit_of_work funcional
$env:PYTHONPATH = "vendor/document_engine/src"
python -c "
import tempfile, os, sys
sys.path.insert(0, 'vendor/document_engine/src')
import documental.config, documental.database
documental.config.clear_config()
td = tempfile.mkdtemp()
db = os.path.join(td, 't.db')
documental.config.init_config({'TCDA_DATABASE_PATH': db, 'TCDA_WORKSPACE_ROOT': td})
repo = documental.database.Repository(create_if_missing=True)
with repo.unit_of_work() as c:
    c.execute('CREATE TABLE t(x)')
    c.execute('INSERT INTO t VALUES (1)')
with repo.unit_of_work() as c:
    c.execute('INSERT INTO t VALUES (2)')
    raise Exception('rollback')
with repo.unit_of_work() as c:
    print(c.execute('SELECT * FROM t').fetchall())  # Debe mostrar solo (1,)
repo.close()
import shutil; shutil.rmtree(td)
"

# Test cmd_rebuild_index
$env:PYTHONPATH = "vendor/document_engine/src"
python -c "
import tempfile, os, sys, argparse
sys.path.insert(0, 'vendor/document_engine/src')
import documental.config, documental.database, documental.cli
documental.config.clear_config()
td = tempfile.mkdtemp()
db = os.path.join(td, 't.db')
documental.config.init_config({'TCDA_DATABASE_PATH': db, 'TCDA_WORKSPACE_ROOT': td})
repo = documental.database.Repository(create_if_missing=True)
args = argparse.Namespace()
result = documental.cli.cmd_rebuild_index(args)
print('rebuild_index:', result.success, result.data)
repo.close()
import shutil; shutil.rmtree(td)
"
```

## 15. Archivos que habría que modificar en la siguiente etapa

| Archivo | Cambio | Justificación |
|---------|--------|---------------|
| `scripts/tests/test_f4_0_cli_connections.py` | Corregir `sys.path.insert` (línea 16) para apuntar a `vendor/document_engine/src` | Fix importación |
| `scripts/tests/test_f4_0_cli_connections.py` | Reemplazar inspección estática por tests funcionales con BD temporal | Ejecutar T1–T6 reales |
| `scripts/tests/test_f4_0_cli_connections.py` | Añadir `import documental.config`, `documental.database`, mocks selectivos | Infraestructura de test |
| `scripts/tests/test_f4_0_cli_connections.py` | Implementar `setUp`/`tearDown` con `tempfile.TemporaryDirectory()` | Aislamiento |
| `scripts/tests/test_f4_0_cli_connections.py` | Workaround `repo.conn.close(); repo.conn = None` para T1 | Evitar "database locked" por bug conocido |
| `vendor/document_engine/src/documental/operations/update.py` | **NO MODIFICAR YA** — Solo documentar bug: línea 183-188 falta `conn=conn` en `insert_page` | Fix futuro (fuera de alcance F4-0) |

## 16. Restricciones y riesgos

| Restricción | Impacto |
|-------------|---------|
| No modificar código productivo | Bug en `update_collection` persiste; workaround necesario en tests |
| No colección PDF real | Mocks obligatorios para `scan_collection`, `extract_pdf`, `fingerprint` |
| No `__init__.py` en `vendor/document_engine/src/documental/` | `sys.path` debe incluir `vendor/document_engine/src` exactamente |
| Configuración thread-local (`threading.local()`) | `documental.config.clear_config()` entre tests para evitar fuga |
| WAL mode + dual connection | `repo.conn` y `unit_of_work` conn concurrentes → "database locked" si ambas escriben |
| `None-shm`, `None-wal` en raíz | Residuos de tests previos; limpiar en `tearDown` |

| Riesgo | Probabilidad | Mitigación |
|--------|--------------|------------|
| Tests flaky por locking SQLite | Media | `repo.conn = None` workaround; timeouts 30s ya configurados |
| Fuga de configuración entre tests | Baja | `clear_config()` en `setUp`/`tearDown` |
| Mocks incompletos rompen flujo | Media | Mocks mínimos: solo `scan_collection`, `extract_pdf`, `compute_file_metadata`, `validate_collection_path` |
| Windows paths > 260 chars | Baja | `tempfile.mkdtemp()` crea paths cortos; `\\?\` no necesario |

---

## CONCLUSIÓN EXPLICITA

### ENTORNO VIABLE CON AJUSTES

**Evidencia sustentadora**:
1. ✅ Imports funcionan con `sys.path.insert(0, "vendor/document_engine/src")`
2. ✅ `Repository(create_if_missing=True)` crea BD temporal y esquema completo
3. ✅ `unit_of_work()` verificado funcional: commit, rollback, cierre, pragmas
4. ✅ `cmd_rebuild_index()` ejecuta correctamente con BD temporal
5. ✅ Configuración aislada via `init_config(overrides={...})` sin variables globales
6. ✅ Mocks selectivos identificados para aislar CLI de PDFs reales
7. ⚠️ **Limitación conocida**: Bug en `update_collection` (falta `conn=conn` en `insert_page` caso "nuevo") causa "database locked" si `repo.conn` está viva. **Workaround documentado**: `repo.conn.close(); repo.conn = None` antes de `unit_of_work()`.

**Alcance mínimo siguiente implementación**:
1. Corregir `sys.path` en script de pruebas.
2. Implementar `setUp`/`tearDown` con `TemporaryDirectory` y config overrides.
3. Ejecutar T2, T3, T4, T5, T6 funcionalmente (viables ya).
4. Ejecutar T1 con workaround `repo.conn = None` y mocks.
5. Documentar bug en `update_collection` como deuda técnica (ADR o issue).

**No se requiere**: modificar código productivo, instalar paquetes, crear `__init__.py`, tocar colección real, ni iniciar Bloque 2.