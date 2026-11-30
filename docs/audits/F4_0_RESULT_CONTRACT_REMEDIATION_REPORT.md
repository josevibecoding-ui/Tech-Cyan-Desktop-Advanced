# Informe de Remediación F4-0 — Bloque 6

Normalización del contrato de resultados de `clean_derived_data()` (AUD-03).

## 1. Identificación del entorno

- Fecha: 2026-11-30.
- Sistema declarado: Windows 11 x64; PowerShell 7.
- Python usado: 3.12.5.
- Rama: `main`.
- HEAD de referencia y final: `ae4e7319759a2d663150dd82d4f2f4fe007269fc`.
- Ejecuciones: bases SQLite temporales, PDFs sintéticos, directorios aislados; sin datos reales.
- No se modificaron informes anteriores. El dictamen del Bloque 5 (`REMEDIACIÓN PARCIAL`) permanece históricamente vigente.

## 2. Estado Git inicial

```text
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? scripts/audits/
?? test_import.py
```

Sin cambios staged. Los dos archivos modificados procedían del Bloque 3/5 y se conservaron.

## 3. Estado Git final

```text
 M scripts/tests/test_f4_0_cleanup.py
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md
?? docs/audits/F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? scripts/audits/
?? test_import.py
```

HEAD y rama sin cambios; `git diff --cached --name-only` vacío. Único archivo nuevo: este informe. Todos los untracked preexistentes permanecen. No se ejecutaron `checkout`, `switch`, `reset`, `restore`, `clean`, `stash`, `commit`, `rebase` ni `merge`. `None-shm` y `None-wal` solo figuran en `git status`; no se abrieron ni modificaron.

## 4. Diagnóstico de AUD-03

Verificado por lectura antes de editar:

- `models.py:10-32`: `OperationResult` tiene `success`, `message`, `data`, `warnings`, `error`; `error_result(message, error)` no acepta `data`.
- `models.py:202-215`: `CleanupReportDTO` tiene `items_removed=0`, `backup_available=False`, `restoration_possible=True`, `errors=[]` y serialización por `asdict`.
- `document_engine_adapter.py:2669-2688` (antes del cambio): `build()` asignaba `backup_available=backup_verified` —estado histórico— y añadía un warning legado al éxito. `restoration_possible=has_valid_backup()` ya era correcto.
- `recover()` (`document_engine_adapter.py:2690`) ya ponía `items_removed=0` antes de cualquier restauración.
- `remove_backup_files()` (`:2649`) no cambia `backup_state` a `deleted` si falla algún `unlink`, por lo que `has_valid_backup()` refleja el archivo realmente disponible.

Consumidores identificados:

- Constructor del DTO: solo `DocumentEngineAdapter.clean_derived_data()`.
- Serialización: `CleanupReportDTO.to_dict()` dentro de `build()`.
- Lectura de campos: `test_f4_0_cleanup.py` C04/C05 y `test_f4_0_cleanup_recovery.py` B04/V11.
- GUI: `src/tech_cyan/ui/main_window.py` no referencia `CleanupReportDTO`, `backup_available` ni `restoration_possible`; `btn_clean` sigue con `state="disabled"`.
- No se encontraron consumidores ajenos a los tests que interpreten estos campos.

Causa raíz: el DTO mezclaba "backup verificado durante la operación" con "backup disponible al finalizar". C04 y C05 reforzaban esa semántica errónea al exigir `backup_available=True` tras una limpieza que ya había eliminado el archivo.

## 5. Archivos modificados

| Archivo | Cambio del Bloque 6 |
|---|---|
| `vendor/document_engine/src/documental/document_engine_adapter.py` | `build()` deriva ambos indicadores de `has_valid_backup()` y elimina el warning legado. |
| `scripts/tests/test_f4_0_cleanup.py` | C04/C05 comprueban la semántica final; nuevo observador de aperturas RW/RO del backup. |
| `scripts/tests/test_f4_0_cleanup_recovery.py` | DTO-01…DTO-10 registrados como críticos; encabezados actualizados. |

`models.py` no se modificó: se explica en la sección 9.

## 6. Contrato semántico definitivo

| Campo | Significado adoptado |
|---|---|
| `backup_available` | `has_valid_backup()`: verificado, no eliminado, archivo existente y tamaño > 0. Estado final, no histórico. |
| `restoration_possible` | Mismo valor que `backup_available`; no se calculan caminos de restauración separados. |
| `items_removed` | Eliminaciones confirmadas y persistentes. `recover()` lo reinicia a 0; un fallo de `unlink` no lo altera. |
| `errors` | Errores de creación, verificación, limpieza, post-commit, restauración, verificación y `unlink`, acumulados sin duplicar el error original. |

