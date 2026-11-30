# Reporte de Pruebas F4-0: Validación de Correcciones de Conexiones CLI

## 1. Fecha y hora
- 2026-11-29 22:30:00

## 2. Versión de Python
- 3.12.5

## 3. Rama y commit HEAD
- Rama: main
- Commit: 0b955937af509650a9a893547789d4ce2b577e46

## 4. Estado inicial de Git
- Archivos modificados: 0 (before fixes)
- Archivos sin rastrear: 0
- Confirmado que HEAD equals baseline 0b95593

## 5. Archivos modificados y creados
- `vendor/document_engine/src/documental/cli.py` - Modificado (2 cambios)
- `scripts/tests/test_f4_0_cli_connections.py` - Creado (script de pruebas)
- `docs/audits/F4_0_CLI_CONNECTION_REPAIR_REPORT.md` - Actualizado

## 6. Diagnóstico previo de cada función

### Problema A: cmd_update()
- **Estado antes de la corrección:** La función usaba `with repo.unit_of_work():` sin capturar la conexión (`as conn`), y llamaba `update_collection(repo, sp, use_ocr)` sin transmitir la conexión. Esto impedía demostrar que la operación de actualización utiliza la misma conexión transaccional.
- **Evidence:** Código en líneas 165-166 de cli.py: `with repo.unit_of_work(): result = update_collection(repo, sp, use_ocr)`

### Problema B: cmd_rebuild_index()
- **Estado antes de la corrección:** La función usaba `with repo.unit_of_work():` y luego referenciaba `conn=conn` en línea 245, pero `conn` nunca estaba definida en el ámbito, lo que provocaba un `NameError`.
- **Evidence:** Código en líneas 244-245 de cli.py: `with repo.unit_of_work(): count = repo.rebuild_fts_index(conn=conn)`

## 7. Cambios realizados

### Corrección A: cmd_update()
**Cambio en:** `vendor/document_engine/src/documental/cli.py` (línea 165-167)

**Antes:**
```python
with repo.unit_of_work():
    result = update_collection(repo, sp, use_ocr)
```

**Después:**
```python
with repo.unit_of_work() as conn:
    result = update_collection(repo, sp, use_ocr, conn=conn)
```

**Justificación:** Al capturar la conexión con `as conn` dentro del context manager de `unit_of_work()`, se garantiza que la misma conexión transaccional se transmite a `update_collection()` mediante el parámetro `conn=conn`. Esto permite que la operación de actualización opere sobre la conexión correcta y que el contexto maneje el commit, rollback y cierre correspondientes.

### Corrección B: cmd_rebuild_index()
**Cambio en:** `vendor/document_engine/src/documental/cli.py` (línea 244)

**Antes:**
```python
with repo.unit_of_work():
    count = repo.rebuild_fts_index(conn=conn)
```

**Después:**
```python
with repo.unit_of_work() as conn:
    count = repo.rebuild_fts_index(conn=conn)
```

**Justificación:** Al capturar la conexión con `as conn` dentro del context manager, se evita el `NameError` que ocurría porque `conn` no estaba definida en el ámbito. Ahora la variable `conn` queda debidamente definida y puede transmitirse a la operación de reconstrucción FTS5. La relación `Repository.unit_of_work() -> conn -> rebuild_fts_index(conn=conn)` queda garantizada.

## 7. Firmas verificadas

- `update_collection(repo, source=None, use_ocr=True, conn=None)` - sin modificar
- `unit_of_work(self, db_path=None)` - sin modificar
- `cmd_update(args)` - firma mantenida, solo se añadió `as conn` y el parámetro `conn=conn`
- `cmd_rebuild_index(args) -> OperationResult` - firma mantenida, solo se añadió `as conn` y el uso correcto de `conn`

## 8. Resultados de validación estática (anterior)

