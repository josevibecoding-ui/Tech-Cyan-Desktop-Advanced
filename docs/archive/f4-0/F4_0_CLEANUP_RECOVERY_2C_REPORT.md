# Informe de Validación Complementaria F4-0 Bloque 2C

`clean_derived_data()`: arnés corregido, rollback, restauración desde backup, conexiones, backups temporales en Windows y `create_if_missing`

## 1. Identificación

- Fecha: 2026-11-30.
- Python: 3.12.5.
- Rama: `main`.
- HEAD: `ae4e7319759a2d663150dd82d4f2f4fe007269fc`.
- Repositorio: ruta relativa al proyecto.
- Motor importado desde: `vendor/document_engine/src`.
- Script corregido y ejecutado: `scripts/tests/test_f4_0_cleanup_recovery.py`.
- Informe nuevo: `docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md`.
- Informe 2B de referencia, no sobrescrito: `docs/audits/F4_0_CLEANUP_RECOVERY_REPORT.md`.

## 2. Alcance respetado

Se corrigió únicamente el arnés de pruebas y se creó este informe. No se modificaron `vendor/document_engine/src/documental/document_engine_adapter.py`, `database.py`, `models.py`, `operations/update.py`, `cli.py`, `src/tech_cyan/ui/main_window.py`, `pyproject.toml`, configuración productiva ni dependencias.

No se tocaron PDFs originales, colecciones reales, bases reales, backups reales, `None-shm` ni `None-wal`. No se crearon `__init__.py`, no se instalaron dependencias, no se hicieron commits y no se ejecutó Git destructivo (`reset`, `restore`, `clean`, `checkout`, `stash`, `rebase`, `merge`, `commit`). No se habilitó `btn_clean`, no se integró la limpieza en la GUI y no se iniciaron F4-1 ni F-04.

Estado de Git verificado antes y después: `scripts/tests/test_f4_0_cleanup_recovery.py` aparece como modificado; el HEAD permanece en `ae4e731`. Los archivos no rastreados preexistentes (`INFORME_IMPLEMENTACION_F4_0.md`, `PROMPT_02_PLAN_DE_CORRECCION.md`, `_tmp_check_reindex2.py`, `scripts/audits/`, `test_import.py`, `None-shm`, `None-wal`) quedaron intactos.

## 3. Criterio de evidencia

Se cuenta como PASS solo una observación funcional producida durante la ejecución real: SQLite temporal, `clean_derived_data()` real del adapter, conexiones reales y comparación de contenido de todas las tablas relevantes. No se aceptan como PASS la inspección estática, `inspect.getsource`, la existencia de `backup()`/`rollback()`/`try-except`, la existencia de un backup, un `exit code` 0 aislado, excepciones capturadas sin verificar persistencia, mocks que sustituyan el método bajo prueba ni comparaciones de solo conteos.

Estados emitidos por el script: `PASS`, `FAIL`, `WARNING`, `ERROR`, `NOT_RUN`, `BLOCKED`, `INCONCLUSIVE`. No se reinterpretó ningún estado. `V05` quedó `NOT_RUN` porque el mecanismo de restauración existe y fue ejecutado en V03/V04; no se cuenta como PASS.

## 4. Matriz Fase 0 — correcciones del arnés

