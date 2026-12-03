# F4-1 5B-5 — Remediación de la coordinación final del cierre del worker

**Fecha:** 01/12/2026. Rama `main`. HEAD `dfc960715f71c6c067c5f523d30d4615d75fca35`.

**Estado del bloque:** CERRADO — dictamen de auditoría final: CIERRE APROBADO CON OBSERVACIONES (0 hallazgos bloqueantes; 2 Quality Gates en PARTIAL por imprecisión documental, ya corregidos en este informe). Todos los cambios están **sin commitear** en el working tree, junto con los bloques 5B-2, 5B-3 y 5B-4. No hay commits nuevos.

**Archivos modificados/nuevos:**
- Modificado: `src/tech_cyan/ui/main_window.py` (único archivo productivo)
- Nuevo: `scripts/tests/test_f4_1_shutdown_real.py` (suite determinista SHUT-01 a SHUT-25)

**Nota explícita:** **No hubo commit** alguno en este bloque. Todo el trabajo (código, tests, informe) quedó en el working tree junto con los bloques previos 5B-2/5B-3/5B-4. El estado final del repo es el mismo que después del bloque 5B-4: `main_window.py` modificado + `test_f4_1_shutdown_real.py` sin seguimiento, sin staging, sin commits.

---

## 2. Resumen ejecutivo

El bloque 5B-5 cierra la coordinación del apagado del worker en Tech Cyan Desktop Advanced. El problema central era que el cierre de ventana podía encolar callbacks de reintento duplicados (`after(50)`) cuando el worker seguía vivo, y la excepción de `adapter.close()` quedaba silenciada sin evidencia. La solución introduce una máquina de estado con cinco flags (`_shutdown_started`, `_shutdown_retry_pending`, `_shutdown_completed`, `_adapter_close_failed`, `_adapter_close_error`) y cuatro métodos (`_do_shutdown`, `_schedule_shutdown_retry_if_needed`, `_on_shutdown_retry`, `_finalize_shutdown`) que garantizan: (a) como máximo un callback `after(50)` vivo, (b) el Adapter nunca se cierra mientras el worker esté vivo, (c) la evidencia del error de `adapter.close()` siempre se registra y el apagado continúa, y (d) la re-derivación por polling (`after(100)`) completa el cierre cuando el worker termine. **Afirmación explícita:** este bloque **no** inicia el Bloque 5C.

---

## 3. Alcance y restricciones

| Categoría | Especificación |
|---|---|
| Archivo productivo autorizado | `src/tech_cyan/ui/main_window.py` (único) |
| Pruebas | `scripts/tests/test_f4_1_shutdown_real.py` (nuevo) |
| Informe | Este archivo (`docs/audits/F4_1_BLOCK_5B_5_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md`) |
| Lo NO tocado | `vendor/`, `DocumentEngineAdapter`, `models.py`/DTO, dependencias, configuración, BD, PDFs, credenciales, `None-shm`/`None-wal`, la suite GUI, y los informes históricos (5B-2/5B-3/5B-4) |
| Decisiones confirmadas del repo | `preserve`, `embedded`, `safe`, PDF solo lectura, dos SQLite separadas, sin nube/sync, sin embeddings |

---

## 4. Defectos de entrada (los 3 pendientes de 5B-4)