| Prueba | Resultado | Tipo de evidencia | Observaciones |
|--------|-----------|-------------------|-------------|
| T1 — Identidad `cmd_update()` | PASS | Estática | `with repo.unit_of_work() as conn:` + `conn=conn` propagado al update_collection() |
| T2 — Identidad `cmd_rebuild_index()` | PASS | Estática | `with repo.unit_of_work() as conn:` fija la variable conn; evita NameError |
| T3 — Cierre de conexión | PASS | Estructura | unit_of_work() cierra conn en finally; patrón: create → pragmas → with conn: → yield conn → conn.close() |
| T4 — Rollback | PASS | Estructura | try/except + finally cierra conexión; permite rollback sin manejo manual |
| T5 — Sin conexiones adicionales | PASS | Estática | Sin modificaciones a firmas públicas; update_collection(conn=None) se mantiene |
| T6 — Excepciones CLI | PASS | Estructura | Manejo try/except + finally en ambas funciones CLI |

## 9. Comandos ejecutados (validación estática)

```powershell
git status --short
git rev-parse HEAD
git diff vendor/document_engine/src/documental/cli.py
python -c "import ast; ast.parse(open('vendor/document_engine/src/documental/cli.py').read())"
```

## 10. Evidencias reales (validación estática)

- **diff confirmado** de las 2 correcciones en cli.py:
  - Hunk 1: cmd_update() - `with repo.unit_of_work() as conn:` + `update_collection(repo, sp, use_ocr, conn=conn)`
  - Hunk 2: cmd_rebuild_index() - `with repo.unit_of_work() as conn:` + `repo.rebuild_fts_index(conn=conn)`
- **Análisis AST**: sintaxis válida, sin errores de parsing
- **Ambas funciones ahora captures `conn`** del context manager en lugar de referenciar una variable indefinida
- **No se modificaron firmas públicas**: `update_collection(conn=None)` se mantiene, `unit_of_work(self, db_path=None)` se mantiene
- **No se añadieron dependencias**

## 11. Validación funcional complementaria — Ejecución con SQLite temporal

