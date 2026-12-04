# Informe de Remediación F4-0 — Bloque 5

Corrección de AUD-01 y AUD-02, revisión de AUD-03, AUD-04 y AUD-05 sobre
`clean_derived_data()`.

## 1. Identificación del entorno

- Fecha: 2026-11-30.
- Sistema declarado: Windows 11 x64; PowerShell 7.
- Python usado en las ejecuciones: 3.12.5.
- Rama: `main`.
- HEAD de referencia y final: `ae4e7319759a2d663150dd82d4f2f4fe007269fc`.
- Modalidad: edición limitada a los archivos autorizados; sin commit.
- Todas las ejecuciones usaron bases SQLite temporales, PDFs sintéticos y directorios aislados.
- No se accedió a colecciones reales, bases reales ni backups del usuario.

## 2. Estado Git inicial

```text
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? scripts/audits/
?? test_import.py
```

Sin cambios staged. HEAD coincidía con el de referencia. Los dos archivos modificados ya
estaban presentes antes de este bloque, procedentes del Bloque 3 y del arnés previo.

## 3. Estado Git final

```text
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? docs/audits/F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md
?? scripts/audits/
?? test_import.py
```

HEAD y rama sin cambios. `git diff --cached --name-only` vacío. Único archivo nuevo: este
informe. Los untracked preexistentes se conservaron. `None-shm` y `None-wal` solo aparecieron
en `git status`; no se abrieron, copiaron, movieron ni eliminaron. No se usaron `checkout`,
`switch`, `reset`, `restore`, `clean`, `stash`, `commit`, `rebase` ni `merge`.

## 4. Diagnóstico de AUD-01 y AUD-02

Confirmados por lectura previa a la edición (`document_engine_adapter.py:2584-2777`):

- **AUD-01:** el manejador externo llamaba a `sqlite3.connect(str(backup_path))` sin exigir
  `backup_verified`, existencia ni integridad. Una falla de creación/verificación podía
  convertir esa apertura en una BD vacía y copiarla sobre la principal.
- **AUD-02:** `src.backup(dst)` se ejecutaba y el backup se eliminaba sin una verificación
  interna de integridad, claves foráneas y contenido. V03/V04 verificaban desde el arnés,
  no desde el producto.

El diagnóstico se repitió antes de editar: rama/HEAD, diff, `clean_derived_data()` completo,
helper compartido, `Repository.unit_of_work()` (`database.py:164-181`), `CleanupReportDTO`
(`models.py:202-211`) y `OperationResult` (`models.py:10-32`).

## 5. Archivos modificados

| Archivo | Cambio |
|---|---|
| `vendor/document_engine/src/documental/document_engine_adapter.py` | Nuevos auxiliares privados y reescritura de `clean_derived_data()` con estados de backup, abortos tempranos y verificación interna de restauración. `reindex_collection()` y `_verify_backup_before_destructive()` sin cambios. |
| `scripts/tests/test_f4_0_cleanup_recovery.py` | B04 reescrito; V07–V11 y RI01 añadidos; constantes de inyección y registro de escenarios actualizados. |

No se modificaron `database.py`, `models.py`, `test_f4_0_cleanup.py`,
`test_f4_0_cli_connections.py`, `main_window.py`, configuración, datos ni PDFs.

## 6. Descripción de la solución

- `has_valid_backup()` (`document_engine_adapter.py:2642`) exige cuatro condiciones:
  `backup_verified=True`, estado distinto de `deleted`, archivo existente y tamaño mayor que cero.
- `remove_backup_files(authorized)` (`:2649`) solo borra si hay autorización explícita **y**
  `has_valid_backup()` es verdadero; acumula errores de `unlink` y solo cambia el estado a
  `deleted` si no hubo fallos.
- `build()` (`:2669`) entrega el DTO también en rutas de error y calcula
  `restoration_possible` desde `has_valid_backup()`.
- `recover()` (`:2690`) comprueba primero que exista un backup válido; si no existe, **no abre**
  la ruta ausente, no restaura y conserva la BD original.
