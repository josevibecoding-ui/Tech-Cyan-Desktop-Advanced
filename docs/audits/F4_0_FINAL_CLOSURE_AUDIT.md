# Auditoría Final de Cierre y Trazabilidad F4-0

Auditoría exclusivamente de lectura sobre la remediación del Bloque 3 de `clean_derived_data()`

## 1. Identificación del entorno

- Fecha: 2026-11-30.
- Sistema reportado: Windows 11 x64; PowerShell 7.
- Python reportado en ejecuciones previas: 3.12.5. No se ejecutó Python durante esta auditoría.
- Rama observada: `main`.
- HEAD observado: `ae4e7319759a2d663150dd82d4f2f4fe007269fc`.
- Repositorio: ruta relativa al proyecto.
- Modalidad: solo lectura. Único archivo creado: `docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md`.
- No se ejecutaron pruebas, compilaciones, restauraciones ni operaciones sobre bases de datos.
- Los resultados de Bloque 3 se tratan como antecedentes documentales, no como ejecución independiente de esta auditoría.

## 2. Estado Git inicial y final

Comandos de lectura ejecutados: `git rev-parse --abbrev-ref HEAD`, `git rev-parse HEAD`, `git status --short`, `git status --branch`, `git diff --stat`, `git diff --name-only`, `git diff --cached --name-only`, `git diff --`, `git log`, `git show`.