Regla aplicada: `restoration_possible == backup_available` en todas las rutas, porque `build()` calcula una sola vez `available = has_valid_backup()`.

## 7. Matriz de resultados implementada

| Escenario | success | backup_available | restoration_possible | items_removed | Evidencia |
|---|---:|---:|---:|---:|---|
| Limpieza satisfactoria, backup eliminado | True | False | False | 11 | DTO-01 |
| Fallo de creación | False | False | False | 0 | DTO-03 |
| Backup creado pero no verificado | False | False | False | 0 | DTO-04 |
| Rollback confirmado, backup conservado | False | True | True | 0 | DTO-05 |
| Fallo post-commit, restauración verificada, backup eliminado | False | False | False | 0 | DTO-06 |
| Restauración no verificada, backup conservado | False | True | True | 0 | DTO-07 |
| Restauración fallida, backup válido conservado | False | True | True | 0 | DTO-08 |
| Limpieza correcta, fallo de `unlink`, backup conservado | False | True | True | 11 | DTO-02 (caso principal) |
| Fallo de `unlink` de `-wal` sin backup principal válido | False | False | False | 11 | DTO-02 (caso `-wal`) |

La última fila se evaluó contra el estado real: el principal se elimina primero, por lo que `has_valid_backup()` pasa a False aunque quede un temporal y `backup_state` no haya cambiado a `deleted`.

## 8. Cambios en `CleanupReportDTO`

Ninguno. Se conservan los cuatro campos y las firmas `to_dict()`/`from_dict()`; la normalización se logra en el productor del DTO. El valor por defecto `restoration_possible=True` de la clase permanece, pero `clean_derived_data()` siempre lo sobrescribe de forma explícita.

## 9. Cambios en `OperationResult`

Ninguno. `error_result()` no admite `data`, pero `clean_derived_data()` nunca lo invoca: `build()` construye `OperationResult(...)` con `data=dto.to_dict()` tanto en éxito como en error. Modificar la fábrica para añadir un parámetro que este flujo no usaría sería código muerto y enlargaría la superficie pública. DTO-09 verificó que las fábricas existentes siguen funcionando y que los resultados de error conservan su estructura.

## 10. Cambios en `clean_derived_data()`

`document_engine_adapter.py:2668-2682`:

```python
def build(success, message, error=None):
    available = has_valid_backup()
    dto = CleanupReportDTO(
        items_removed=items_removed,
        backup_available=available,
        restoration_possible=available,
        errors=list(errors),
    )
    return OperationResult(success=success, message=message,
                           data=dto.to_dict(), error=error)
```

Se eliminaron `warnings = []`, el warning condicionado a `success` y el argumento `warnings` del `OperationResult`. No se tocaron la máquina de estados del backup, SQLite Backup API, `recover()`, `_verify_restored_database()`, `_snapshot_from_connection()` ni `_verify_backup_before_destructive()`.

## 11. Evaluación de consumidores

- GUI: sin referencias al DTO; `btn_clean` con `state="disabled"` (`main_window.py:166-171`). DTO-10 PASS.
- Firma pública: `(self) -> documental.models.OperationResult` sin cambios; DTO-10 PASS.
- Tests: C04/C05 actualizados; B04 y V11 ya esperaban ambos indicadores en False y siguen PASS.
- Métodos ajenos a F4-0: sin cambios; RI01 y las regresiones del Bloque 1/2 pasan.

## 12. Actualización de C04 y C05

Antes: C04 exigía `backup_available=True` como prueba de existencia histórica; C05 usaba ese mismo valor como sustituto de `integrity_check == 'ok'`.

Después:

- C04 ejecuta la limpieza observando `sqlite3.connect`, exige 1 apertura RW de creación, al menos 1 RO de verificación, ausencia de residuales y `backup_available is False` / `restoration_possible is False`. Evidencia real: `RW=1, RO=2, eliminado sin residuales, DTO=False/False`.
- C05 exige 2 aperturas RO (inicial y post-commit), `success=True` y ambos indicadores en False. Evidencia real: `RO=2, integrity_check superado, datos={'items_removed': 11, 'backup_available': False, 'restoration_possible': False, 'errors': []}`.