- Fases separadas en `:2752`, `:2757`, `:2787`, `:2807`, `:2851` y `:2863`. Un fallo anterior
  a la limpieza nunca entra a `recover()`.
- `_verify_restored_database()` (`:2605`) comprueba `integrity_check`, `foreign_key_check` y
  comparación de snapshot contra el backup.
- `_snapshot_from_connection()` (`:2585`) genera un snapshot determinista de esquema y filas
  de tablas de usuario; se calcula sobre la misma conexión RO usada para verificar el backup.
- `_after_restore_copy()` (`:2601`) es el punto de extensión privado usado por V08 para
  alterar el contenido restaurado antes de la verificación.

## 7. Máquina de estados del backup

| Estado | Entrada | Salidas posibles |
|---|---|---|
| `absent` | inicio | `created` si `src.backup(dst)` termina; permanecer sin archivo si falla la creación. |
| `created` | backup escrito | `verified` si pasa integridad y snapshot; `suspect` si falla la verificación; aborto sin limpieza. |
| `suspect` | verificación previa fallida | archivo conservado; sin limpieza, sin restauración, sin eliminación. |
| `verified` | backup válido | `deleted` tras limpieza confirmada, o `restore_copied` si `recover()` se activa. |
| `restore_copied` | copia backup → BD ejecutada | `restore_verified` si pasan integridad/FK/contenido; archivo conservado si falla. |
| `restore_verified` | recuperación confirmada | `deleted` solo si todos los `unlink` terminan bien; si falla, archivo conservado y error informado. |
| `deleted` | eliminación autorizada y completa | estado terminal; `has_valid_backup()` devuelve False. |

La existencia física del archivo nunca autoriza por sí sola la restauración ni la eliminación.

## 8. Orden real de las operaciones

1. `_verify_backup_before_destructive()` crea y verifica una copia temporal auxiliar.
2. Se crea `*.bak_cleanup_*` con SQLite Backup API y se comprueba existencia y tamaño.
3. Una única conexión RO ejecuta `integrity_check` y captura `expected_snapshot`.
4. Limpieza transaccional en `unit_of_work()`: `pages`, `pages_fts`, artefactos derivados,
   `integrity_check`, `foreign_key_check` y conteos. El `raise` interno preserva rollback.
5. Verificación RO post-commit del backup.
6. Si no hubo errores: eliminación autorizada de backup, `-wal` y `-shm`.
7. Si hubo error en 4 o 5: `recover()` cierra el repositorio, copia el backup verificado a la
   BD, ejecuta el hook, verifica integridad/FK/contenido, reabre el repositorio y solo entonces
   autoriza la eliminación del backup.

## 9. Tratamiento de errores de creación y verificación

- Fallo de creación: retorno inmediato con `success=False`, mensaje
  `Limpieza abortada: no se pudo crear el backup; BD original intacta`, `error` con la causa y
  DTO con `backup_available=False`/`restoration_possible=False`. Sin aperturas RO ni RW
  posteriores del backup (`B04: RW=1, RO=0`).
- Backup creado pero ausente/vacío: aborto inmediato, sin limpieza ni restauración.
- Fallo de verificación previa: aborto inmediato, mensaje `backup no verificado y conservado`,
  archivo conservado como evidencia, DTO sin disponibilidad de restauración (`V11`).
- Fallo de verificación post-commit: entra a `recover()` porque la limpieza ya fue commiteada.

## 10. Verificación posterior a la restauración

`_verify_restored_database()` usa una conexión independiente en modo RO y exige:

1. `PRAGMA integrity_check == 'ok'`.
2. `PRAGMA foreign_key_check` vacío.
3. `_snapshot_from_connection()` idéntico al snapshot capturado del backup antes de limpiar.

No basta con que `backup()` no lance excepción ni con que la BD pueda abrirse. V07 registró una
llamada interna de verificación, `integrity=ok`, `fk=0` y hashes original/restaurado iguales
(`c2af745a7f332a38`). V08 alteró 5 páginas después de la copia: la verificación falló,
`success=False`, mensaje `restauración no verificada` y backup conservado. V09 inyectó una
excepción en la verificación: backup conservado y 10 conexiones auxiliares cerradas.

