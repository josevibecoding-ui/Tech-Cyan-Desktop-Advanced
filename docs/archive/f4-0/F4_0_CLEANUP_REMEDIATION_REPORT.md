# Informe de Remediación F4-0 Bloque 3

`clean_derived_data()`: atomicidad, recuperación posterior al commit y cierre de conexiones auxiliares

## 1. Identificación del entorno

- Fecha: 2026-11-30.
- Sistema: Windows 11 x64; PowerShell 7.
- Python: 3.12.5.
- Rama: `main`.
- HEAD antes y después: `ae4e7319759a2d663150dd82d4f2f4fe007269fc`.
- Motor importado desde: `vendor/document_engine/src`.
- Script ejecutado: `scripts/tests/test_f4_0_cleanup_recovery.py`.
- Informe 2C de referencia, no sobrescrito: `docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md`.
- Informe de implementación original, no sobrescrito: `docs/audits/F4_0_CLEANUP_IMPLEMENTATION_REPORT.md`.
- Informe nuevo: `docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md`.

## 2. Estado de Git antes y después

Estado inicial observado al iniciar este bloque:

```text
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? scripts/audits/
?? test_import.py
```

El cambio productivo ya presente al inicio era la línea `raise` de D1 añadida en la etapa previa. Los archivos no rastreados preexistentes quedaron intactos, incluidos `None-shm` y `None-wal`.

Estado final: los dos archivos modificados siguen siendo los autorizados; se añade este informe como archivo nuevo. HEAD, rama y commits no cambiaron. No se ejecutó Git destructivo (`reset`, `restore`, `clean`, `checkout`, `stash`, `rebase`, `merge`, `commit`).

## 3. Archivos modificados

| Archivo | Uso | Cambio |
|---|---|---|
| `vendor/document_engine/src/documental/document_engine_adapter.py` | Productivo autorizado | Remediación de D1, D2 y D3 dentro de `clean_derived_data()` y su auxiliar `_verify_backup_before_destructive()`. |
| `scripts/tests/test_f4_0_cleanup_recovery.py` | Pruebas autorizadas | Se incorporaron D1-T02, D2-T03 y D3-T02/T03; se actualizaron W01, W02, V06 y W05 al contrato corregido; se añadió compilación de `database.py` como regresión. |
| `docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md` | Informe obligatorio | Nuevo; no reemplaza informes anteriores. |

`vendor/document_engine/src/documental/database.py` no se modificó. Su compilación se ejecutó solo como comprobación de regresión, porque `Repository.unit_of_work()` ya cierra su conexión en `finally`.

No se modificaron `src/tech_cyan/ui/main_window.py`, `models.py`, `operations/update.py`, `cli.py`, `pyproject.toml`, `AGENTS.md`, documentación arquitectónica, configuración general, dependencias, PDFs originales ni datos reales.

## 4. Diagnóstico de D1, D2 y D3

| Defecto | Causa raíz | Evidencia previa | Corrección |
|---|---|---|---|
| D1 | El `except` interno de la limpieza capturaba la excepción y permitía que `unit_of_work()` terminara con commit. | R01/R02 en 2C: textos 5→0 y FTS 4→0 con `success=False`. | Se conservó el `raise` añadido antes de este bloque; la excepción llega al límite transaccional y `unit_of_work()` hace rollback. |
| D2 | El fallo de verificación posterior al commit solo se agregaba a `errors`; la BD ya limpia no se restauraba. | V06 en 2C: estado final con textos=0 y FTS=0. | El error post-commit se informa y se relanza hacia la ruta exterior de restauración con SQLite Backup API. |
| D3 | `with sqlite3.connect(...)` confirma la transacción pero no cierra el objeto `Connection`. Además, `unlink` fallido se eliminaba con `except: pass`. | C01/W01 en 2C: 6 conexiones creadas, 1 cerrada; backup principal con `-shm` y `-wal` residuales. | Cierre explícito en `try/finally`; limpieza del backup y sus auxiliares solo después de cerrar conexiones; error de `unlink` informado en `errors`. |