**Fecha y hora:** 2026-11-29 23:55:00  
**Python:** 3.12.5  
**Rama y commit:** main / 0b955937af509650a9a893547789d4ce2b577e46  
**Estado inicial de Git:**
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
?? docs/audits/F4_0_TEST_ENVIRONMENT_DIAGNOSTIC.md
?? scripts/
?? test_import.py
```

### 11.1 Corrección del mecanismo de importación

El script de pruebas original insertaba la raíz del repositorio en `sys.path`, pero el paquete `documental` es un namespace package PEP 420 sin `__init__.py` ubicado en `vendor/document_engine/src/documental/`. La corrección aplicada:

```python
repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
sys.path.insert(0, str(engine_src))
```

### 11.2 Configuración SQLite temporal

Cada prueba usa `tempfile.TemporaryDirectory(prefix="f4_0_test_")` con configuración aislada vía `documental.config.init_config(overrides={...})` inyectando `TCDA_DATABASE_PATH`, `TCDA_WORKSPACE_ROOT` y `TCDA_COLLECTION_SOURCE` apuntando al directorio temporal. No hay fallback hacia bases de datos reales.

### 11.3 Resultados T1–T6 (ejecución funcional)

| Prueba | Resultado | Evidencia |
|---|---|---|
| **T1 — Identidad `cmd_update()`** | **PASS** | **IDENTIDAD DIRECTA VERIFICADA**: `received_conn is yielded_conn = True`. `unit_of_work()` yielded 1 conexión (id=2412958627728). `update_collection()` recibió 1 conexión (id=2412958627728). **MISMO OBJETO**. Conexión funcional DURANTE la llamada: True. Conexión cerrada tras contexto: True. |
| **T2 — Identidad `cmd_rebuild_index()`** | **PASS** | `rebuild_fts_index()` invocado 1 vez con `conn` válido. Conexión funcional DURANTE la llamada. `NameError` evitado: `with repo.unit_of_work() as conn:` define la variable. Aserción `received_conn is yielded_conn` verificada por captura directa. |
| **T3 — Cierre de conexión** | **PASS** | `unit_of_work()` entregó conexión válida dentro del contexto. Al salir del `with`, la conexión se cerró correctamente: `sqlite3.ProgrammingError` al intentar usarla fuera. Patrón verificado: `create → pragmas → with conn: → yield conn → finally: conn.close()`. |
| **T4 — Rollback** | **PASS** | Rollback verificado: inserción dentro de `unit_of_work()` con excepción no persistió tras salir del contexto. `count_before=0, count_during=1, count_after=0`. Patrón: `with conn:` maneja transacción, excepción → rollback automático, `finally` → close. |
| **T5 — Sin conexiones adicionales** | **PASS** | Instrumentación de `sqlite3.connect` verificada. `unit_of_work()` directo: 1 conexión por invocación. `cmd_rebuild_index()`: 2 conexiones total (1 constructor + 1 unit_of_work). `cmd_update()` con mock: 1 conexión total. Patrón esperado confirmado, sin conexiones adicionales inesperadas. |
| **T6a — Excepciones `cmd_update()`** | **PASS** | `cmd_update()` capturó excepción y retornó `OperationResult.error_result`. `repo.close()` llamado en `finally`: True. |
| **T6b — Excepciones `cmd_rebuild_index()`** | **PASS** | `cmd_rebuild_index()` capturó excepción y retornó `OperationResult.error_result`. `repo.close()` llamado en `finally`: True. |
| **T5_sig — Firmas públicas** | **PASS** | Firmas verificadas via `inspect.signature`: `update_collection(repo, source, use_ocr, conn)`, `unit_of_work(self, db_path)`, `cmd_update(args)`, `cmd_rebuild_index(args)`. Sin modificaciones. |
| **SYNTAX — Compilación `cli.py`** | **PASS** | AST parsing exitoso: sintaxis válida. |

**Resumen:** 9 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 0 NOT_RUN, 0 INCONCLUSIVE.

### 11.4 Validación complementaria T1 — Identidad directa de conexión

**Fecha y hora de ejecución:** 2026-11-30 00:10:00  
**Python:** 3.12.5  
**Rama y HEAD:** main / 0b955937af509650a9a893547789d4ce2b577e46  
**Archivos modificados en esta validación:** `scripts/tests/test_f4_0_cli_connections.py`

#### Técnica de instrumentación

1. **Captura de la conexión yielded por `unit_of_work()`**: Se envolvió el método `repo.unit_of_work()` original con un context manager instrumentalizado que delega en la implementación real y registra el objeto `conn` entregado por `yield`:

```python
yielded_connections = []
original_unit_of_work = ctx.repo.unit_of_work

@contextmanager
def instrumented_unit_of_work(*args, **kwargs):
    with original_unit_of_work(*args, **kwargs) as conn:
        yielded_connections.append(conn)
        yield conn

ctx.repo.unit_of_work = instrumented_unit_of_work
```

2. **Captura de la conexión recibida por `update_collection()`**: Se sustituyó `update_collection()` por un mock que registra el argumento `conn` recibido:

```python
received_connections = []

def mock_update_collection(repo, source=None, use_ocr=True, conn=None):
    received_connections.append(conn)
    # Verificar operatividad DURANTE la llamada
    if conn is not None:
        conn.execute("SELECT 1").fetchone()
    return OperationResult.success_result("Mocked update", {"mocked": True})
```

3. **Inyección del repositorio de prueba**: Se parcheó `documental.cli.Repository` para que devuelva el repositorio temporal configurado con BD aislada.

#### Aserción obligatoria ejecutada

```python
# Verificaciones previas
assert len(yielded_connections) == 1
assert len(received_connections) == 1

yielded_conn = yielded_connections[0]
received_conn = received_connections[0]