| ID anterior | Problema observado | Causa confirmada | Corrección del test |
|---|---|---|---|
| B04 | FAIL pese a error inyectado; comparaba conteos, no contenido | Parcheaba `shutil.copy2`, que afecta a `_verify_backup_before_destructive()`, no a la creación real del backup SQLite | Inyectar fallo en la apertura RW de `*.bak_cleanup_*` envolviendo `sqlite3.connect`; comparar snapshots completos por contenido |
| B05 | ERROR; excepción inyectada mal clasificada | El arnés re-lanzaba la excepción fuera del flujo del adapter, en vez de dejarla propagar desde la verificación | La excepción se propaga desde la conexión RO; se exige `success=False`, `BackupError` y snapshot idéntico |
| R01 | Sin fallo real; intento previo de parchear `Connection.execute` | `sqlite3.Connection.execute` es inmutable en CPython (`read-only`) | Trigger SQLite temporal `BEFORE DELETE ON artifacts` con `RAISE(ABORT, 'F4_0_TEST_INJECTED_FAILURE')`; no se sustituye `clean_derived_data()` |
| V01 | ERROR; inyección en punto previo al commit | Se inyectaba en la primera verificación RO del backup, antes de cualquier cambio destructivo | Envoltorio compatible de `repo.unit_of_work` que falla al salir, después del commit; se observa la BD ya limpia (`textos=0`, `fts=0`) |
| V02 | ERROR; backup no inspeccionado por contenido | El arnés re-lanzaba la excepción y no conservaba el backup principal | `keep_cleanup_backup()` provoca fallo controlado de `Path.unlink`; se compara snapshot completo e `integrity_check` desde conexión nueva |
| V03 | INCONCLUSIVE; `Connection.backup` inmutable | No es posible parchear el método nativo ni sustituir la restauración pretendida | Nuevo punto de inyección en la salida de `unit_of_work`; se demuestra commit previo más restauración desde backup con snapshot final idéntico |
| V04 | ERROR; verificación dependía de una excepción no integrada | Misma limitación que V03 | Cierre del adapter y reapertura independiente; comparación de las nueve tablas, `integrity_check` y `foreign_key_check` |
| W02 | ERROR; conservación de backup simulada | Fallo de `unlink` lanzado fuera de la ejecución del adapter | `keep_cleanup_backup()` envuelve la llamada real; se verifica backup íntegro, `success=True` y limpieza aplicada |
| A01 | ERROR; constructor fuera del `try` | `Adapter(db_path=...)` se construía antes del bloque que debía capturar `InitializationError` | Constructor dentro del `try`, `adapter=None`, captura de `InitializationError` y comprobación de que no se crearon DB, WAL ni SHM |
| A02 | ERROR; misma causa con ruta anidada inexistente | Igual que A01, más creación accidental de directorios | Constructor dentro del `try`; se comprueba que no se crean el directorio ni el archivo |

## 5. Aislamiento y rutas observadas

El script usa `tempfile.mkdtemp(prefix=...)`, crea dos PDFs sintéticos con `create_test_pdf()` y configura `documental.config` con `TCDA_DATABASE_PATH`, `TCDA_WORKSPACE_ROOT` y `TCDA_COLLECTION_SOURCE` temporales. La BD se inicializa con `Repository(create_if_missing=True)`. Todas las rutas quedan bajo el temporal de Windows, fuera del repositorio; en este informe se resumen como `<TEMP>/<prefijo>_...`.

Datos sembrados por prueba: 2 documentos, 5 páginas con textos/metadatos derivados, 4 filas FTS5, 3 artefactos, 1 ejecución, 1 ajuste, 1 perfil, 1 fila `meta` y 1 historial. La comparación cubre `documents`, `pages`, `pages_fts`, `artifacts`, `processing_runs`, `settings`, `provider_profiles`, `meta` y `job_history`, más integridad y claves foráneas.

Durante la ejecución aparecieron mensajes del motor como `No se pudo eliminar backup temporal: <TEMP>/.../test.bak_*`, `Rollback falló: F4_0_TEST_INJECTED_BACKUP_CREATION`, `Error verificando backup: F4_0_TEST_INJECTED_BACKUP_VERIFY` y `Error DB: Base de datos no existe: <TEMP>/...`. Son esperados en los escenarios inyectados; no implican acceso a datos reales.

## 6. Instrumentación utilizada