También se comprobó que la copia previa de verificación usaba `shutil.copy2`. Se sustituyó por SQLite Backup API para cumplir la restricción de no usar `shutil.copy`/`copy2` como respaldo de la base SQLite.

## 5. Matriz de causas y pruebas

| Defecto | Archivo | Método | Causa | Corrección prevista | Prueba |
|---|---|---|---|---|---|
| D1 | `document_engine_adapter.py` | `clean_derived_data()` | Excepción capturada dentro de `unit_of_work()` | Propagar al límite transaccional | R01, R02, D1P, D1F |
| D2 | `document_engine_adapter.py` | `clean_derived_data()` | Fallo post-commit no redirigido a restauración | Relanzar y restaurar con backup verificado | V01, V03, V04, V06, D2R |
| D3 | `document_engine_adapter.py` | `clean_derived_data()`, `_verify_backup_before_destructive()` | Conexiones sin `close()`; `unlink` silencioso | Cierre determinista y error explícito | C01, C05, C06, W01, W02, W04, W05 |

## 6. Cambios productivos realizados

En `vendor/document_engine/src/documental/document_engine_adapter.py`:

1. D1: se mantiene el `raise` dentro del `except` de la limpieza, de modo que una excepción SQL real cancele la transacción.
2. D2: la verificación post-commit ahora falla de forma explícita y entra en la ruta exterior de recuperación; la restauración usa `src.backup(dst)`.
3. D2: si la restauración falla, el resultado informa `restauración no disponible`, conserva el backup y no lo elimina.
4. D3: todas las conexiones auxiliares de verificación, creación de backup y restauración se cierran en `finally`.
5. D3: `remove_backup_files()` elimina el backup y sus archivos `-wal`/`-shm` solo después del cierre de conexiones; si falla, agrega el error al resultado.
6. La verificación previa usa SQLite Backup API en lugar de `shutil.copy2`.
7. No se cambiaron `CleanupReportDTO`, el esquema, el constructor, `create_if_missing=False` por defecto ni las cinco formas de construcción A04.

## 7. Pruebas dirigidas ejecutadas

Comando principal, desde la raíz:

```powershell
python scripts/tests/test_f4_0_cleanup_recovery.py
```

Resumen exacto de la ejecución final:

```text
RESULTADOS BLOQUE 3: 31 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 1 NOT_RUN, 0 BLOCKED, 0 INCONCLUSIVE
Críticos no PASS: ninguno
Regresiones fallidas: ninguna

DICTAMEN: REMEDIACIÓN SATISFACTORIA

EXIT_CODE=0
```

Todas las pruebas usaron bases temporales, PDFs sintéticos, snapshots completos por contenido de nueve tablas y conexiones SQLite independientes. No se usaron bases, colecciones ni backups reales.

## 8. Resultados completos