## 11. Protección del backup

- Solo `has_valid_backup()` autoriza copying y borrado.
- Ninguna ruta anterior a la limpieza llama a `recover()`.
- Si falla la restauración RW (`D2R`) o la verificación (`V08`/`V09`), el mensaje dice
  `restauración no disponible` o `restauración no verificada` y el backup permanece.
- V10 confirmó que un fallo de `unlink` posterior a una restauración verificada conserva el
  backup e informa el error en lugar de ocultarlo.
- W03 confirmó que el backup todavía estaba presente cuando la BD ya tenía 5 textos
  restaurados; solo después se intentó borrar.

## 12. Cierre de conexiones

| Escenario | Evidencia observada |
|---|---|
| Éxito (C01) | 8 conexiones creadas durante la limpieza, todas cerradas. |
| Fallo de limpieza (C05) | 12 auxiliares cerradas; principal cerrada tras `close()`. |
| Recuperación (C06) | 11 auxiliares cerradas; principal cerrada tras `close()`. |
| Fallo de verificación (V09) | 10 auxiliares cerradas. |

Todas las conexiones auxiliares usan `finally`. La conexión principal del adapter se cierra
solo dentro de `recover()` y se reconstruye con `type(self.repo)(db_path=...)`.

## 13. Tratamiento de temporales en Windows

`remove_backup_files()` cierra primero las conexiones y después intenta eliminar el backup,
`-wal` y `-shm`. Cada fallo se acumula en `errors` y se refleja en el mensaje; si cualquier
`unlink` falla, el estado no pasa a `deleted`. W01 verificó ausencia de residuales en éxito;
W02/W05 verificaron conservación del backup e informe explícito; V10 verificó el caso tras
restauración confirmada.

## 14. Evaluación de AUD-03

Avances: el DTO se entrega ahora también en rutas de error; `restoration_possible` es False
cuando no hay copia válida; `success=False` si falla la limpieza de temporales; los errores de
creación, verificación, restauración y verificación se registran por separado.

Limitación no resuelta: `backup_available` conserva la semántica legada de "backup verificado
durante la operación" y sigue en `True` tras una limpieza exitosa, aunque el archivo ya se
eliminó. Cambiarlo a `False` haría fallar C04 y C05 de `test_f4_0_cleanup.py`, archivo declarado
de solo lectura en este bloque; tampoco se permite modificar `models.py` ni añadir campos. Se
añadió una advertencia en `warnings` para explicar que `restoration_possible=False`. La
solución completa requiere una fase específica de contrato/DTO con autorización expresa.

## 15. Evidencia de AUD-04

B04 (`test_f4_0_cleanup_recovery.py:533`) falla únicamente la primera apertura RW del backup y
permite las siguientes. Evidencia: `RW=1 (solo creación)`, `RO=0`, `residuales=[]`,
`success=False`, snapshot idéntico (`8f91d7309491414c`) y las nueve tablas comparadas en
`all_match=True`. Demuestra que no se abrió una base vacía ni se restauró.

## 16. Evaluación de AUD-05

`_verify_backup_before_destructive()` y `reindex_collection()` no se modificaron en este
bloque. RI01 (`test_f4_0_cleanup_recovery.py:923`) invocó el helper desde `reindex_collection()`
sobre una BD temporal con las tres etapas sustituidas por stubs: `success=True`, `fts=4`, BD
idéntica (`ee773aacabf22af9`). Los residuales `*.bak_reindex_*` observados son comportamiento
previo de `reindex_collection()` y quedan documentados como deuda fuera de alcance, sin
atribuirlos al Bloque 5.

## 17. Matriz completa de pruebas

Resultados del arnés `test_f4_0_cleanup_recovery.py`: **37 PASS, 0 FAIL, 0 WARNING, 0 ERROR,
1 NOT_RUN, 0 BLOCKED, 0 INCONCLUSIVE**.