- `patched_connect()`: envuelve la función de módulo `sqlite3.connect` para observar aperturas RW/RO e inyectar fallos en puntos concretos.
- `patched_attr()`: envuelve `repo.unit_of_work` sin sustituir `clean_derived_data()`; el envoltorio fuerza un error después de que la transacción real haya hecho commit.
- `artifact_delete_trigger()`: trigger SQLite temporal para provocar un fallo SQL real dentro de la limpieza.
- `keep_cleanup_backup()`: fallo controlado de `Path.unlink` para conservar el backup principal y poder inspeccionarlo.
- `snapshot_db()` / `compare_snapshots()`: capturan contenido completo por tabla, no solo conteos.
- Conexiones independientes creadas después de cerrar el adapter para verificar persistencia, integridad y restauración.

No se parchearon `sqlite3.Connection.execute` ni `sqlite3.Connection.backup`; no se sustituyó el método bajo prueba; no se simuló la restauración que se pretende validar.

## 7. Ejecución principal

Comando ejecutado desde la raíz del repositorio:

```powershell
python scripts/tests/test_f4_0_cleanup_recovery.py
```

Resumen exacto de la consola:

```text
RESULTADOS 2C: 21 PASS, 5 FAIL, 0 WARNING, 0 ERROR, 1 NOT_RUN, 0 BLOCKED, 0 INCONCLUSIVE
Críticos no PASS: ['R01', 'R02', 'V06', 'C01']
Regresiones fallidas: ninguna
DICTAMEN: VALIDACIÓN FALLIDA
EXIT_CODE=1
```

El `EXIT_CODE=1` es coherente con los defectos confirmados; no se aumentó artificialmente el número de PASS.

## 8. Resultados por prueba

| ID | Estado | Evidencia funcional observada |
|---|---|---|
| B01 | PASS | `success=True`; 1 apertura RW y 2 verificaciones RO del backup; snapshot inicial registrado. |
| B02 | PASS | Backup conservado íntegro: `integrity=ok`, `fk=0`, `size=106496`. |
| B03 | PASS | Backup y snapshot previo con hash idéntico (`d7e2675c2cd99435...`); las nueve tablas coinciden. |
| B04 | PASS | Fallo inyectado al crear `*.bak_cleanup_*`; `success=False`; snapshot idéntico (`f3abff88286195e6...`). |
| B05 | PASS | Fallo inyectado en verificación RO; `success=False`, `error=BackupError`; snapshot idéntico. |
| R01 | FAIL | Trigger `F4_0_TEST_INJECTED_FAILURE`: `success=False` pero textos 5→0 y FTS 4→0; la excepción se capturó dentro del `unit_of_work` y se commiteó una limpieza parcial. |
| R02 | FAIL | Conexión independiente tras cerrar el adapter confirma `pages` y `pages_fts` alterados; no hay rollback. |
| R03 | PASS | `integrity=ok`, `fk=0` tras el fallo; la integridad no se usa como prueba de rollback. |
| V01 | PASS | Fallo en salida de `unit_of_work`: observado commit con textos=0 y FTS=0; mensaje `Limpieza falló, BD restaurada: F4_0_TEST_INJECTED_POST_COMMIT_UOW`. |
| V02 | PASS | Backup conservado e inspeccionado desde conexión nueva: hash de snapshot y backup idénticos (`0febe7fb7590b853...`), `integrity=ok`. |
| V03 | PASS | Tras commit real y excepción, restauración confirmada: todas las tablas coinciden con el estado inicial; hash final `5ad1613273ae60c2...`. |
| V04 | PASS | Reapertura independiente: nueve tablas idénticas, `integrity=ok`, `fk=0`; hash original y restaurado iguales (`255d5fa484509ef6...`). |
| V05 | NOT_RUN | No aplicable: el mecanismo de restauración existe y se ejecutó en V03/V04. |
| V06 | FAIL | Fallo en verificación post-commit: commit con textos=0 y FTS=0; estado final sigue limpio; no se restaura. |
| W01 | FAIL | Backup principal `-shm` y `-wal` residuales pese a `success=True`; 6 conexiones creadas, solo 1 cerrada. |
| W02 | PASS | Fallo controlado de `unlink` ignorado por el motor: `success=True`, backup íntegro conservado, textos restantes=0. |
| W03 | PASS | Al eliminar el backup tras la recuperación, una conexión independiente observa 5 textos restaurados. |
| W04 | PASS | Inventario: 11 archivos (1 DB, 3 `-wal`, 3 `-shm`, 6 con `bak` en el nombre, 2 PDFs). |
| W05 | PASS | `unlink` fallido ignorado por el motor; comportamiento documentado, no corregido. |
| A01 | PASS | `Adapter(db_path=...)` sin `create_if_missing` lanza `InitializationError`; no se crean DB, WAL ni SHM. |
| A02 | PASS | Ruta anidada inexistente: `InitializationError`; no se crean directorio ni archivo. |
| A03 | PASS | `create_if_missing=True` crea BD y esquema completo, incluidas tablas auxiliares FTS5. |
| A04 | PASS | 5 formas de llamada compatibles: GUI sin argumentos, `db_path`, `collection_root`, `ai_provider` y creación explícita. |
| C01 | FAIL | 6 conexiones auxiliares creadas durante la limpieza, solo 1 cerrada; el resto permanece abierta. |
| C02 | PASS | 5 conexiones RO nuevas abiertas y cerradas sin error tras la limpieza. |
| C03 | PASS | Reapertura independiente: 2 documentos, `integrity=ok`. |
| C04 | PASS | Escritura y lectura independientes sin bloqueos persistentes. |

