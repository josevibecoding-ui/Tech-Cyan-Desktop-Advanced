# Informe de Validación Complementaria F4-0 Bloque 2B

`clean_derived_data()`: fallos, rollback, restauración, conexiones, backups temporales en Windows y `create_if_missing`

## 1. Identificación

- Fecha: 2026-11-30.
- Python: 3.12.5.
- Rama: `main`.
- HEAD: `0b955937af509650a9a893547789d4ce2b577e46`.
- Repositorio: `C:\workspace\Tech-Cyan-Desktop-Advanced`.
- Motor importado desde: `C:\workspace\Tech-Cyan-Desktop-Advanced\vendor\document_engine\src`.
- Script ejecutado: `scripts/tests/test_f4_0_cleanup_recovery.py`.
- Informe: `docs/audits/F4_0_CLEANUP_RECOVERY_REPORT.md` (nuevo).

## 2. Alcance respetado

Se ejecutó el script complementario y se creó este informe. No se modificaron `document_engine_adapter.py`, `database.py`, `models.py`, `operations/update.py`, `cli.py`, `main_window.py`, configuración ni dependencias. No se tocaron PDFs originales, base real, backups reales, `None-shm` ni `None-wal`. No se crearon `__init__.py`, no se instalaron dependencias, no se hicieron commits y no se ejecutó Git destructivo.

Estado de Git antes y después de la ejecución: mismos cambios preexistentes (`cli.py` y `document_engine_adapter.py` modificados; archivos no rastreados ya presentes), más este informe. Los artefactos `None-shm` y `None-wal` permanecen intactos.

## 3. Criterio de evidencia

Se considera PASS solo cuando la prueba produjo una observación funcional en la ejecución real: BD SQLite temporal, `clean_derived_data()` real del adapter, conexiones reales y comparaciones de estado. No se cuenta como PASS la inspección estática, la existencia de código, un `exit code` 0 aislado ni informes anteriores.

Estados usados: PASS / FAIL / WARNING / NOT_RUN / BLOCKED / INCONCLUSIVE. El script añade `ERROR` para excepciones de su propia instrumentación; en este informe se conserva ese estado textualmente y no se reinterpreta como PASS.

## 4. Aislamiento y rutas observadas

El script usa `tempfile.mkdtemp()` / `TemporaryDirectory()`, configura `documental.config` con `TCDA_DATABASE_PATH`, `TCDA_WORKSPACE_ROOT` y `TCDA_COLLECTION_SOURCE` temporales, y crea la BD con `Repository(create_if_missing=True)`. Todas las rutas informadas por la ejecución quedan fuera del repositorio, bajo el temporal de Windows.

Rutas aparecidas en la consola durante la ejecución (se informan como rutas observadas, no se afirma que sigan existiendo):

- `C:\Users\Tx@mxm\AppData\Local\Temp\b01_s_ifecy4\test.bak_1796025632`
- `C:\Users\Tx@mxm\AppData\Local\Temp\b02_rzk6_ulk\test.bak_1796025633`
- `C:\Users\Tx@mxm\AppData\Local\Temp\r01_71re4i64\test.bak_1796025634`
- `C:\Users\Tx@mxm\AppData\Local\Temp\r02_6603f7mf\test.bak_1796025634`
- `C:\Users\Tx@mxm\AppData\Local\Temp\r03_7w7oyxh4\test.bak_1796025635`
- `C:\Users\Tx@mxm\AppData\Local\Temp\v01_v8j4yv63\test.bak_1796025636`
- `C:\Users\Tx@mxm\AppData\Local\Temp\v02_4ryb40g4\test.bak_1796025636`
- `C:\Users\Tx@mxm\AppData\Local\Temp\v04_fd2u5o07\test.bak_1796025637`
- `C:\Users\Tx@mxm\AppData\Local\Temp\c01_ohqo26cy\test.bak_1796025638`
- `C:\Users\Tx@mxm\AppData\Local\Temp\w01_8apuk802\test.bak_1796025640`
- `C:\Users\Tx@mxm\AppData\Local\Temp\w02_yk76t8la\test.bak_1796025641`
- `C:\Users\Tx@mxm\AppData\Local\Temp\a01_zxl9030h\nonexistent.db`
- `C:\Users\Tx@mxm\AppData\Local\Temp\a02_igqrtize\fake\nested\db.db`

Limitación de aislamiento: el script define `create_test_pdf()` pero no la invoca en esta fase. Las pruebas 2B operan sobre filas SQLite temporales con rutas de PDF simuladas; no crearon PDFs sintéticos nuevos. La evidencia de PDFs intactos proviene de la regresión del Bloque 2 (`C23: PASS`, hashes y contenido idénticos), no de una creación de PDF en 2B.

