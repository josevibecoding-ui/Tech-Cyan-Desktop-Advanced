# Informe de Normalización F4-0 — Bloque 6B

Ajuste del valor predeterminado de `restoration_possible` en `CleanupReportDTO` y validación final.

## 1. Identificación del entorno

- Fecha: 2026-11-30.
- Sistema declarado: Windows 11 x64; PowerShell 7.
- Python usado: 3.12.5.
- Rama: `main`.
- HEAD de referencia y final: `ae4e7319759a2d663150dd82d4f2f4fe007269fc`.
- Ejecuciones: bases SQLite temporales y datos sintéticos; sin colección real.
- No se modificaron informes anteriores.

## 2. Estado Git inicial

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
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? docs/audits/F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md
?? scripts/audits/
?? test_import.py
```

Sin cambios staged. Los tres archivos modificados procedían de bloques anteriores.

## 3. Estado Git final

```text
 M scripts/tests/test_f4_0_cleanup.py
 M scripts/tests/test_f4_0_cleanup_recovery.py
 M vendor/document_engine/src/documental/document_engine_adapter.py
 M vendor/document_engine/src/documental/models.py
?? INFORME_IMPLEMENTACION_F4_0.md
?? None-shm
?? None-wal
?? PROMPT_02_PLAN_DE_CORRECCION.md
?? _tmp_check_reindex2.py
?? docs/audits/F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md
?? docs/audits/F4_0_DTO_DEFAULT_NORMALIZATION_REPORT.md
?? docs/audits/F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md
?? docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md
?? docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md
?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md
?? scripts/audits/
?? test_import.py
```

HEAD y rama sin cambios; `git diff --cached --name-only` vacío. Los untracked preexistentes permanecen; único archivo nuevo: este informe. No se ejecutaron `checkout`, `switch`, `reset`, `restore`, `clean`, `stash`, `commit`, `rebase` ni `merge`. `None-shm` y `None-wal` no se tocaron.

## 4. Diagnóstico del valor predeterminado anterior

Verificado antes de editar:

- `models.py:202-215`: `items_removed: int = 0`, `backup_available: bool = False`, `restoration_possible: bool = True`, `errors: List[str] = field(default_factory=list)`; `to_dict()` usa `asdict`, `from_dict()` usa `cls(**data)`.
- La combinación por defecto era `False/True`, incoherente con el contrato del Bloque 6.
- Única construcción productiva: `document_engine_adapter.py:2671`, con los cuatro campos explícitos; no depende del default.
- `test_f4_0_cleanup_recovery.py:1197-1209` reconstruye DTO desde diccionarios completos del producto; no depende del default.
- DTO-01…DTO-10 estaban registrados y pasaban en el estado de referencia del Bloque 6.
- No se encontraron consumidores que dependieran de `restoration_possible=True` por defecto.
- `errors` ya usaba `default_factory=list`, sin estado mutable compartido.

## 5. Cambio realizado en `CleanupReportDTO`

`vendor/document_engine/src/documental/models.py:207`:

```diff
-    restoration_possible: bool = True
+    restoration_possible: bool = False
```

Diff total del archivo: una línea. No se añadieron validaciones, `__post_init__` ni campos.

## 6. Campos y firmas conservados

Se mantuvieron el nombre, tipo `bool` y posición tercera del campo; los otros tres campos y sus defaults; `to_dict()` y `from_dict(cls, data)` sin cambios; la firma pública del DTO sin cambios. La construcción explícita sigue sin coerciones.

## 7. Resultados DTO-11 a DTO-16

Añadidos a `scripts/tests/test_f4_0_cleanup.py`, registrados como críticos y ejecutados:

| ID | Estado | Evidencia real |
|---|---|---|
| DTO-11 | PASS | `backup_available=False, restoration_possible=False, items_removed=0, errors=[]`. |
| DTO-12 | PASS | `primero=['error_de_prueba']; segundo=[]`: sin lista compartida. |
| DTO-13 | PASS | `True/True` con items 3 y error explícito conservado; `False/False` sin coercion. |
| DTO-14 | PASS | `to_dict()={'items_removed': 0, 'backup_available': False, 'restoration_possible': False, 'errors': []}`; ambos booleanos. |
| DTO-15 | PASS | Diccionario completo conservado; diccionario sin `restoration_possible` usa el nuevo default `False`. |
| DTO-16 | PASS | Éxito: `{'items_removed': 11, 'backup_available': False, 'restoration_possible': False, 'errors': []}`; error de pre-verificación: `False/False`, items 0. Adapter sin modificaciones. |

## 8. Resultados de las regresiones

Validación ejecutada en el orden exigido:

| Orden | Comando | Exit | Resultado |
|---|---|---:|---|
| 1 | `python scripts/tests/test_f4_0_cleanup.py` | 0 | 26 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 4 NOT_RUN, 0 INCONCLUSIVE; regresión Bloque 1 PASS. |
| 2 | `python scripts/tests/test_f4_0_cleanup_recovery.py` | 0 | 47 PASS, 0 FAIL, 0 WARNING, 0 ERROR, 1 NOT_RUN, 0 BLOCKED, 0 INCONCLUSIVE; DTO-01…DTO-10 y los 37 escenarios heredados PASS; `DICTAMEN: REMEDIACIÓN SATISFACTORIA`. |
| 3 | `python scripts/tests/test_f4_0_cli_connections.py` | 0 | `VALIDACIÓN FUNCIONAL COMPLETA: todas las pruebas críticas PASS`. |
| 4 | `py_compile` de `models.py` y `test_f4_0_cleanup.py` | 0 | Sin salida de error. |

No aparecieron fallos, por lo que no hubo correcciones posteriores ni resultados iniciales que documentar aparte.

## 9. Compatibilidad de `to_dict()` y `from_dict()`

`to_dict()` sigue devolviendo un `dict` con los mismos cuatro nombres y tipos. `from_dict()` mantiene `cls(**data)`: los datos completos se conservan sin convertir booleanos en cadenas, y una clave omitida recurre al nuevo valor predeterminado `False` (DTO-14 y DTO-15). El productor del adapter envía siempre los cuatro campos (DTO-16), por lo que el cambio no altera los resultados de `clean_derived_data()`.

## 10. Observaciones sobre construcciones explícitas contradictorias

El modelo admite construcciones explícitas como `backup_available=False, restoration_possible=True`; no se detectó ninguna en código productivo ni en tests. No se añadió `__post_init__` ni validación nueva: el bloque solo autorizaba el cambio del default y esa restricción se respetó. DTO-13 cubre únicamente las dos combinaciones coherentes.

## 11. Estados NOT_RUN

- `V05`: NOT_RUN en `test_f4_0_cleanup_recovery.py`.
- `C17`, `C18`, `C19`, `C20`: NOT_RUN en `test_f4_0_cleanup.py`.
- Ninguno se convirtió en PASS por inferencia; no se eliminaron pruebas.

## 12. Riesgos residuales

1. La coherencia entre ambos indicadores depende del productor: el DTO sigue permitiendo combinaciones contradictorias si un llamador las pasa explícitamente.
2. AUD-05 permanece como deuda separada (`reindex_collection()`).
3. Los cambios siguen sin commit; el único punto de recuperación Git es el HEAD de referencia.
4. V05 y C17–C20 continúan sin ejecutar.

## 13. Archivos modificados en este bloque

| Archivo | Cambio |
|---|---|
| `vendor/document_engine/src/documental/models.py` | `restoration_possible` por defecto `False`. |
| `scripts/tests/test_f4_0_cleanup.py` | DTO-11…DTO-16 y registro en la lista crítica. |

`document_engine_adapter.py`, `test_f4_0_cleanup_recovery.py`, `database.py`, la GUI y `test_f4_0_cli_connections.py` aparecen en `git status` por cambios de bloques anteriores, pero **no se modificaron en este bloque**.

## 14. Dictamen final

**NORMALIZACIÓN SATISFACTORIA.**

Los doce criterios de aceptación se cumplen con ejecuciones reales: el default es `False`, la construcción sin argumentos es coherente, no hay lista mutable compartida, la construcción explícita funciona, la serialización es compatible, DTO-11…DTO-16 pasan, DTO-01…DTO-10 y las regresiones de los Bloques 1, 5 y 6 se mantienen, y no se modificaron el Adapter, la GUI ni archivos fuera del alcance. La fase se detiene aquí; no se habilitó la limpieza en la GUI, no se iniciaron F4-1 ni F-04 y no se creó commit.