## 9. Rollback transaccional: evidencia y defecto

R01 y R02 usan un trigger SQLite real que aborta al borrar artefactos derivados. La excepción ocurre dentro del bloque `try` interno de `clean_derived_data()`, que la convierte en una entrada de `errors` y permite que `unit_of_work` termine con commit. Desde una conexión nueva se observa que los textos pasaron de 5 a 0 y las filas FTS de 4 a 0. Por tanto, el mensaje de error no implica conservación de datos.

R03 confirma integridad SQLite y claves foráneas, pero esa comprobación no demuestra rollback y no se usa para cambiar el estado de R01/R02.

Defecto D1 confirmado: un fallo durante la limpieza genera un resultado fallido **después** de haber aplicado y persistido parcialmente la limpieza. Requiere modificar código productivo no autorizado en este bloque.

## 10. Restauración desde backup: evidencia funcional

La distinción solicitada quedó demostrada:

1. V02 conserva el backup principal y lo lee desde una conexión independiente; el contenido coincide con el snapshot previo por tabla y hash.
2. V01/V03 inyectan el fallo en la salida de `unit_of_work`, es decir, después de que la limpieza fue commiteada. La sonda observó textos=0 y FTS=0 en ese instante.
3. El manejador externo de `clean_derived_data()` cerró el repositorio, restauró mediante la API SQLite `src.backup(dst)` y reabrió el repositorio.
4. V03 y V04 verifican desde conexiones nuevas que las nueve tablas vuelven a coincidir con el estado original y que `integrity_check=ok`, `foreign_key_check` vacío.
5. W03 observa, en el momento de borrar el backup, que la BD principal ya tiene 5 textos, es decir, la restauración ocurrió antes de eliminar la copia.

Esta evidencia no depende de inspección de código ni de la existencia del archivo de backup.

## 11. Backups temporales en Windows y conexiones auxiliares

C01 registró 6 conexiones creadas durante una limpieza exitosa y solo 1 cerrada. El patrón productivo `with sqlite3.connect(...)` confirma la transacción pero no cierra el objeto `Connection`; solo `Repository.unit_of_work()` cierra la suya.

Como consecuencia, W01 encontró el backup principal junto con sus archivos `-shm` y `-wal` después de una limpieza exitosa: los handles abiertos en Windows bloquearon `backup_path.unlink()`. W05 confirma que el motor ignora esa excepción de eliminación (`except: pass`) y devuelve `success=True`. W04 documenta el inventario resultante.

Defecto D2 confirmado: fugas de conexiones auxiliares y limpieza no fiable de backups temporales en Windows. No se corrigió por estar fuera del alcance autorizado.