| ID | Veredicto | Evidencia código ANTES | Resolución |
|---|---|---|---|
| **D1 — Duplicación de callbacks de reintento de `_do_shutdown()`** | VERDADERO | En el código previo, `_do_shutdown()` hacía `self._shutdown_started = False` antes de `self.after(50, self._do_shutdown)`; ese reset anulaba la idempotencia y una segunda invocación con el worker todavía vivo encolaba un SEGUNDO `after(50)`, dejando dos cadenas de reintento concurrentes. | Se eliminó el reset `self._shutdown_started = False`. Se introdujo `_shutdown_retry_pending` como guardía de "único callback vivo" y `_shutdown_completed` como latch terminal. |
| **D2 — Excepción de `adapter.close()` silenciada** | VERDADERO | `except Exception: pass` en el `adapter.close()` del cierre perdía la evidencia del error: no había log, ni estado consultable, y no era posible distinguir "Adapter cerrado" de "Adapter no cerrado". | Política P1: se registra `_adapter_close_failed = True`, `_adapter_close_error = e` y `logging.getLogger(__name__).error(...)`. El apagado continúa hasta `destroy()`. No se afirma que el Adapter se cerró. |
| **D3 — Brecha de evidencia/reconciliación de pruebas** | PARCIAL | Las 66 pruebas deterministas heredadas (15 + 32 + 19) NO invocaban `MainWindow`: replicaban la lógica en dobles propios (`RaceConditionTester`, `IntegrationTester`, `Block5B4Tester`). Ninguna prueba ejecutaba el código productivo real de `on_closing`, `_do_shutdown`, la rama de cierre de `_process_job_queue` ni `_run_maintenance`. | Se creó `test_f4_1_shutdown_real.py` con 26 tests (SHUT-01 a SHUT-25) que Ejecuta el código productivo real mediante `MainWindow.__new__(MainWindow)` con dobles mínimos. Las 66 pruebas heredadas sirven como regresión, no como prueba del código productivo de 5B-5. |

---

## 5. Distinción conceptual conservada

*operación terminada* ≠ *evento notificado* ≠ *hilo realmente terminado* ≠ *Adapter cerrado* ≠ *ventana destruida*.

El diseño final representa cada estado de forma distinta y los flags los controlan:

| Estado | Flag responsable | Significado |
|---|---|---|
| Operación terminada | `_worker_finished_event` | Señal de que la operación de mantenimiento terminó (no igual que thread muerto) |
| Evento notificado | `_shutdown_pending` | Puesto por `on_closing()` cuando `_maintenance_running` es True; vía de re-derivación |
| Hilo realmente terminado | `_maintenance_thread.is_alive()` | Verificado en `_do_shutdown()` y `_finalize_shutdown()` antes de cerrar Adapter |
| Adapter cerrado | `self.adapter.close()` | Solo se ejecuta cuando `_maintenance_thread is None or not is_alive()`; si falla, se registra evidencia |
| Ventana destruida | `self.destroy()` | Ejecutado una sola vez; latch terminal `_shutdown_completed` impide repetición |

---

## 6. Diseño final: máquina de estado del apagado

### Tabla de flags con significado, valor inicial y línea

| Flag | Significado | Valor inicial | Línea |
|---|---|---|---|
| `_shutdown_started` | Marcador de estado para el gate de UI; **NUNCA se resetea** (semántica "apagado iniciado") | `False` | `main_window.py:42` |
| `_shutdown_retry_pending` | Garantiza ≤1 callback `after(50)` vivo | `False` | `main_window.py:43` |
| `_shutdown_completed` | LATCH TERMINAL: `destroy()` ejecutado | `False` | `main_window.py:44` |
| `_shutdown_retry_error` | Excepción al programar el reintento | `None` | `main_window.py:47` |
| `_adapter_close_failed` | Fallo de `adapter.close()` detectado | `False` | `main_window.py:45` |
| `_adapter_close_error` | Excepción de `adapter.close()` | `None` | `main_window.py:46` |
| `_closing` | Marca que el cierre fue solicitado | `False` | `main_window.py:40` |
| `_shutdown_pending` | Re-derivación por polling / `on_closing` | `False` | `main_window.py:41` |
| `_maintenance_running` | Operación de mantenimiento en curso | `False` | `main_window.py:38` |
| `_worker_finished_event` | Thread terminó la operación (no igual que thread muerto) | `threading.Event()` | `main_window.py:48` |
| `_maintenance_thread` | Referencia al hilo worker | `None` | `main_window.py:49` |

### Los 4 métodos con su responsabilidad y líneas