| ID | Estado | Evidencia funcional |
|---|---|---|
| B01 | PASS | Backup principal creado con SQLite Backup API; verificación RO previa y posterior; snapshot inicial registrado. |
| B02 | PASS | Backup conservado íntegro: `integrity=ok`, `fk=0`, tamaño 106496 bytes. |
| B03 | PASS | Hash del backup idéntico al snapshot previo; las nueve tablas coinciden. |
| B04 | PASS | Fallo inyectado al crear `*.bak_cleanup_*`; `success=False`; snapshot idéntico. |
| B05 | PASS | Fallo inyectado en verificación RO; `success=False`, `error=BackupError`; snapshot idéntico. |
| R01 | PASS | Trigger real `RAISE(ABORT, ...)` en artefactos; `success=False`; textos y FTS preservados. |
| R02 | PASS | Conexión independiente tras cerrar el adapter: hash idéntico al inicial; nueve tablas coinciden. |
| R03 | PASS | `integrity=ok`, `fk=0`; la integridad no se usa como prueba de rollback. |
| V01 | PASS | Fallo al salir de `unit_of_work`: commit observado con textos=0 y FTS=0; mensaje de BD restaurada. |
| V02 | PASS | Backup leído desde conexión independiente; hash y contenido idénticos al snapshot. |
| V03 | PASS | Tras commit real y excepción, restauración confirmada por contenido y hash. |
| V04 | PASS | Reapertura independiente: nueve tablas idénticas, `integrity=ok`, `fk=0`. |
| V05 | NOT_RUN | No aplicable: la restauración existe y se ejecutó en V03/V04. |
| V06 | PASS | Fallo de verificación post-commit: commit textos=0/FTS=0 y estado final textos=5/FTS=4 tras restauración. |
| W01 | PASS | Backup principal, `-wal` y `-shm` eliminados; `residuales=[]`. |
| W02 | PASS | Fallo de `unlink` informado; `success=False`; backup íntegro conservado; limpieza aplicada. |
| W03 | PASS | Antes de eliminar el backup se observan 5 textos: la restauración ocurrió primero. |
| W04 | PASS | Inventario de temporales; los restantes corresponden a escenarios con conservación forzada. |
| W05 | PASS | Error de `unlink` informado en el resultado; backup conservado. |
| A01 | PASS | `create_if_missing=False` por defecto; sin DB, WAL, SHM ni archivos creados. |
| A02 | PASS | Ruta anidada inexistente: `InitializationError`; sin directorio ni archivo creado. |
| A03 | PASS | `create_if_missing=True` crea BD y esquema completo. |
| A04 | PASS | Cinco formas de construcción compatibles. |
| C01 | PASS | 8 conexiones creadas en éxito; todas cerradas. |
| C02 | PASS | Cinco conexiones RO nuevas abiertas y cerradas sin error. |
| C03 | PASS | Reapertura independiente: 2 documentos, `integrity=ok`. |
| C04 | PASS | Escritura y lectura independientes sin bloqueos persistentes. |
| D1P | PASS | D1-T02: fallo real al actualizar páginas; snapshot idéntico desde conexión nueva. |
| D1F | PASS | D1-T02: `SQLITE_DENY` sobre `pages_fts`; snapshot idéntico desde conexión nueva. |
| D2R | PASS | D2-T03: fallo controlado en la segunda apertura RW del backup; backup conservado; mensaje explícito. |
| C05 | PASS | D3-T02: 11 auxiliares cerradas ante fallo de limpieza; principal cerrada con `adapter.close()`. |
| C06 | PASS | D3-T03: 10 auxiliares cerradas durante recuperación; principal cerrada con `adapter.close()`. |

## 9. Evidencia de rollback

R01 usa un trigger SQLite temporal que aborta la eliminación de artefactos derivados. D1P usa un trigger que aborta la actualización de páginas. D1F usa la autorización de SQLite para denegar `DELETE` sobre `pages_fts`. En los tres casos:

- la operación devuelve `success=False`;
- las nueve tablas se comparan por contenido contra el snapshot inicial;
- la conexión de verificación se abre después de cerrar el adapter;
- `integrity_check=ok` y `foreign_key_check` queda vacío.

El cambio decisivo fue propagar la excepción hasta `unit_of_work()`, no solo comprobar que existe `rollback()`.

## 10. Evidencia de restauración posterior al commit

V01 y V03 observan una sonda independiente en la salida de `unit_of_work()`: la limpieza ya fue commiteada (textos=0, FTS=0) antes de inyectar el fallo. Después, el manejador real:

1. cierra el repositorio;
2. restaure desde el backup verificado con SQLite Backup API;
3. reabre el repositorio;
4. elimina el backup solo cuando la restauración terminó.

V03, V04 y V06 confirman desde conexiones nuevas que las nueve tablas vuelven al contenido original, con integridad y claves foráneas correctas. W03 observa 5 textos en el momento de eliminar el backup, lo que demuestra que la eliminación no precedió a la restauración.