## 5. Ejecución principal

Comando:

```powershell
python scripts/tests/test_f4_0_cleanup_recovery.py
```

Resumen exacto de la consola:

```text
RESULTADOS 2B: 13 PASS, 2 FAIL, 1 WARNING, 7 ERROR, 0 NOT_RUN, 2 INCONCLUSIVE
REGRESIÓN: PASS
EXIT_CODE=1

VALIDACIÓN PARCIAL: alguna prueba crítica no pasó o regresión falló.
```

Advertencias y errores de la propia instrumentación aparecidos durante la ejecución:

```text
No se pudo eliminar backup temporal: ...\test.bak_1796025632
No se pudo eliminar backup temporal: ...\test.bak_1796025633
Error verificando backup: 'sqlite3.Connection' object attribute 'execute' is read-only
No se pudo eliminar backup temporal: ...\test.bak_1796025634
...
Error DB: Base de datos no existe: ...\nonexistent.db. Use create_if_missing=True para inicialización explícita.
Error DB: Base de datos no existe: ...\fake\nested\db.db. Use create_if_missing=True para inicialización explícita.
```

## 6. Resultados por prueba

| ID | Estado | Evidencia funcional observada en esta ejecución |
|---|---|---|
| PHASE0 | PASS | Documentó el flujo real del método. Es inspección, no evidencia funcional; no se usa para el dictamen. |
| B01 | PASS | `clean_derived_data()` devolvió `success=True`; se informaron 3 archivos residuals de backup. |
| B02 | PASS | Limpieza exitosa; `backup_available=True` implica `integrity_check=ok` interno. La verificación explícita no se completó porque V02 terminó en ERROR. |
| B03 | INCONCLUSIVE | No quedó backup residual para inspeccionar; el intento de parchear `conn.execute` produjo `read-only`. |
| B04 | FAIL | Excepción inyectada antes de la limpieza; la comparación de conteos del test falló con `integrity=ok`. No se demostró alteración de datos. |
| B05 | ERROR | El script re-lanzó la excepción inyectada y la capturó como ERROR genérico. |
| R01 | FAIL | La inyección vía `conn.execute` no fue aplicable (`read-only`); el adapter devolvió error con ese mensaje, distinto del esperado por el test. |
| R02 | PASS | Tras el fallo, una conexión nueva e independiente observó los 5 textos de página idénticos a los previos. |
| R03 | PASS | Tras el fallo: `integrity=ok`, `fk_violations=0`. |
| V01 | ERROR | El script re-lanzó la excepción inyectada y la capturó como ERROR genérico. |
| V02 | ERROR | El script re-lanzó la excepción inyectada y la capturó como ERROR genérico. En esta ejecución **no** se demuestra restauración desde backup. |
| V03 | INCONCLUSIVE | Requiere inyección en `Connection.backup`; `sqlite3.Connection.backup` es inmutable. No se modificó código productivo. |
| V04 | ERROR | El script re-lanzó la excepción inyectada y la capturó como ERROR genérico. |
| C01 | PASS | Conexión principal operativa tras limpieza: 2 documentos accesibles. |
| C02 | PASS | 5 conexiones `mode=ro` abiertas y cerradas sin bloqueos. |
| C03 | PASS | Reapertura independiente: 2 documentos, `integrity=ok`. |
| C04 | PASS | Escritura y lectura concurrente exitosas, sin bloqueos persistentes. |
| W01 | WARNING | Backups residuales: `test.bak_1796025640`, `-shm`, `-wal` y `test.bak_cleanup_1796025641`, `-shm`, `-wal`. |
| W02 | ERROR | El script re-lanzó la excepción inyectada y la capturó como ERROR genérico. |
| W03 | PASS | Inyección de `Path.unlink` manejada: `success=True`, 3 backups residuales informados. |
| W04 | PASS | Inventario: 11 archivos; 3 `db*`, 6 `bak*`, 2 otros. |
| A01 | ERROR | El constructor lanzó antes del `try` interno del test; no se validó el valor por defecto. |
| A02 | ERROR | Igual que A01 con ruta anidada inexistente. |
| A03 | PASS | `create_if_missing=True` creó BD y esquema: `documents`, `pages`, `pages_fts`, `artifacts`, `processing_runs`, `job_history`, `settings`, `provider_profiles`, `meta` y tablas auxiliares FTS5. |
| A04 | PASS | Las 5 formas de llamada comprobadas con `create_if_missing=True` fueron compatibles. |