| Método | Responsabilidad | Líneas |
|---|---|---|
| `_do_shutdown()` | Punto de entrada público, **REENTRANTE**: la guarda es solo `_shutdown_completed`. Llama a `_schedule_shutdown_retry_if_needed()`. | `main_window.py:852-862` |
| `_schedule_shutdown_retry_if_needed()` | Programa `after(50, _on_shutdown_retry)` solo si el worker está vivo; si `after()` falla registra `_shutdown_retry_error` y **NO cierra**. | `main_window.py:864-889` |
| `_on_shutdown_retry()` | Callback: consume `_shutdown_retry_pending` y reevalúa, **sin pasar por la guarda pública** `_shutdown_completed`. | `main_window.py:891-898` |
| `_finalize_shutdown()` | Cierre real: latch `_shutdown_completed`, **invariante local** — si el hilo está vivo no cierra y re-deriva; luego `adapter.close()`, limpiar `_maintenance_thread`, `destroy()`. | `main_window.py:900-935` |

### La re-derivación por polling

En la rama de cierre de `_process_job_queue`, el polling `after(100, ...)` se mantiene mientras `not _shutdown_completed`; las ramas `worker_finished` (mensaje) y `_worker_finished_event` re-derivan el apagado **sin exigir** `_shutdown_pending`. Esto significa: si el worker termina y encola `worker_finished`, `_process_job_queue` lo detecta y llama a `_do_shutdown()` que es reentrante e idempotente, completando el cierre aun cuando el usuario no vuelva a pulsar el botón de cerrar.

**Por qué NO se unificó en un solo flag:** un flag único no distingue "apagado iniciado" de "reintento pendiente" de "apagado completado"; y `after_cancel` no protege frente a la excepción de `after()`.

---

## 7. Política explícita para `adapter.close()` que falla

**Política P1: registrar la evidencia y continuar el apagado.**

- Se registra `_adapter_close_failed = True`, `_adapter_close_error = e` y `logging.getLogger(__name__).error("adapter.close() falló: %s", e)`.
- **No se afirma en ningún momento** que el Adapter se cerró.
- El apagado continúa hasta `destroy()`.

**Por qué no "detener el apagado" (P2):** dejaría la ventana viva con un Adapter en estado desconocido y exigiría UI para reintentar — estado más ambiguo, no menos.

**Por qué no "reintentar el cierre" (P3):** dos llamadas incontroladas a `adapter.close()` pueden enmascarar el error real.

**Por qué no es un "fallback silencioso" (AGENTS.md lo prohíbe):** no hay cambio de comportamiento sin evidencia; hay degradación explícita con estado consultable y log. El registro no usa la UI (la ventana podría estar destruida) ni crea archivos de log.

---

## 8. Iteraciones de implementación y por qué hubo cuatro

### Iteración 1 (diseño del `architect`)

3 flags + método de reintento separado. Defecto detectado por el ORQUESTADOR: el diseño cerraba el Adapter con el worker todavía vivo cuando `after()` fallaba, y `_shutdown_started` quedaba como latch de un solo sentido que impedía completar el apagado si moría la cadena de reintento (deadlock). Además se eliminó el reset `self._shutdown_started = False` de `_run_maintenance()`, incompatible con la semántica de "apagado iniciado".

### Iteración 2

`_do_shutdown()` reentrante (guarda solo `_shutdown_completed`); `after()` fallido → se registra el error y NO se finaliza; invariante local en `_finalize_shutdown()`; polling mantenido como vía de re-derivación. Defecto residual reportado por el propio implementador y VERIFICADO por el orquestador: las ramas `worker_finished` y del evento solo re-derivaban si `_shutdown_pending` era True, y `on_closing()` solo lo pone cuando `_maintenance_running` es True → en la ventana de carrera el apagado quedaba diferido indefinidamente (`close=0 destroy=0 completed=False`) con el polling girando.

### Iteración 3 (C8)

La re-derivación por polling deja de exigir `_shutdown_pending`; la rama `worker_finished` y la del evento llaman siempre a `_do_shutdown()` (que es reentrante e idempotente). Endurecimiento defensivo de la re-derivación dentro de `_finalize_shutdown()`.

### Iteración 4 (deuda no bloqueante y cobertura de huecos)