D2R inyecta un fallo en la apertura RW del backup durante la restauración. El resultado no informa éxito, conserva el backup y clasifica el estado como `restauración no disponible`.

## 11. Evidencia de cierre de conexiones

El arnés instrumenta `sqlite3.connect` sin modificar `sqlite3.Connection.execute` ni `sqlite3.Connection.backup`. Cada conexión abierta se prueba con `SELECT 1`; una `ProgrammingError` confirma que fue cerrada.

- C01: 8 conexiones en éxito, todas cerradas.
- C05: 11 conexiones auxiliares en fallo de limpieza, todas cerradas; la conexión principal del repositorio se clasifica por separado y se cierra con `adapter.close()`.
- C06: 10 conexiones auxiliares durante recuperación, todas cerradas; la principal también queda cerrada al final.

La instrumentación se restaura en `finally` y no sustituye `clean_derived_data()`.

## 12. Evidencia de eliminación de backups temporales

W01 exige ahora `residuales=[]`, no solo la ausencia del archivo principal. Tras cerrar todas las conexiones, `remove_backup_files()` elimina el backup y sus archivos `-wal`/`-shm`; la prueba verifica físicamente que no queda ninguno.

W02 inyecta fallo controlado de `Path.unlink()`. El resultado informa el problema, mantiene `success=False`, conserva el backup íntegro y no afirma que todos los temporales fueron eliminados. W05 confirma el mismo comportamiento sin usar inspección estática como evidencia de PASS.

W04 documenta el inventario; los archivos `-shm`/`-wal` que aparecen allí pertenecen a escenarios con conservación forzada del backup, no a una limpieza normal.

## 13. Regresiones

| Comando | Resultado real |
|---|---|
| `python scripts/tests/test_f4_0_cleanup_recovery.py` | `EXIT_CODE=0`; 31 PASS, 0 FAIL, 1 NOT_RUN. |
| `python scripts/tests/test_f4_0_cleanup.py` | `EXIT_CODE=0`; `VALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS`. C17–C20 siguen `NOT_RUN`. |
| `python scripts/tests/test_f4_0_cli_connections.py` | `EXIT_CODE=0`; `VALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS`. |
| `python -m py_compile vendor/document_engine/src/documental/document_engine_adapter.py` | `EXIT_CODE=0`. |
| `python -m py_compile vendor/document_engine/src/documental/database.py` | `EXIT_CODE=0`; comprobación de regresión, archivo no modificado. |
| `python -m py_compile scripts/tests/test_f4_0_cleanup_recovery.py` | `EXIT_CODE=0`. |

Ninguna regresión falló. No se convirtió ningún `NOT_RUN` en PASS.

## 14. Limitaciones y dictamen final

Limitaciones:

- V05 permanece `NOT_RUN`; no forma parte de los criterios de aceptación del Bloque 3.
- C17–C20 siguen `NOT_RUN` en la regresión del Bloque 2; no se reinterpretan.
- D1F usa denegación SQL sobre `pages_fts` porque SQLite no permite triggers en tablas virtuales FTS5; la ejecución es real y no sustituye `clean_derived_data()`.
- No se revisó `reindex_collection()` porque no es auxiliar de `clean_derived_data()` y queda fuera de este bloque.
- No se habilitó `btn_clean`, no se integró limpieza en la GUI, no se iniciaron F4-1 ni F-04 y no se hizo commit.

**DICTAMEN: REMEDIACIÓN SATISFACTORIA.**

D1, D2 y D3 quedaron demostrados mediante pruebas funcionales con snapshots completos, conexiones independientes, inyecciones reales y verificación física de archivos. Las regresiones del Bloque 2, Bloque 1 y las tres compilaciones pasaron. El trabajo se detiene aquí; cualquier fase posterior requiere autorización expresa.