## 7. Hallazgos

1. **Camino exitoso validado funcionalmente.** La limpieza real eliminó datos derivados y mantuvo 2 documentos accesibles; las conexiones principal, auxiliares y de reapertura funcionaron sin bloqueos (C01–C04).
2. **Rollback observado, restauración no concluyente.** R02 y R03 demuestran que, tras un fallo, la BD quedó íntegra y con los textos preservados desde una conexión nueva. El test no distingue entre rollback transaccional y restauración desde backup; V02/V04 terminaron en ERROR, por lo que no se declara restauración desde backup verificada en esta fase.
3. **Inyección de fallos limitada por CPython.** `sqlite3.Connection.execute` y `sqlite3.Connection.backup` son atributos de solo lectura; los intentos de parcheo generaron `'sqlite3.Connection' object attribute 'execute' is read-only`. Parchear `_verify_backup_before_destructive` funciona, pero el patrón de `raise` del script convierte la excepción inyectada en ERROR.
4. **B04 FAIL y A01/A02 ERROR son defectos de instrumentación.** B04 falló en la comparación de conteos del propio test (`integrity=ok` y error inyectado antes de la limpieza). A01/A02 colocaron la construcción del adapter fuera del `try` que debía capturarla. No se corrigieron por estar fuera del alcance de este informe.
5. **Backups temporales en Windows.** `clean_derived_data()` intenta `backup_path.unlink()` pero ignora fallos (`except: pass`). En la ejecución quedaron `.bak_*`, `.bak_*-shm` y `.bak_*-wal`, coherentes con bloqueo de archivos en Windows (W01 WARNING, W04 inventario).
6. **Deuda heredada no reinterpretada.** El Bloque 2 cerró con C17–C20 en `NOT_RUN`. La regresión vuelve a reportarlos `NOT_RUN`; no se cuentan como PASS.
7. **Sin cambios productivos.** La ejecución no modificó el motor; los errores listados corresponden al arnés de pruebas o a límites de la API de SQLite, no a evidencia de pérdida de datos.

## 8. Regresiones ejecutadas

| Comando | Resultado real | Salida relevante |
|---|---|---|
| `python scripts/tests/test_f4_0_cleanup.py` | `EXIT_CODE=0` | `RESULTADOS CLEANUP: 20 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 4 NOT_RUN, 0 INCONCLUSIVE`; `C23: PASS` (PDFs sin cambios); `C24: PASS` (15 tablas antes y después). |
| `python scripts/tests/test_f4_0_cli_connections.py` | `EXIT_CODE=0` | Todas las pruebas críticas PASS, incluidas `T1`–`T6b`, `T5_sig` y `SYNTAX`. |
| `python -m py_compile vendor/document_engine/src/documental/document_engine_adapter.py` | `EXIT_CODE=0` | Sin salida de error. |
| `python -m py_compile scripts/tests/test_f4_0_cleanup.py` | `EXIT_CODE=0` | Sin salida de error. |
| `python -m py_compile scripts/tests/test_f4_0_cleanup_recovery.py` | `EXIT_CODE=0` | Sin salida de error. |

La regresión interna del script 2B también imprimió `Bloque 2: REGRESIÓN PASS`, `Bloque 1: REGRESIÓN PASS` y `Compilación: PASS`.

## 9. Dictamen final

**VALIDACIÓN PARCIAL.**

Motivo: existen evidencias funcionales del camino exitoso, del estado íntegro tras fallo y de la compatibilidad de `create_if_missing`, y las regresiones pasaron; pero las pruebas críticas de inyección, conservación de backup y restauración (B04, B05, R01, V01, V02, V03, V04, W02) no están en PASS. En consecuencia no se emite `VALIDACIÓN COMPLEMENTARIA SATISFACTORIA`.

## 10. No realizado

- No se corrigió `scripts/tests/test_f4_0_cleanup_recovery.py`; sus ERROR/FAIL/INCONCLUSIVE se documentan tal cual.
- No se modificó código productivo para hacer inyectables `Connection.execute` o `Connection.backup`.
- No se habilitó `btn_clean`, no se integró la limpieza en la GUI y no se iniciaron F4-1 ni F-04.
- No se hicieron commits ni operaciones Git destructivas.
- No se alteraron la base real, los PDFs originales, los backups reales ni `None-shm` / `None-wal`.

---

Cierre: esta validación queda parcial por límites del arnés y de la API de SQLite; la corrección de las pruebas de inyección queda como trabajo pendiente separado.