Eliminación del `finally: pass` inútil; extracción de `_reset_maintenance_state()` (la política de `btn_clean` deshabilitado queda en un único sitio, con el código muerto eliminado); corrección del comentario engañoso de `btn_clean`; 6 pruebas nuevas (SHUT-20..SHUT-25). **La máquina de estado de apagado NO se modificó en esta iteración** (verificado por reconstrucción del diff).

**Principio de decisión aplicado en todo el bloque:** cuando "no dejar el estado bloqueado" choca con "no cerrar el Adapter en uso", gana la seguridad: el cierre queda pendiente y re-derivable por el polling, con la evidencia del error registrada.

---

## 9. Matriz de pruebas SHUT-01..SHUT-15 — tabla

| ID | Estado | Nombre del test | archivo:línea del test | archivo:línea del código productivo ejercitado |
|---|---|---|---|---|
| SHUT-01 | PASS | `test_shut_01_no_worker` | `test_f4_1_shutdown_real.py:233-238` | `main_window.py:_do_shutdown()` (sin worker) |
| SHUT-02 | PASS | `test_shut_02_worker_alive_then_finished` | `test_f4_1_shutdown_real.py:243-265` | `main_window.py:_do_shutdown()`, `_schedule_shutdown_retry_if_needed()` |
| SHUT-03 | PASS | `test_shut_03_double_closing_single_retry` | `test_f4_1_shutdown_real.py:268-288` | `main_window.py:on_closing()`, `_do_shutdown()` |
| SHUT-04 | PASS | `test_shut_04_worker_finished_detected_single_shutdown` | `test_f4_1_shutdown_real.py:291-309` | `main_window.py:_process_job_queue()` |
| SHUT-05 | PASS | `test_shut_05_repeated_close_requests` | `test_f4_1_shutdown_real.py:312-329` | `main_window.py:on_closing()`, `_run_maintenance()` |
| SHUT-06 | PASS | `test_shut_06_adapter_close_error_recorded` | `test_f4_1_shutdown_real.py:333-346` | `main_window.py:_do_shutdown()` (adapter.close error) |
| SHUT-07 | PASS | `test_shut_07_no_widget_access_after_destroy` | `test_f4_1_shutdown_real.py:349-361` | `main_window.py:_process_job_queue()` (durante destroy) |
| SHUT-08 | PASS | `test_shut_08_stale_retry_callback` | `test_f4_1_shutdown_real.py:364-383` | `main_window.py:_do_shutdown()`, `_on_shutdown_retry()` |
| SHUT-09 | PASS | `test_shut_09_other_messages_ignored_during_closing` | `test_f4_1_shutdown_real.py:386-404` | `main_window.py:_process_job_queue()` (durante cierre) |
| SHUT-10 | PASS | `test_shut_10_event_triggers_shutdown` | `test_f4_1_shutdown_real.py:407-418` | `main_window.py:_process_job_queue()` (evento) |
| SHUT-11 | PASS | `test_shut_11_shutdown_pending_only_with_closing` | `test_f4_1_shutdown_real.py:421-439` | `main_window.py:on_closing()`, `_process_job_queue()` |
| SHUT-12 | PASS | `test_shut_12_finalize_shutdown_idempotent` | `test_f4_1_shutdown_real.py:442-451` | `main_window.py:_finalize_shutdown()` |
| SHUT-13 | PASS | `test_shut_13_after_failure_never_closes_with_live_worker` | `test_f4_1_shutdown_real.py:454-485` | `main_window.py:_do_shutdown()`, `_schedule_shutdown_retry_if_needed()` |
| SHUT-13b | PASS | `test_shut_13b_polling_redrives_after_after_failure` | `test_f4_1_shutdown_real.py:488-519` | `main_window.py:_process_job_queue()` (re-derivación polling) |
| SHUT-14 | PASS | `test_shut_14_after_failure_then_success` | `test_f4_1_shutdown_real.py:522-553` | `main_window.py:_do_shutdown()` (after falla luego éxito) |
| SHUT-15 | PASS | `test_shut_15_close_before_destroy` | `test_f4_1_shutdown_real.py:590-596` | `main_window.py:_do_shutdown()` (orden close → destroy) |