Estado inicial observado:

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
?? scripts/audits/
?? test_import.py
```

Estado final esperado: el mismo, más `?? docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md`. HEAD, rama, índice y árbol de trabajo no cambiaron por acción de esta auditoría. No había cambios staged. No se ejecutaron `checkout`, `switch`, `reset`, `restore`, `clean`, `stash`, `commit`, `rebase`, `merge` ni otras operaciones Git destructivas.

`None-shm` y `None-wal` solo aparecieron en la salida de `git status`; no se abrieron, leyeron, copiaron, movieron, eliminaron ni repararon. El resto de archivos untracked preexistentes tampoco se alteró.

## 3. Alcance de la auditoría

Se auditaron estáticamente:

- Trazabilidad Git y atribución de cambios.
- Alcance productivo de `clean_derived_data()` y su auxiliar `_verify_backup_before_destructive()`.
- Atomicidad transaccional.
- Recuperación posterior al commit y protección del backup.
- Ciclo de vida de conexiones SQLite auxiliares.
- Representación de resultados mediante `CleanupReportDTO` y `OperationResult`.
- Cobertura y pendientes de los arnés existentes.
- Estado de la GUI.
- Coherencia entre código, pruebas e informes previos.

Quedaron fuera de alcance: ejecución de pruebas, correcciones, refactorizaciones, nuevos tests, cambios de DTO, configuración, dependencias, GUI, fases F4-1/F-04 y cualquier operación sobre datos reales.

## 4. Archivos inspeccionados

| Archivo | Uso en la auditoría |
|---|---|
| `vendor/document_engine/src/documental/document_engine_adapter.py` | Código productivo bajo auditoría; lectura de `_verify_backup_before_destructive()`, `clean_derived_data()` y auxiliar local `remove_backup_files()`. |
| `vendor/document_engine/src/documental/database.py` | Lectura de esquema y de `Repository.unit_of_work()`; sin modificación. |
| `vendor/document_engine/src/documental/models.py` | Lectura de `OperationResult` y `CleanupReportDTO`; sin modificación. |
| `scripts/tests/test_f4_0_cleanup_recovery.py` | Revisión de instrumentación, escenarios B/R/V/W/A/C/D1/D2 y criterios de dictamen; sin ejecución ni modificación. |
| `scripts/tests/test_f4_0_cleanup.py` | Revisión de estados C01–C24, especialmente C17–C20 y C21; sin ejecución ni modificación. |
| `scripts/tests/test_f4_0_cli_connections.py` | Revisión estructural de regresión Bloque 1; sin ejecución ni modificación. |
| `src/tech_cyan/ui/main_window.py` | Lectura estática y `git diff`; sin modificación. |
| `docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md` | Contraste documental del Bloque 3. |
| `docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md` | Contraste documental del Bloque 2C. |
| `docs/audits/F4_0_CLEANUP_RECOVERY_REPORT.md` | Referencia 2B no sobrescrita; no se modificó. |

No se inspeccionaron los PDFs originales ni bases, colecciones o backups reales.

## 5. Matriz de trazabilidad

| Elemento | Evidencia observada | Evaluación |
|---|---|---|
| HEAD | `ae4e7319759a2d663150dd82d4f2f4fe007269fc`, igual al reportado. | Confirmado. |
| Cambios productivos | Solo `document_engine_adapter.py` aparece modificado. `database.py`, `models.py` y GUI sin diff. | Confirmado. |
| Cambios de tests | Solo `test_f4_0_cleanup_recovery.py` aparece modificado. | Confirmado. |
| `database.py` | Sin diff; `unit_of_work()` cierra su conexión en `finally` (`database.py:164-181`). | Confirmado. |
| D1 (`raise`) | `git show HEAD` muestra el `except` interno sin `raise`; el working tree sí lo contiene (`document_engine_adapter.py:2696-2699`). El informe 2C documentó D1 como fallo; una ejecución previa al Bloque 3 mostró R01/R02 en PASS; el informe del Bloque 3 declara que el `raise` ya estaba presente al iniciar esa fase. | No atribuible al Bloque 3. Origen exacto sin commit: trazabilidad incompleta, pero documentada como preexistente. |
| D2/D3 | El diff introduces verificación post-commit con re-lanzamiento, cierre explícito, `remove_backup_files()` y mensaje de restauración no disponible. | Atribuibles al trabajo del Bloque 3 según informe; sin commit que los separe. |
| Informe Bloque 3 | Archivo untracked `F4_0_CLEANUP_REMEDIATION_REPORT.md`, con 14 secciones. | Confirmado; no sobrescribe 2B/2C. |
| Untracked preexistentes | Siguen presentes; no se observó acción deliberada de alteración. | Confirmado por `git status`. |

La ausencia de commits impide reconstruir automáticamente qué líneas se escribieron en cada fase. La distinción D1 se apoya en informes y en una ejecución previa conservada fuera del repositorio, no en el historial Git.

## 6. Hallazgos de alcance productivo

| ID | Severidad | Archivo y función | Evidencia concreta | Impacto | Estado |
|---|---|---|---|---|---|
| AUD-01 | **CRÍTICO** | `document_engine_adapter.py`, `clean_derived_data()`, manejador `except` externo (`2744-2777`) | No hay comprobación de `backup_verified`, `backup_path.exists()` ni integridad antes de `src.backup(dst)`. Si falla la creación o verificación del backup, el manejador abre `backup_path` con `sqlite3.connect()` y copia esa fuente sobre la BD principal; después llama a `remove_backup_files()`. | Posible sobrescritura de la BD original con una base vacía o no verificada y posterior pérdida del único backup. | Confirmado por análisis estático; daño no ejecutado por restricciones de esta auditoría. |
| AUD-02 | **ALTO** | `document_engine_adapter.py`, `clean_derived_data()`, restauración (`2748-2764`) | Tras `src.backup(dst)` y la reapertura del repositorio se elimina el backup sin una verificación de contenido o integridad de la BD restaurada dentro del producto. V03/V04 verifican desde el arnés, no desde el método. | La recuperación no es confirmable por el propio producto antes de perder la copia. | Confirmado por análisis estático; no confirmado como fallo funcional. |
| AUD-03 | **MEDIO** | `document_engine_adapter.py`, construcción de `CleanupReportDTO` (`2725-2742`) y `models.py:203-211` | En éxito, el backup se elimina en `2720`, pero el DTO conserva `backup_available=True` y `restoration_possible=True`. En rutas de error, `OperationResult.error_result()` devuelve `data=None`, sin DTO. | Contrato ambiguo: un llamador puede interpretar que existe respaldo/restauración cuando ya no existe, o no recibir el DTO en fallos. | Confirmado por código. |
| AUD-04 | **MEDIO** | `scripts/tests/test_f4_0_cleanup_recovery.py`, `test_b04()` (`528-549`) | `fail_backup_creation()` falla todas las aperturas RW de `*.bak_cleanup_*`, incluida la apertura de restauración. No existe escenario de fallo transitorio solo en la creación. | B04 PASS no descarta la ruta AUD-01; el test demouestra que ambas aperturas fallaron, no que una apertura fallida preserva datos. | Confirmado por código del test. |
| AUD-05 | **MEDIO** | `document_engine_adapter.py`, `_verify_backup_before_destructive()` (`368-430`) | El helper también es invocado por `reindex_collection()` (`2797`). El diff sustituye `shutil.copy2()` por SQLite Backup API. | Cambio lateral fuera de `clean_derived_data()`; aparentemente más seguro, pero esta auditoría no ejecutó regresión de reindexación. | Confirmado por código; impacto funcional no verificado. |
| AUD-06 | **MEDIO** | Trazabilidad general | El `raise` de D1 no está en HEAD y no hay commit que identifique su introducción. Informes y una ejecución previa lo sitúan antes del Bloque 3. | No es reproducible por Git quién o cuándo introdujo ese cambio exacto. | Pendiente de evidencia de autoría; documentado parcialmente. |
| AUD-07 | **INFORMATIVO** | `test_f4_0_cleanup_recovery.py`, `test_v05()` (`703-711`); `test_f4_0_cleanup.py` (`785-825`) | V05 y C17–C20 permanecen `NOT_RUN` en los informes y en el código. | Cobertura incompleta conocida y correctamente declarada. | Confirmado. |
| AUD-08 | **BAJO** | `scripts/tests/test_f4_0_cleanup_recovery.py` diff | `git diff` muestra 1.032 inserciones y 1.611 borros; Git avisa de normalización LF/CRLF. La inspección semántica se limitó a instrumentación y escenarios, sin cambios productivos ajenos. | El ruido de fin de línea dificulta la revisión, sin impacto funcional observado. | Confirmado. |

No se encontraron cambios en firmas públicas, DTO, esquema, dependencias, configuración, datos reales ni GUI. La única modificación productiva ajena al cuerpo de `clean_derived_data()` es el helper compartido descrito en AUD-05.

## 7. Análisis de atomicidad

Orden real reconstruido:

1. `_verify_backup_before_destructive()` crea una copia temporal, la abre en modo RO, ejecuta `integrity_check`, cierra conexiones y elimina la copia.
2. Se crea `*.bak_cleanup_*` con `sqlite3.Connection.backup()`.
3. Se verifica integridad del backup en conexión RO.
4. `repo.unit_of_work()` abre una transacción; `database.py:177-181` hace commit al salir y cierra la conexión en `finally`.
5. Se actualizan columnas derivadas de `pages`, se hace `DELETE FROM pages_fts` y se borran artefactos `validation_status='derived'`.
6. Dentro de la transacción se ejecutan `integrity_check` y `foreign_key_check`; una violación lanza excepción.
7. El `except` interno registra el error y vuelve a lanzar (`document_engine_adapter.py:2696-2699`), de modo que `unit_of_work()` hace rollback.
8. Tras el commit se reabre el backup en RO para nueva verificación.
9. Si esa verificación falla, se registra el error y se re-lanza hacia el manejador externo.
10. El manejador externo intenta restauración, reabre el repositorio y elimina temporales.
11. Se construye el resultado.

La atomicidad de la etapa 5 está garantizada estáticamente por el `raise` y por el context manager de `unit_of_work()`. No se observa commit parcial en ese tramo. Los informes 2C y Bloque 3 documentan R01/R02/D1P/D1F como evidencia funcional previa; esta auditoría no la reproduce.

La atomicidad del conjunto completo queda condicionada por AUD-01: una excepción antes de la limpieza puede dirigirse a una restauración sin validación, en lugar de abortar sin tocar la base.

## 8. Análisis de recuperación

El flujo posterior al commit hace lo siguiente: cierra el repositorio, abre el backup en RW, abre la BD principal en RW, ejecuta `src.backup(dst)`, cierra ambas conexiones, reconstruye el repositorio y elimina backup, `-wal` y `-shm`.

Aspectos verificados:

- El error de verificación post-commit se re-lanza (`2712-2714`), por lo que ya no queda solo como entrada de `errors`.
- Si la apertura RW del backup falla durante restauración, `restoration_error` se conserva, no se elimina el backup y el mensaje indica `restauración no disponible` (`2765-2773`).
- W03 reportó históricamente que la eliminación ocurrió después de observar 5 textos restaurados.
- No se usa `shutil.copy()` ni `shutil.copy2()` como copia SQLite; la verificación previa y el backup principal usan la API `backup()`.

Aspectos no cerrados:

- AUD-01: no se distingue entre "backup verificado antes de la limpieza" y "archivo de backup potencialmente inexistente o no verificado al entrar al manejador". `sqlite3.connect()` sobre una ruta ausente crea una base nueva; el código no impide usarla como fuente de restauración.
- AUD-02: no hay verificación interna posterior a la restauración antes de borrar el backup.
- La evidencia V03/V04/V06 es antecedente documental y no sustituye una comprobación realizada en esta auditoría.

Condición crítica C05: se identifica una ruta crítica (AUD-01) en la que una copia no válida puede sustituir a la base original y después eliminarse. Se clasifica como crítica aunque su impacto no haya sido ejecutado aquí.

## 9. Análisis del ciclo de vida de conexiones

| Origen | Propietario | Cierre observado |
|---|---|---|
| `verify_src`, `verify_dst` en `_verify_backup_before_destructive()` | Auxiliares del helper | `finally` anidados (`387-395`). |
| Conexión RO de verificación previa | Auxiliar | `finally` (`398-402`). |
| `src`, `dst` del backup principal | Auxiliares de `clean_derived_data()` | `finally` anidados (`2622-2630`). |
| Conexión RO de verificación inicial del backup | Auxiliar | `finally` (`2632-2637`). |
| Conexión RO de verificación post-commit | Auxiliar | `finally` (`2707-2716`). |
| `src`, `dst` de restauración | Auxiliares del manejador | `finally` anidados (`2750-2758`). |
| Conexión principal del Repository | `self.repo` / `Repository` | `self.repo.close()` solo en la ruta de recuperación (`2749`); en éxito permanece bajo propiedad del adapter. |

No se encontraron `with sqlite3.connect(...)` restantes en `clean_derived_data()` ni en el helper modificado. `remove_backup_files()` se invoca después de cerrar las conexiones auxiliares que podrían mantener `WAL`/`SHM` abiertos en Windows.

C01/C05/C06 aportan cifras reportadas de 8, 11 y 10 conexiones cerradas. Esas cifras no se presentan como comprobación independiente de esta auditoría: no hubo instrumentación propia ni ejecución. El análisis estático confirma el patrón de cierre, no las cantidades.

## 10. Evaluación de DTO y resultados

| Escenario | Comportamiento observado | Evaluación |
|---|---|---|
| E01 limpieza satisfactoria | `OperationResult.success_result()` con `dto.to_dict()`. | Estructura correcta, pero AUD-03: `backup_available`/`restoration_possible` siguen en `True` tras borrar el backup. |
| E02 fallo durante limpieza | `OperationResult.error_result()` con mensaje; la ruta interna construye DTO, pero la excepción externa termina en error sin `data`. | No confirmable mediante DTO. |
| E03 fallo post-commit con restauración | Mensaje `Limpieza falló, BD restaurada`; sin DTO en `data`. | `success=False` correcto; `restoration_possible` no representado. |
| E04 fallo de restauración | Mensaje `restauración no disponible`, backup conservado; sin DTO. | Comportamiento de mensaje correcto; contrato DTO no representado. |
| E05 fallo de unlink | Error agregado a `errors`; ruta normal devuelve `error_result()` con texto, sin DTO. | El fallo no se oculta, pero AUD-03 impide verificar estado estructural. |
| E06 coherencia | `items_removed` se incrementa solo en la transacción; `errors` se llena en fallos. | Ambigüedad confirmada en `backup_available`/`restoration_possible` y ausencia de DTO en errores. |

`CleanupReportDTO` no se modificó. Su valor por defecto `restoration_possible=True` no llegó a cambiar, aunque el método lo asigna explícitamente en la ruta normal. No se propone cambio de DTO en esta fase; se registra como deuda contractual.

## 11. Matriz de pruebas y pendientes

| Área | Evidencia reportada | Evaluación de auditoría |
|---|---|---|
| Backup y verificación | B01–B05 PASS | Revisado. B04 no cubre fallo transitorio de creación (AUD-04). |
| Atomicidad | R01–R03 PASS | Revisado. El `raise` está presente; evidencia previa, no reproducida aquí. |
| Recuperación | V01–V04 PASS, V06 PASS | Revisado con AUD-01/AUD-02. No confirma seguridad ante creación fallida. |
| V05 | NOT_RUN | Mantenido. El propio test usa `inspect.getsource` para declarar no aplicabilidad; no se convierte en PASS. |
| Cierre de conexiones | C01–C06 PASS | Revisado estáticamente; cifras no verificadas de forma independiente. |
| Temporales | W01–W05 PASS | Revisado. `remove_backup_files()` elimina principal, `-wal` y `-shm`; errores de unlink se informan. |
| Constructor y rutas | A01–A04 PASS | Revisado estructuralmente; sin ejecución propia. |
| Limpieza original | C01–C24: 20 PASS, 4 NOT_RUN | C17–C20 permanecen NOT_RUN. C21 verifica tipos del DTO en ruta de éxito, no semántica de error. |
| Bloque 1 | `test_f4_0_cli_connections.py`, exit 0 reportado | Antecedente documental; no ejecutado aquí. |
| Compilaciones | Tres `py_compile`, exit 0 reportado | Antecedente documental; no ejecutado aquí. |

Ningún `NOT_RUN` se reinterpretó como PASS. V05 sigue pendiente aunque V03/V04 cubran parcialmente el mecanismo de restauración: el alcance de esas pruebas es funcional, no el escenario alternativo identificado por V05.

## 12. Estado de la interfaz gráfica

- `src/tech_cyan/ui/main_window.py` no aparece en `git diff`.
- `btn_clean` se crea con `state="disabled"` en línea 170 y se mantiene deshabilitado en línea 465.
- Existe un mapeo preexistente `"clean_derived_data": self.adapter.clean_derived_data` en línea 271, pero el botón no puede invocarlo y no es un cambio de esta fase.
- No se encontraron llamadas nuevas desde la GUI hacia la limpieza ni cambios de presentación que oculten errores o resultados.
- No se ejecutó la aplicación.

Conclusión: la limpieza continúa sin habilitarse en la GUI.

## 13. Riesgos residuales

1. **Riesgo crítico (AUD-01):** restauración desde una ruta de backup no verificada; posible pérdida de la BD si la creación del backup falla antes de la limpieza.
2. **Riesgo alto (AUD-02):** backup eliminado sin verificación interna de la restauración.
3. **Riesgo medio (AUD-03):** DTO incoherente en éxito y ausente en errores.
4. **Riesgo medio (AUD-04):** B04 no demuestra recuperación segura ante fallo transitorio.
5. **Riesgo medio (AUD-05):** helper compartido afecta también `reindex_collection()` sin regresión específica ejecutada en esta auditoría.
6. **Riesgo medio (AUD-06):** autoría exacta de D1 no reproducible desde Git.
7. **Pendientes conocidos:** V05 y C17–C20 continúan `NOT_RUN`.
8. **Sin commit:** todos los cambios productivos y de prueba siguen en el árbol de trabajo; no hay puntos de recuperación Git para los cambios del Bloque 3.

## 14. Limitaciones de la auditoría

- No se ejecutaron pruebas ni compilaciones; por tanto, ningún PASS de esta auditoría es una ejecución independiente.
- No se instrumentaron conexiones ni se comprobó numéricamente el cierre de 8/11/10 conexiones reportado.
- No se realizó el escenario de fallo transitorio de creación de backup por las restricciones de solo lectura y seguridad de datos.
- El impacto de AUD-01 se declara potencial: la ruta de código está confirmada, pero la pérdida real no fue ejecutada.
- No se evaluó `reindex_collection()` más allá de identificar el uso compartido del helper.
- La comparación documental depende de los informes existentes; no se regeneraron sus resultados.
- No se accedió a `None-shm`, `None-wal`, bases reales ni PDFs originales.
- No se hicieron cambios correctivos; cualquier modificación requiere autorización expresa.

La evidencia concreta que falta para cerrar AUD-01 sería una ejecución aislada con fallo únicamente en la primera apertura RW del backup, sin fallar la apertura de restauración, y con comparación completa de contenido antes y después. No se ejecutó en esta fase.

## 15. Dictamen final

**CIERRE F4-0 RECHAZADO.**

Motivo: se identifica un hallazgo CRÍTICO no resuelto (AUD-01) y un hallazgo ALTO no resuelto (AUD-02) en la ruta de recuperación de `clean_derived_data()`. El alcance productivo observado está mayormente limitado a la limpieza, la atomicidad transaccional de D1 está corregida y la GUI sigue sin habilitar la operación; sin embargo, el manejador externo puede restaurar desde un backup no verificado y elimina la copia sin verificación interna del estado restaurado.

El dictamen de "REMEDIACIÓN SATISFACTORIA" del informe del Bloque 3 no es sostenible para cierre técnico sin nueva evidencia o autorización expresa de corrección. La auditoría se detiene aquí. No se modificó código productivo, GUI, tests ni documentación preexistente; no se hicieron commits ni operaciones Git destructivas; no se tocaron `None-shm` ni `None-wal`.