La cobertura funcional original se conserva: se sigue comprobando que el backup se crea y se verifica; solo se corrige el significado del campo que se usaba como proxy.

## 13. Resultados DTO-01 a DTO-10

Ejecutados dentro de `scripts/tests/test_f4_0_cleanup_recovery.py` (exit 0):

| ID | Estado | Evidencia resumida |
|---|---|---|
| DTO-01 | PASS | `success=True`; flags False/False; `items_removed=11` (11 confirmados); sin errores ni backup residual; 0 textos persistidos. |
| DTO-02 | PASS | Backup principal retenido: flags True/True, items 11, `integrity=ok`; caso `-wal`: principal ausente, flags False/False, items 11. |
| DTO-03 | PASS | DTO disponible; flags False/False; items 0; RO=0; sin residuales; error de creación informado. |
| DTO-04 | PASS | DTO disponible; backup sospechoso conservado; flags False/False; items 0. |
| DTO-05 | PASS | Estado original intacto; backup válido conservado; flags True/True; items 0; error original conservado. |
| DTO-06 | PASS | Fallo original `POST_COMMIT_UOW`; recuperación informada; flags False/False; items 0; hash original = restaurado. |
| DTO-07 | PASS | Backup conservado; flags True/True; items 0; mensaje `restauración no verificada`, sin afirmación de éxito. |
| DTO-08 | PASS | Fallo en la 2.ª apertura RW; backup válido conservado; flags True/True; items 0. |
| DTO-09 | PASS | Round-trip idéntico; booleanos siguen siendo booleanos; DTO de error conservado; fábricas compatibles; coherencia en ambos resultados. |
| DTO-10 | PASS | GUI sin referencias al DTO y botón deshabilitado; firma sin cambios; `OperationResult.data` es dict. |

Resultado global del arnés: **47 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 1 NOT_RUN, 0 BLOCKED, 0 INCONCLUSIVE**.

## 14. Regresiones del Bloque 5

Las 37 pruebas heredadas siguen PASS: B01–B05, R01–R03, V01–V04, V06–V11, W01–W05, A01–A04, C01–C06, D1P, D1F, D2R y RI01. V05 permanece NOT_RUN. El arnés emitió `Críticos no PASS: ninguno` y `Regresiones fallidas: ninguna`.

## 15. Regresiones del Bloque 1

`python scripts/tests/test_f4_0_cli_connections.py` terminó con exit 0 y `VALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS`.

## 16. Estados NOT_RUN

- `V05` (mecanismo alternativo ausente): NOT_RUN en el arnés de recuperación.
- `C17`, `C18`, `C19`, `C20` en `test_f4_0_cleanup.py`: 4 NOT_RUN.
- `test_f4_0_cleanup.py` terminó con 20 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 4 NOT_RUN, 0 INCONCLUSIVE (exit 0).
- Ningún pendiente histórico se convirtió en PASS por inferencia.

## 17. Riesgos residuales

1. `CleanupReportDTO()` construido directamente sin argumentos sigue declarando `restoration_possible=True`; no hay consumidores de ese caso, pero la corrección de fondo requeriría cambiar un valor por defecto público.
2. AUD-05 sigue como deuda separada: `reindex_collection()` conserva residuales `*.bak_reindex_*`; no se modificó.
3. Los cambios siguen sin commit: punto de recuperación Git únicamente en el HEAD de referencia.
4. V05 y C17–C20 continúan sin ejecutar.

## 18. Limitaciones

- No se ejecutaron pruebas sobre datos reales ni se habilitó la GUI.
- No se modificó `models.py`, `database.py`, `pyproject.toml`, la CLI ni operaciones de reindexación.
- El dictamen del Bloque 5 no se reescribió; este informe documenta únicamente el estado posterior.
- Las cifras de items, hashes y rutas temporales corresponden a ejecuciones aisladas de este bloque.

## 19. Dictamen final

**REMEDIACIÓN SATISFACTORIA.**

AUD-03 queda resuelto según los doce criterios de aceptación: ambos indicadores describen el estado final y son coherentes, `items_removed` refleja eliminaciones persistentes, los DTO de error se conservan, los errores no se pierden ni se duplican, C04/C05 verifican la semántica correcta, DTO-01…DTO-10 pasan, y las regresiones de los Bloques 1 y 5 se mantienen. No se modificó la GUI ni el mecanismo de backup/restauración. La fase se detiene aquí; no se iniciaron F4-1 ni F-04 y no se creó commit.