## 12. `create_if_missing` y compatibilidad

A01 y A02 demuestran que el valor por defecto es `False`: una BD inexistente, incluso en ruta anidada, produce `InitializationError` sin crear archivos, WAL, SHM ni directorios. A03 demuestra que la creación explícita con `create_if_missing=True` genera el esquema completo. A04 verifica que las formas de construcción ya usadas por GUI, CLI/tests y creación explícita siguen funcionando.

No se habilitó `btn_clean` ni se integró la limpieza en la GUI.

## 13. Regresiones ejecutadas

| Comando | Resultado real | Salida relevante |
|---|---|---|
| `python scripts/tests/test_f4_0_cleanup.py` | `EXIT_CODE=0` | `VALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS`; C17–C20 siguen `NOT_RUN`. |
| `python scripts/tests/test_f4_0_cli_connections.py` | `EXIT_CODE=0` | `VALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS`. |
| `python -m py_compile vendor/document_engine/src/documental/document_engine_adapter.py` | `EXIT_CODE=0` | Sin errores. |
| `python -m py_compile scripts/tests/test_f4_0_cleanup.py` | `EXIT_CODE=0` | Sin errores. |
| `python -m py_compile scripts/tests/test_f4_0_cleanup_recovery.py` | `EXIT_CODE=0` | Sin errores. |

Las regresiones internas del script 2C también imprimieron `Bloque 2: PASS`, `Bloque 1: PASS` y las tres compilaciones en PASS. Ninguna regresión falló.

## 14. Defectos productivos confirmados

| ID | Defecto | Evidencia | Impacto |
|---|---|---|---|
| D1 | Excepción dentro de la limpieza capturada internamente; `unit_of_work` hace commit parcial | R01/R02: textos 5→0 y FTS 4→0 con `success=False` | Una operación informada como fallida deja datos derivados borrados; pendiente de autorización para mover el manejo de errores fuera de la transacción o relanzar |
| D2 | Fallo de verificación post-commit no dispara restauración | V06: excepción en verificación RO posterior al commit; estado final sigue con textos=0 y FTS=0 | El mecanismo `backup-confirmar-restore` no es fail-safe en ese punto |
| D3 | Conexiones auxiliares `sqlite3.connect` no cerradas | C01: 6 creadas, 1 cerrada; W01: backup principal, `-shm` y `-wal` residuales | Fugas de handles y limpieza no fiable de backups temporales en Windows; W05 documenta que `unlink` fallido se ignora |

Estos defectos están en archivos productivos de solo lectura para este bloque. No se aplicaron parches, reacomodos ni cambios de configuración para ocultarlos.

## 15. No realizado y pendiente

- No se modificó código productivo, configuración ni dependencias.
- No se corrigió D1, D2 ni D3; requieren autorización específica y delimitada.
- No se reinterpretaron C17–C20 como PASS; siguen `NOT_RUN` en la regresión del Bloque 2.
- No se hicieron commits ni operaciones Git destructivas.
- No se habilitó `btn_clean`, no se integró la limpieza en la GUI y no se iniciaron F4-1 ni F-04.
- No se ejecutaron pruebas contra la colección real ni contra bases o backups reales.

## 16. Dictamen final

**VALIDACIÓN FALLIDA.**

Motivo: la corrección del arnés permitió demostrar funcionalmente la restauración real desde backup (V01/V03/V04/W03) y la compatibilidad de `create_if_missing` (A01–A04), con regresiones en PASS. Sin embargo, se confirmaron tres defectos productivos (D1, D2 y D3) que producen estados FAIL en R01/R02, V06, W01 y C01. En consecuencia no se emite `VALIDACIÓN COMPLEMENTARIA SATISFACTORIA` ni `VALIDACIÓN PARCIAL`.

El trabajo se detiene aquí, sin commit y sin pasar a la siguiente fase, a la espera de autorización específica para corregir los defectos productivos.