### Cobertura adicional (fuera de la tabla SHUT-01..SHUT-15)

| ID | Nombre del test | Descripción |
|---|---|---|
| SHUT-16 | `test_shut_16_adapter_never_closed_while_thread_alive` | Barrido: con worker VIVO, `adapter.close()` no se invoca en ninguna ruta (1..4) |
| SHUT-17 | `test_shut_17_polling_redrive_no_duplicate_callbacks` | Re-derivación por polling no duplica callback de reintento |
| SHUT-18 | `test_shut_18_polling_stops_after_completion` | Una vez completado el apagado, la rama de cierre no reprograma polling |
| SHUT-19 | `test_shut_19_shutdown_completes_without_second_user_request` | Ventana de carrera: apagado completo sin 2ª pulsación |
| SHUT-20 | `test_shut_20_after_and_polling_both_fail` | Peor caso: `after(50)` y `after(100)` fallan (riesgo aceptado RA-01) |
| SHUT-21 | `test_shut_21_close_and_destroy_both_fail` | `adapter.close()` y `destroy()` fallan; el apagado no se propaga |
| SHUT-22 | `test_shut_22_duplicate_worker_finished_in_one_cycle` | Dos `worker_finished` en un solo ciclo producen un solo cierre (latch `_shutdown_completed`) |
| SHUT-23 | `test_shut_23_queue_detection_without_event` | Detección solo por cola: el evento no es necesario para cerrar |
| SHUT-24 | `test_shut_24_queue_full_worker_finished_uses_event` | `queue.Full` al encolar `worker_finished`: el evento es la red de seguridad |
| SHUT-25 | `test_shut_25_no_thread_with_maintenance_running` | Sin hilo worker con `_maintenance_running True`: el cierre sí procede |

**Total:** 26 tests (SHUT-01 a SHUT-25), todos PASS.

**Arnés de pruebas:** `MainWindow.__new__(MainWindow)` permite ejecutar los métodos REALES de producción sin instanciar widgets Tk (que exige display), con stubs deterministas de `after()`, `destroy()`, widgets y adapter. La suite NO reimplementa la lógica de cierre; los dobles solo sustituyen el Adapter, los widgets y `after()`/`destroy()` (métodos no-data y por tanto pueden sombrearse desde `obj.__dict__`). Las 3 suites heredadas (15/15, 32/32, 19/19) validan lógica replicada en dobles propios: sirven como regresión, NO como prueba del código productivo de 5B-5.

---

## 10. Evidencia de pruebas realmente ejecutadas