| Área | Escenarios | Estado |
|---|---|---|
| Backup | B01, B02, B03, B04, B05 | PASS (5) |
| Atomicidad | R01, R02, R03, D1P, D1F | PASS (5) |
| Restauración | V01, V02, V03, V04, V06, V07, V08, V09, V10, V11 | PASS (10) |
| Pendiente histórico | V05 | NOT_RUN (1) |
| Temporales | W01, W02, W03, W04, W05 | PASS (5) |
| Constructor | A01, A02, A03, A04 | PASS (4) |
| Conexiones | C01, C02, C03, C04, C05, C06 | PASS (6) |
| Restauración fallida | D2R | PASS (1) |
| Helper compartido | RI01 | PASS (1) |
| Bloque 2 (`test_f4_0_cleanup.py`) | C01–C16, C21–C24 | PASS; C17–C20 NOT_RUN |
| Bloque 1 (`test_f4_0_cli_connections.py`) | suite completa | PASS |

Ningún `NOT_RUN` se convirtió en PASS. V05 y C17–C20 permanecen explícitamente pendientes.

## 18. Resultados de regresión

Validación final ejecutada en el orden exigido:

| Orden | Comando | Exit |
|---|---|---|
| 1 | `python scripts/tests/test_f4_0_cleanup_recovery.py` | 0 |
| 2 | `python scripts/tests/test_f4_0_cleanup.py` | 0 |
| 3 | `python scripts/tests/test_f4_0_cli_connections.py` | 0 |
| 4 | Prueba dirigida RI01 (importación aislada del arnés) | 0 |
| 5 | `py_compile` de adapter y arnés modificados | 0 |

Dentro del paso 1 también se ejecutaron y pasaron las seis regresiones internas del arnés:
Bloque 2, Bloque 1, y `py_compile` de adapter, `database.py`, `test_f4_0_cleanup.py` y
`test_f4_0_cleanup_recovery.py`. El arnés emitió `DICTAMEN: REMEDIACIÓN SATISFACTORIA` para los
escenarios codificados; el dictamen de este informe se ajusta por la limitación de AUD-03.

## 19. Limitaciones y deuda pendiente

- AUD-03 no está completamente resuelto: el contrato actual no distingue "backup verificado" de
  "backup disponible"; requiere fase de DTO autorizada.
- `reindex_collection()` conserva backup y auxiliares `-wal`/`-shm` residuales; conducta previa
  no modificada por falta de autorización.
- V05 y C17–C20 siguen `NOT_RUN`.
- No se ejecutó ninguna prueba sobre datos reales ni se habilitó la GUI.
- No se hicieron commits; los cambios siguen en el árbol de trabajo.
- Las cifras de conexiones y hashes corresponden a ejecuciones temporales reales de este bloque,
  no a la colección del proyecto.

## 20. Riesgos residuales

1. Un llamador puede interpretar `backup_available=True` tras éxito como copia aún presente.
2. La deuda de temporales de `reindex_collection()` podría acumular archivos en Windows.
3. Sin commit no hay punto de recuperación Git para los cambios del Bloque 3 y 5.
4. V05/C17–C20 permanecen sin ejecutar, por lo que no cubren escenarios alternativos.

## 21. Dictamen final

**REMEDIACIÓN PARCIAL.**

AUD-01 y AUD-02 están resueltos y verificados con ejecuciones aisladas: no hay restauración
desde backup inexistente o no verificado, y toda restauración se comprueba internamente antes de
permitir la eliminación de la copia. Las regresiones y compilaciones pasan sin FAIL/ERROR.

El dictamen no es "SATISFACTORIA" porque persiste la limitación de AUD-03 descrita en la
sección 14 y la deuda preexistente de temporales de `reindex_collection()`, ambos fuera del
alcance autorizado para corregir en este bloque. Se detiene la fase sin commit, sin habilitar la
GUI y sin iniciar F4-1 ni F-04.