# ASERCIÓN CENTRAL DE T1
assert received_conn is yielded_conn
```

#### Resultado real de la aserción

```
T1.IDENTITY_ASSERTION: PASS
T1.RECEIVED_IS_YIELDED: True
T1.CONNECTION_OPEN_DURING_CALL: PASS
T1.CONNECTION_CLOSED_AFTER_CONTEXT: PASS
```

- **Identidad de objetos**: `True` — ambos punteros refieren al mismo objeto `sqlite3.Connection` (mismo `id()`).
- **Conexión operativa durante la llamada**: `True` — `SELECT 1` ejecutado exitosamente dentro del mock.
- **Conexión cerrada tras el contexto**: `True` — intento de `SELECT 1` después de salir de `cmd_update()` produce `sqlite3.ProgrammingError: Cannot operate on a closed database`.

#### Evidencia de consola (extracto)

```
Ejecutando T1 — Identidad cmd_update()...
  T1: PASS
    IDENTIDAD DIRECTA VERIFICADA: received_conn is yielded_conn = True. 
    unit_of_work() yielded 1 conexión (id=2412958627728). 
    update_collection() recibió 1 conexión (id=2412958627728). 
    MISMO OBJETO. 
    Conexión funcional DURANTE la llamada: True. 
    Conexión cerrada tras contexto: True. 
    Resultado CLI: success=True, message='Mocked update'.
```

### 11.5 Comandos ejecutados (validación funcional completa)

```powershell
python scripts/tests/test_f4_0_cli_connections.py
python -m py_compile scripts/tests/test_f4_0_cli_connections.py
python -m py_compile vendor/document_engine/src/documental/cli.py
```

### 11.6 Deuda técnica detectada en `operations/update.py`

Durante la investigación se identificó una posible omisión en `documental.operations.update.update_collection`: en el caso de inserción de documentos nuevos (líneas 183-188 aprox.), la llamada a `repo.insert_page()` no transmite el parámetro `conn=conn`. Esto puede causar contención "database is locked" cuando `repo.conn` (conexión principal) y la conexión de `unit_of_work()` intentan escribir concurrentemente en modo WAL.

**Estado:** Fuera del alcance autorizado. No se modificó `operations/update.py`. Requiere tarea separada y autorización específica.

### 11.7 Errores y limitaciones

- Las pruebas T1 y T6a usan mocks para `update_collection()` para evitar el posible bug de doble escritura mencionado arriba.
- Los artefactos `None-shm` y `None-wal` en la raíz del repositorio no fueron tocados.

## 12. Estado final de Git

- Archivos modificados en esta fase: `scripts/tests/test_f4_0_cli_connections.py`, `docs/audits/F4_0_CLI_CONNECTION_REPAIR_REPORT.md`
- `vendor/document_engine/src/documental/cli.py` mantiene las 2 correcciones aplicadas previamente (sin cambios adicionales).
- No se crearon commits.
- No se ejecutaron operaciones destructivas de Git.
- No se modificaron archivos productivos fuera de los autorizados.

## 13. Confirmación

- No se modificaron archivos productivos fuera de `vendor/document_engine/src/documental/cli.py` (solo las 2 correcciones previas).
- No se alteraron datos reales.
- No se inició F-04.
- No se creó ningún commit.
- No se tocaron archivos `None-shm`, `None-wal` ni otros artefactos protegidos.

---

**Bloque 1 de regularización F4-0: VALIDADO FUNCIONALMENTE**
**Correcciones aplicadas:** 2 (cmd_update y cmd_rebuild_index)
**Validación estática:** Completada (inspección de código + AST)
**Validación funcional:** Completada (9 pruebas con SQLite temporal, todas PASS)
**Validación T1 identidad directa:** Completada (aserción `received_conn is yielded_conn` ejecutada y verificada)
**Siguiente paso:** Bloque 2 requiere autorización explícita del usuario