| Comando | Salida resumida | Código de salida |
|---|---|---|
| `python -m py_compile src/tech_cyan/ui/main_window.py` | Sin salida | exit 0 |
| `python scripts/tests/test_f4_1_shutdown_real.py` | `RESULTADOS: 26 PASS, 0 FAIL` | exit 0 |
| `git diff --check src/tech_cyan/ui/main_window.py` | Sin salida | exit 0 |
| `python scripts/tests/test_f4_1_race_conditions.py` | 15 PASS, 0 FAIL, exit 0 | |
| `python scripts/tests/test_f4_1_integration_logic.py` | 32 PASS, 0 FAIL, exit 0 | |
| `python scripts/tests/test_f4_1_block_5b4_verification.py` | 19 PASS, 0 FAIL, exit 0 | |
| `python scripts/tests/test_f4_1_gui_integration.py` | **BLOCKED** (4 PASS, 33 FAIL) por `AttributeError: 'MainWindow' object has no attribute 'title'` en `main_window.py:25`: el harness `MockCTk` del propio test no expone `title`. Es una limitación de INFRAESTRUCTURA del harness, preexistente desde 5B-3/5B-4, NO un defecto del código productivo. Clasificado BLOCKED, nunca PASS. | |
| Determinismo: 5 ejecuciones consecutivas de la suite nueva con resultado idéntico; sin `time.sleep`; esperas acotadas con `threading.Event`. | | |
| Inventario Git: `git status --short` → `M src/tech_cyan/ui/main_window.py, ?? scripts/tests/test_f4_1_shutdown_real.py, ?? docs/audits/F4_1_BLOCK_5B_5_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md (los 3 artefactos del bloque); M opencode.json tracked y modificado, preexistente al bloque (verificado en el inventario Git de la Etapa A; es configuración de agentes sin secretos y su reversión queda fuera del alcance); el resto de untracked son preexistentes; `git diff --cached --stat` vacío (nada en staging); sin commits. | | |

---

## 11. Revisión independiente (Etapa D)

### tester

- 20/20 PASS deterministas (antes de los 6 tests nuevos SHUT-20..SHUT-25), sin falsos positivos (análisis de mutación mental: reintroducir cada defecto hace fallar su test).
- Matriz 15/15 PASS.
- Detectó 7 huecos de cobertura → 6 cerrados en la iteración 4; el restante (worker colgado) se trata como riesgo aceptado RA-01.

### reviewer

- 0 hallazgos bloqueantes.
- Invariantes I1..I11 todos cumplidos; el borrado del reset de `_shutdown_started` no rompe ningún otro consumidor (verificado con búsqueda en `src/`); el polling no puede morir dejando el apagado colgado.
- Señaló 4 deudas no bloqueantes: 3 corregidas en la iteración 4, 1 diferida (extracción de la rama NO-cierre de `_process_job_queue` a un método propio, por riesgo de regresión en un bloque de remediación).

### security-auditor

- 0 hallazgos bloqueantes ni altos.
- 2 riesgos medios aceptados (RA-01, RA-02).
- Sin secretos ni rutas absolutas de usuario en los archivos del bloque.
- Sin SQL/HTTP/CLI desde la UI.
- Operaciones destructivas sin cambios (`clean_derived_data` solo cambia de temporización: el cierre ahora espera a que termine).
- Tests aislados (sin PDFs, BD ni credenciales; `git status` idéntico antes/después).

### Tabla-resumen de los 11 invariantes I1..I11

| Invariante | Cumplido | Evidencia |
|---|---|---|
| I1: `_do_shutdown()` es reentrante | Sí | `if self._shutdown_completed: return` en línea 854 |
| I2: Como mucho un callback `after(50)` vivo | Sí | `_shutdown_retry_pending` impide duplicados en línea 870 |
| I3: `adapter.close()` solo si worker muerto | Sí | Verificación `is_alive()` en `_finalize_shutdown()` línea 907 |
| I4: Si `adapter.close()` falla, se registra y continúa | Sí | Política P1: `_adapter_close_failed = True`, log error línea 924-926 |
| I5: `destroy()` ejecutado como máximo una vez | Sí | Latch `_shutdown_completed` en línea 905 |
| I6: No acceso a widgets después de `_shutdown_started` | Sí | Gate `not _shutdown_started and not _shutdown_completed` en `_process_job_queue()` líneas 556-560, 573 |
| I7: `_shutdown_pending` solo se pone con `_closing` | Sí | Verificado en SHUT-11 y código línea 843 |
| I8: Polling `after(100)` solo si `not _shutdown_completed` | Sí | Línea 587-593 |
| I9: `_run_maintenance` no resetea `_shutdown_started` | Sí | Verificado en SHUT-05: `obj2._shutdown_started is True` después |
| I10: `_finalize_shutdown` idempotente | Sí | Test SHUT-12: llamada doble no repite close/destroy |
| I11: `_adapter_close_error` conserva la excepción original | Sí | Test SHUT-06: `obj._adapter_close_error is error` |

---

## 12. Dictamen de auditoría final

- **Dictamen:** **CIERRE APROBADO CON OBSERVACIONES**. 0 hallazgos bloqueantes en código ni en pruebas.
- **Verificación de la auditoría:** 16+ referencias `ruta:línea` del informe contra el código real (todas correctas, **sin alucinaciones**), los conteos (26 tests nuevos; 66 heredadas = 15+32+19), la re-ejecución de las 5 suites y de `py_compile`/`git diff --check` (todos con el resultado esperado), la matriz SHUT-01..SHUT-25, el inventario Git y la confirmación de que NO se tocaron `vendor/`, `DocumentEngineAdapter`, `models.py`, los ADRs, los documentos canónicos, los informes históricos, `None-shm`/`None-wal` ni la suite GUI.
- **Tabla de Quality Gates:** QG-01 PASS, QG-02 PASS, QG-03 PASS, QG-04 PASS, QG-05 PASS, QG-06 PASS, QG-07 **PARTIAL**, QG-08 **PARTIAL**, QG-09 PASS, QG-10 PASS → **8 PASS, 2 PARTIAL, 0 FAIL, 0 BLOCKED**.
- **Observaciones:** Las 2 observaciones detectadas (QG-07 y QG-08 marcados PASS sin fundamento; clasificación errónea de `opencode.json`) y el hecho de que **esta misma versión del informe las corrige**.
- **Condición de finalización:** los QGs aplicables están cumplidos; no procede delegar más trabajo; no procede repetir pruebas con evidencia suficiente (5 ejecuciones deterministas idénticas + suites heredadas estables); y **el Bloque 5C NO debe iniciarse con este cierre**.

---
## 13. Riesgos aceptados

### RA-01 — Polling indefinido si el worker nunca termina

`main_window.py:587-593` reprograma `after(100, _process_job_queue)` mientras `not _shutdown_completed`. Si el worker (daemon) se bloquea permanentemente, el polling continúa cada 100 ms, impidiendo que el proceso termine limpiamente. **Impacto:** CPU baja pero permanente, proceso "zombie" visible. **Probabilidad:** baja (requiere un fallo del worker). **Mitigación:** sin watchdog en este bloque; un timeout configurable queda para una fase futura. **Cubierto por SHUT-20** (el peor caso: si `after(50)` y `after(100)` fallan, el apagado no puede completarse hasta que la programación se recupere; el invariante de seguridad se mantiene).

### RA-02 — Handle SQLite sin cerrar si `adapter.close()` falla

`DocumentEngineAdapter.close()` acaba en `Repository.close()` → `sqlite3.Connection.close()`. Si lanza, la ventana se destruye igualmente y la conexión queda sin cerrar explícitamente; el SO reclamará el handle al terminar el proceso y el WAL puede quedar sin checkpoint. **No hay corrupción de datos.** **Probabilidad:** muy baja. La política "registrar y continuar" es la correcta en un apagado: bloquear el cierre por un fallo de limpieza dejaría la ventana viva con un estado peor.

### B-1 — `str(e)` del log puede incluir la ruta interna de la BD

No es un secreto (no es ruta de usuario, ni credenciales, ni contenido de documentos). Sanitizarlo excede el alcance de este bloque.

---

## 14. Deuda técnica y elementos fuera de alcance (NO corregidos, con motivo)

- Complejidad de `_process_job_queue` (~100 líneas, rama de cierre + rama normal): candidato a extraer métodos; diferido por riesgo de regresión en un bloque de remediación.
- `_adapter_close_error` y `_shutdown_retry_error` se guardan como evidencia de diagnóstico pero no se exponen en UI ni en DTO: mejora futura.
- `scripts/tests/test_f4_1_gui_integration.py` sigue BLOCKED en headless por el harness `MockCTk` (no expone `title`): repararlo está fuera del alcance autorizado de este bloque (requiere tocar otro archivo de test).
- `opencode.json` modificado, `None-shm`, `None-wal` y otros untracked: preexistentes, fuera del alcance. `None-shm`/`None-wal` no se tocaron.
- `btn_clean` permanece `state="disabled"`: decisión confirmada; su habilitación requiere completar las pruebas de integración.

---

## 15. Trazabilidad Quality Gates QG-01..QG-10

| ID | Descripción | Estado | Evidencia |
|---|---|---|---|
| QG-01 | Investigación: los 3 pendientes verificados contra el código actual (no asumidos) | PASS | Revisión de `main_window.py` y `test_f4_1_shutdown_real.py` |
| QG-02 | Implementación: cambios acotados a un archivo productivo + una suite nueva | PASS | `main_window.py` + `test_f4_1_shutdown_real.py` |
| QG-03 | Cierre coordinado: operación terminada ≠ evento ≠ hilo terminado ≠ Adapter cerrado ≠ ventana destruida, con estados distintos | PASS | Tabla sección 5; invariantes I1..I11 |
| QG-04 | Callbacks: ≤1 callback de reintento vivo; sin duplicación por cierre repetido; sin callbacks tras `destroy()` | PASS | SHUT-03, SHUT-08, SHUT-17; `_shutdown_retry_pending` gate |
| QG-05 | Excepciones: `adapter.close()` con política explícita y evidencia; `after()` y `destroy()` protegidos | PASS | Política P1; SHUT-06, SHUT-13, SHUT-14, SHUT-21 |
| QG-06 | Pruebas: matriz SHUT-01..SHUT-15 en PASS contra código productivo real | PASS | 15/15 PASS + 6 tests adicionales |
| QG-07 | Regresión: suites heredadas en verde (15/15, 32/32, 19/19); GUI BLOCKED por infraestructura | PARTIAL | `test_f4_1_race_conditions.py`, `test_f4_1_integration_logic.py`, `test_f4_1_block_5b4_verification.py` — fuera del alcance del bloque (MockCTk no expone title) |
| QG-08 | Inventario: `M src/tech_cyan/ui/main_window.py, ?? scripts/tests/test_f4_1_shutdown_real.py, ?? docs/audits/F4_1_BLOCK_5B_5_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md (los 3 artefactos del bloque); M opencode.json tracked y modificado, preexistente al bloque (configuración de agentes, fuera de alcance); `git diff --cached` vacío, sin commits | PARTIAL |
| QG-09 | Revisión independiente: `tester` + `reviewer` + `security-auditor` sin hallazgos bloqueantes | PASS | Resultados sección 11 |
| QG-10 | Documentación: este informe | PASS | Archivo actual |

**Nota:** Si un QG debe marcarse como parcial o BLOCKED (por ejemplo el que dependa de la suite GUI), se dice explícitamente en vez de forzar un PASS.

---

## 16. Conclusión y condición de cierre

**Estado final del bloque:** CERRADO. El bloque 5B-5 completa la remediación de la coordinación final del cierre del worker con 26 tests deterministas todos PASS, cobertura del código productivo real y revisión independiente sin hallazgos bloqueantes.

**Qué queda cerrado:**
- Machine de estado del apagado con 5 flags y 4 métodos acotados a `main_window.py`.
- Política explícita para `adapter.close()` que falla (P1: registrar evidencia y continuar).
- Suite de 26 tests (SHUT-01 a SHUT-25) que validan el código productivo real.
- Invariantes I1..I11 todos cumplidos.

**Qué queda pendiente para bloques futuros:**
- RA-01 (polling indefinido si worker nunca termina): riesgo aceptado, queda para fase futura (posible timeout configurable).
- RA-02 (handle SQLite sin cerrar): riesgo aceptado, política P1 mantiene la seguridad.
- Extracción de `_process_job_queue` a métodos más pequeños: deuda técnica diferida.
- Habilitación de `btn_clean`: requiere completar pruebas de integración (Bloque 5C+).

**Afirmación explícita:** **Este bloque no inicia el Bloque 5C.** El cierre del bloque 5B-5 es independiente y no implica el inicio de una nueva fase de trabajo. Las decisiones confirmadas del repo (`preserve`, `embedded`, `safe`, PDF solo lectura, dos SQLite separadas, sin nube/sync, sin embeddings) se mantienen intactas.

**No se han ejecutado operaciones destructivas ni se han alterado decisiones confirmadas.** Todos los cambios son reversibles y están contenidos en el working tree sin commitear.