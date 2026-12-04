# Informe de Endurecimiento GUI F4-1 Bloque 4 — Ciclo de Vida y Recuperación

**Proyecto:** Tech Cyan Desktop Advanced  
**Rama:** `main`  
**HEAD:** `dfc960715f71c6c067c5f523d30d4615d75fca35`  
**Fecha de emisión:** 01/12/2026  
**Idioma:** español — Markdown, UTF-8 sin BOM, saltos LF  

---

## A. Identificación

**Alcance autorizado:** intervención limitada a `src/tech_cyan/ui/main_window.py` (código productivo), pruebas en `scripts/tests/` y la presente documentación. Queda prohibido modificar código del motor, modelos, base de datos, CLI, dependencias, PDFs ni credenciales. Sin commits, sin staging.

**Archivos modificados/creados:**
- `src/tech_cyan/ui/main_window.py` — **modificado** (único archivo productivo; cambios: patrones de token, try/finally, validación de estado).
- `scripts/tests/test_f4_1_block_4_lifecycle.py` — **creado** (suite nueva, 32 pruebas: T01–T21, T27–T33 + T10b/T10c/T10d/T15b).
- `scripts/tests/test_f4_1_gui_integration.py` — **modificado** (solo arnés de mocks y una invocación del consumidor en WRK-08; 38 pruebas; exit 0).
- `docs/audits/F4_1_BLOCK_4_GUI_LIFECYCLE_HARDENING_REPORT.md` — **creado** (este informe).
- `DESIGN_F4_1_BLOCK_4.md` — **eliminado** (artefacto no autorizado creado por el agente de diseño en la raíz del repo; su contenido se absorbió en el contrato y el archivo fue removido mediante `Test-Path` → False; no existe en el árbol final).
- `calculate_hashes.py` — **eliminado** (script auxiliar de hashing creado en la raíz del repo al publicar la tabla de hashes; estaba roto —usaba secuencias de escape literales y no dividía el archivo en líneas— y contraía la regla de artefactos del repo; retirado con el mismo criterio que `DESIGN_F4_1_BLOCK_4.md`; no existe en el árbol final).

**Notas de inventario:**
- `opencode.json` estaba **modificado preexistentemente** (configuración de agentes/modelos, sin secretos), **fuera del alcance** de este bloque y **no fue tocado**.
- `None` (BD SQLite): **rastreado** por Git, mientras que `None-shm` y `None-wal` son **no rastreados**; los tres son preexistentes y **no fueron tocados** (mtime 28/11/2026).
- **No se ejecutó limpieza real** sobre ninguna colección, BD o PDF.
- Sin commits, sin staging; todo el trabajo de 5B-2..5B-5 y este bloque vive sin commitear sobre HEAD `dfc9607`.

**Agentes participantes y roles:**
- **analyst** — Etapa A (solo lectura): auditoría de brechas (identificación de huecos B1–B5, WRK-08, decisiones del orquestador).
- **architect** — Etapa B (diseño de la solución): propuestas de corrección (algunas rechazadas, artefacto no autorizado `DESIGN_F4_1_BLOCK_4.md` creado y luego eliminado).
- **developer** — Etapa C (implementación) + rondas 2 y 3 (correcciones de código): aplicó los cambios a `main_window.py` (tokens, try/finally, fallback por evento, `_outcome_communicated`).
- **tester** — Etapa D (validación independiente): ejecución fresca de 6 suites de pruebas (+ `py_compile`), verificación de determinismo, trazabilidad de aislamiento (ninguna suite abre BD real, lee PDFs reales o construye Adapter real); reporte de 162 tests PASS en total.
- **reviewer** — Etapa D (revisión de regresión, solo lectura): revisión de hallazgos, propuestas de helper `_handle_worker_finished` y endurecimiento de payload legacy (ambas rechazadas).
- **security-auditor** — Etapa D (auditoría de seguridad, solo lectura): revalidación del delta F1, confirmación de que el bypass de payload legacy es inalcanzable desde código productivo.
- **documentation** — Etapa E (redacción): redacción de este informe, aseguramiento de formato, trazabilidad y emisión del dictamen.
- **auditor** — Etapa E (auditoría final completada 01/12/2026): dictamen `COMPLETED_WITH_CONDITIONS`, 11/11 Quality Gates en PASS, 162/162 tests PASS. Punto de documentación pendiente en el momento de esa auditoría (publicación de la tabla de hashes): **cerrado** con esta versión.

**Restricciones que rigieron el trabajo:**
- No modificar archivos fuera del alcance autorizado.
- No ejecutar limpieza real sobre BD ni archivos `None*` (`None`, `None-shm`, `None-wal`).
- `btn_clean` debe permanecer `state="disabled"` en todos los caminos (política de seguridad, decisión del Bloque 5).
- No crear artefactos no autorizados en la raíz del repo.
- Usar evidencia verificada leyendo el archivo final (no copiar números de línea del encargo).

---

## B. Estado previo

Antes del Bloque 4, el árbol ya acumulaba los cambios sin commitear del Bloque 5B-2 al 5B-5 sobre el mismo HEAD (`dfc960715f71c6c067c5f523d30d4615d75fca35`). El informe previo `F4_1_BLOCK_4_MAINTENANCE_ROBUSTNESS_REPORT.md` (fechado 30/11/2026) refleja el árbol **pre-5B** y contiene afirmaciones desactualizadas respecto al árbol actual:

| Hallazgo del informe previo (30/11/2026) | Estado actual |
|---|---|
| 1. `btn_clean` con `state="normal"` / "Habilitado prematuramente" | `btn_clean` permanece `state="disabled"` en todos los caminos (política de seguridad, Bloque 5). |
| 2. `finally` en `_display_maintenance_result` que habilitaba los 3 botones incondicionalmente | `_reset_maintenance_state` solo recupera `validate`/`reindex`; `btn_clean` sigue deshabilitado por política. |
| 3. `on_closing` con `except Exception:` + `self.destroy()` inmediato | Sustituido por la máquina de estado de cierre 5B-5 (`_finalize_shutdown`, idempotencia, `_shutdown_completed`); error de `adapter.close()` se registra con `logging.getLogger(...).error(...)` en vez de `except: pass`. |
| 4. `on_closing` sin flag de cierre | Hoy `self._closing = True` actúa como guard de UI para evitar nuevas operaciones durante cierre. |

---

## C. Diagnóstico

### Matriz de requisitos (estado ANTES / AHORA)

| Req. | Descripción | ANTES | AHORA |
|---|---|---|---|
| **P-01** | La limpieza no puede iniciarse sin confirmación real del usuario (la deshabilitación visual no es el único mecanismo). | PARCIAL — botón deshabilitado y gate por `confirmed`, pero `confirmed` era controlable por el llamante | SATISFECHO — token `_cleanup_auth_token` de un solo uso, concedido solo en `on_confirm` |
| **P-02** | Cobertura de pruebas GUI ejecutables en entorno headless. | NO SATISFECHO — el arnés `MockCTk` carecía de `title`/`geometry`/`minsize`: la suite GUI no se ejecutaba (BLOCKED) | SATISFECHO — arnés reparado y motor real neutralizado: 38/38 PASS, exit 0 |
| **D.1** | Si falla la creación/inicio del hilo, el estado de mantenimiento se recupera de inmediato. | SATISFECHO | SATISFECHO (sin regresión) |
| **D.2** | Si el Adapter no está disponible, la GUI lo comunica en vez de abandonar en silencio. | NO SATISFECHO — `if not self.adapter: return` silencioso | SATISFECHO (B4) |
| **D.3** | La publicación del resultado es best-effort; el evento de `threading` es la vía primaria y el consumidor debe manejar ambas vías. | PARCIAL — solo se documentaba el evento, el consumidor no lo manejaba en operación normal | SATISFECHO (B5 + F1) |
| **D.4** | El Adapter no se cierra nunca con el worker vivo. | SATISFECHO (5B-5) | SATISFECHO (inalterado) |
| **D.5** | Un evento terminal tardío de una operación anterior no puede finalizar la operación en curso. | NO SATISFECHO — el mensaje terminal solo transportaba el nombre de la operación | SATISFECHO (B1) |
| **D.6** | El cierre de la ventana está coordinado (idempotencia + re-derivación por polling). | SATISFECHO (5B-5) | SATISFECHO (inalterado) |
| **D.7** | El ciclo de vida del diálogo de confirmación no puede dejar `_cleanup_confirmation_open` bloqueado. | NO SATISFECHO — el `finally` cubría solo `wait_window` | SATISFECHO (B2) |

### Hallazgo de la Etapa D (C1) — fuera de la matriz de requisitos D.x

| Hallazgo | ANTES | AHORA |
|---|---|---|
| El fallback de recuperación no debe sobrescribir el error específico ya mostrado al usuario | NO SATISFECHO | SATISFECHO mediante `_outcome_communicated` (el worker marca la publicación exitosa antes de señalar el evento; el fallback solo muestra el mensaje genérico si el usuario no recibió nada) |

### Brechas identificadas (B1–B5)

| Brecha | Severidad | Requisito | Descripción |
|---|---|---|---|
| **B1** | CRÍTICA | D.5 / T15 | Un evento terminal tardío de una operación anterior podía finalizar la operación en curso y liberar sus controles. |
| **B2** | ALTA | D.7 / T21 | Si la creación del diálogo de confirmación lanzaba, `_cleanup_confirmation_open` quedaba bloqueado en `True` para siempre. |
| **B3** | ALTA | P-01 / T04 | La limpieza podía dispararse porque el flag `confirmed` era controlable por el llamante, sin una autorización real de un solo uso. |
| **B4** | MEDIA | D.2 / T07 | Si el Adapter no estaba disponible, la GUI abandonaba en silencio (`if not self.adapter: return`). |
| **B5** | MEDIA | D.3 | El evento de `threading` era la vía primaria documentada, pero el consumidor no lo manejaba en operación normal (sin fallback por evento). |

### Hallazgo posterior WRK-08/§7.2

**WRK-08** fue diagnosticado inicialmente como "expectativa incompatible" y **descartado** por el implementador; el orquestador lo **revirtió** al verificar el código: era un **defecto real** — la rama no cerradora de `_process_job_queue` nunca consultaba `_worker_finished_event`, de modo que un fallo de publicación del resultado dejaba el estado de mantenimiento bloqueado. La corrección invoca `_process_job_queue()` desde el manejador del evento.

**Nota:** la recomendación del `analyst` de verificar `_cleanup_confirmation_open` para autorizar la limpieza era **inservible**: ese flag se pone a `False` antes de que `_run_maintenance` pudiera leerlo.

### Decisiones del orquestador con su alternativa descartada

1. **`DESIGN_F4_1_BLOCK_4.md` eliminado**: artefacto no autorizado creado por el agente de diseño en la raíz del repo; su contenido se absorbió en el contrato (`Test-Path` → False).
2. **`calculate_hashes.py` eliminado**: segundo artefacto no autorizado (script de hashing roto creado en la raíz del repo al publicar la tabla de hashes). Un barrido `git ls-files --others --exclude-standard` con filtro por fecha confirmó que no quedaban más artefactos de este bloque; la deuda preexistente del repo se reporta, no se borra.
3. **Token de operación capturado léxicamente** por el worker (`op_token = self._current_operation_token`): la alternativa de leer `self._current_operation_token` en el momento de publicar se descartó porque etiquetaría un evento antiguo con el token nuevo.
4. **Sin `except Exception: pass` en el `finally` del diálogo**: la alternativa de silenciar la excepción se descartó por ocultación de fallos; se usa `logging.warning` y un flag `dialog_destroyed`.
5. **Token de autorización `_cleanup_auth_token` de un solo uso**, concedido solo en `on_confirm` y consumido antes de tocar el Adapter. La alternativa de verificar `_cleanup_confirmation_open` se descartó por ser inservible: ese flag se pone a `False` antes de que `_run_maintenance` pudiera leerlo.
6. **Error visible cuando `adapter` es `None`**, comprobado después del guard `_closing`; la alternativa de `return` silencioso se descartó por abandono en silencio.
7. **`_outcome_communicated`**: el worker marca la publicación exitosa antes de señalar el evento, para que el fallback no sobrescriba el error específico ya mostrado.
8. **WRK-08 revertido por el orquestador**: el implementador lo descartó como "expectativa incompatible"; al verificar el código se vio que era un **defecto real** (la rama no cerradora nunca consultaba `_worker_finished_event`).

---

## D. Implementación

### Cambios realizados en `src/tech_cyan/ui/main_window.py` (verificados leyendo el archivo final)

| # | Corrección | Mecanismo | Referencia `ruta:línea` | IDs de la matriz T cubierta |
|---|---|---|---|---|
| **B1** | Contador monótono de tokens y validación de identidad en `_process_job_queue` | Token `_operation_token`/`_current_operation_token` capturado léxicamente por el worker; cada operación incrementa el contador y el consumidor valida la identidad del token | `main_window.py:25-29` (defaults de clase), `:58-62` (inicialización en `__init__`), `:324-325` (incremento y token en curso), `:335` (captura léxica `op_token`), `:674` (validación de identidad en el consumidor) | T11–T15b |
| **B2** | `try/finally` en `_confirm_cleanup` que cubre creación+espera, liberación de flag, `grab_release()`, `logging.warning` | `try:` protege la operación de diálogo; `finally:` garantiza `grab_release()`, el `logging.warning` y la liberación del flag `_cleanup_confirmation_open` | `main_window.py:394` (def `_confirm_cleanup`), `:396` (guard de reentrada), `:399` (flag a `True`), `:479` (liberación del flag en el `finally`) | T21 |
| **B3** | Token de autorización `_cleanup_auth_token` concedido solo en `on_confirm` y consumido en `_run_maintenance` | Token de un solo uso: se concede en `on_confirm` y se exige y consume antes de tocar el Adapter | `main_window.py:308` (exigencia del token), `:311` (consumo: la autorización no es reutilizable), `:414` (concesión en `on_confirm`) | T03/T04/T05 |
| **B4** | Error visible cuando `adapter` es `None`, comprobado después de `_closing` | Si `adapter` es `None` se muestra un error visible en lugar de callar; la comprobación se hace tras el guard de cierre | `main_window.py:291` (def `_run_maintenance`), `:295` (`if not self.adapter:`) | T07 |
| **B5** | Contrato de fallback dual (evento + cola) documentado y codificado | Fallback dual: publica por evento `worker_finished` y por cola; `_last_completed_token` registra la última operación completada y el consumidor prueba ambas vías | `main_window.py:364-365` (registro de `_last_completed_token`), `:598` (def `_process_job_queue`), `:714-715` (condición de fallback por evento) | T10b/T10c |
| **C1** | `_outcome_communicated` que previene sobrescritura del error específico | El worker marca la publicación exitosa antes de señalar el evento; el fallback solo muestra el mensaje genérico si el usuario no recibió nada | `main_window.py:344` y `:352` (marcado en el worker), `:720` (guarda del consumidor) | T10d |

### Pruebas asociadas

- **B1** → T11–T15b (eventos terminales y su gestión)
- **B2** → T21 (flag de diálogo siempre recuperado)
- **B3** → T03, T04, T05 (cancelación, invocación no autorizada, prueba controlada con token)
- **B4** → T07 (Adapter ausente)
- **B5** → T10b, T10c (recuperación por evento cuando falla la publicación; el fallback no dispara si el resultado se entregó)
- **C1** → T10d (error específico no se sobrescribe)

---

## E. Pruebas

### Resumen de suites ejecutadas y resultados

| Suite | Tests | Resultado |
|---|---|---|
| `test_f4_1_block_4_lifecycle.py` (T01–T21, T27–T33) | **32 PASS**, 0 FAIL | Determinista en 3 ejecuciones consecutivas |
| `test_f4_1_shutdown_real.py` (SHUT-01..SHUT-25) | **26 PASS** (SHUT-01 a SHUT-25) | Código productivo real; la suite SHUT cubre el cierre coordinado; los riesgos RA-01 y RA-02 están documentados en el informe de cierre 5B-5. |
| `test_f4_1_race_conditions.py` | **15 PASS** | Replica lógica propia, no importa MainWindow |
| `test_f4_1_integration_logic.py` | **32 PASS** | Replica lógica propia, no importa MainWindow |
| `test_f4_1_block_5b4_verification.py` | **19 PASS** | Replica lógica propia, no importa MainWindow |
| `test_f4_1_gui_integration.py` | **38 PASS**, 0 FAIL | exit 0; arnés reparado; banner ASCII |

**Total: 162 tests, 0 FAIL** (32+26+15+32+19+38).

**Higiene del arnés GUI:** La suite GUI pasó de **BLOCKED durante años** (el `MockCTk` carecía de `title`/`geometry`/`minsize`, por lo que `MainWindow.__init__` abortaba) a **38/38 PASS con exit 0**. Al repararla se destaparon defectos que nadie podía ver: el proceso devolvía exit 1 con todo en verde (banner no codificable en cp1252) y 4 pruebas tautológicas (`assert True`/`or True`/`pass`), ambas corregidas (verificación por grep/AST: 0 coincidencias de `assert True`, `or True` o `assert 1`; 38 registraciones = 38 pruebas únicas, 0 huérfanas).

### Matriz T01–T33 completa

| ID | Escenario | Test que lo cubre | Productivo ejercitado | Estado real |
|---|---|---|---|---|
| **T01** | btn_clean siempre deshabilitado | `test_t01_btn_clean_siempre_deshabilitado` | `_run_maintenance`, `_process_job_queue` | **PASS** |
| **T02** | callback y handler presentes | `test_t02_callback_y_handler_presentes` | Introspección ejecutada (`hasattr` sobre `MainWindow`) | **PASS** |
| **T03** | Cancelación no invoca Adapter | `test_t03_cancelacion_no_invoca_adapter` | `_confirm_cleanup`, `_run_maintenance` | **PASS** |
| **T04** | Invocación no autorizada no ejecuta limpieza | `test_t04_invocacion_no_autorizada_no_ejecuta_limpieza` | `_run_maintenance(confirmed=True)` sin token | **PASS** |
| **T05** | Prueba controlada con token | `test_t05_prueba_controlada_con_token` | Token inyectado `_cleanup_auth_token = object()` | **PASS** |
| **T06** | Ejecución correcta del worker | `test_t06_ejecucion_correcta_del_worker` | `_run_maintenance`, `wait_worker`, `_process_job_queue` | **PASS** |
| **T07** | Adapter ausente | `test_t07_adapter_ausente` | `_run_maintenance` con `obj.adapter = None` | **PASS** |
| **T08** | Excepción del Adapter | `test_t08_excepcion_del_adapter` | Worker + `_process_job_queue` con error simulado | **PASS** |
| **T09** | Excepción de thread.start() | `test_t09_excepcion_de_thread_start` | Patch de `thread.start()` fallido | **PASS** |
| **T10** | Fallo de publicación del resultado | `test_t10_fallo_de_publicacion_del_resultado` | Cola llena `maxsize=1` | **PASS** |
| **T10b** | Recuperación por evento (publicación fallida) | `test_t10b_recuperacion_por_evento_cuando_la_publicacion_falla` | Todos los caminos de worker/evento | **PASS** |
| **T10c** | El fallback no dispara si el resultado se entregó | `test_t10c_el_fallback_no_dispara_si_el_resulto_se_entrego` | Publicación OK | **PASS** |
| **T10d** | El error específico no se sobrescribe | `test_t10d_el_error_especifico_no_se_sobrescribe` | Adapter con error + pérdida de mensaje terminal | **PASS** |
| **T11** | Evento terminal válido | `test_t11_evento_terminal_valido` | `worker_finished` con token actual | **PASS** |
| **T12** | Evento incompleto | `test_t12_evento_incompleto` | Payload tupla de 1 elemento | **PASS** |
| **T13** | Evento desconocido | `test_t13_evento_desconocido` | Mensaje `tipo_desconocido` | **PASS** |
| **T14** | Evento terminal duplicado | `test_t14_evento_terminal_duplicado` | Dos `worker_finished` mismo token | **PASS** |
| **T15** | Evento antiguo tras nueva operación (vía mensaje) | `test_t15_evento_antiguo_tras_nueva_operacion` | Dos operaciones A y B, token identity | **PASS** |
| **T15b** | Evento antiguo tras nueva operación (vía evento) | `test_t15b_evento_antiguo_no_finaliza_la_operacion_nueva` | Señal tardía por evento + token check | **PASS** |
| **T16** | Excepción durante presentación | `test_t16_excepcion_durante_presentacion` | `_display_maintenance_result` con error de widget | **PASS** |
| **T17** | Controles recuperados tras fallo | `test_t17_controles_recuperados_tras_fallo` | Adapter con error | **PASS** |
| **T18** | `_maintenance_running` recuperado | `test_t18_maintenance_running_recuperado_tras_fallo_de_inicio` | Fallo de `thread.start()` | **PASS** |
| **T19** | Finalización idempotente | `test_t19_finalizacion_idempotente` | Dos invocaciones de `_reset_maintenance_state` | **PASS** |
| **T20** | Error de queue no detiene polling | `test_t20_error_de_procesamiento_no_detiene_el_polling` | Payload inválido para presentación | **PASS** |
| **T21** | Flag de diálogo siempre recuperado | `test_t21_cleanup_confirmation_open_recuperado_en_todas_las_salidas` | 4 variantes: confirm, cancel, error creación, error wait_window | **PASS** |
| **T27** | Validate conserva comportamiento | `test_t27_validate_conserva_comportamiento` | `_run_maintenance("validate_engine")` | **PASS** |
| **T28** | Reindex conserva comportamiento | `test_t28_reindex_conserva_comportamiento` | `_run_maintenance("reindex_collection")` | **PASS** |
| **T29** | Exclusión mutua | `test_t29_exclusion_mutua` | Dos operaciones consecutivas | **PASS** |
| **T30** | success=True y success=False se presentan | `test_t30_success_true_y_false_se_presentan` | `_display_maintenance_result` con OperationResult éxito y fallo | **PASS** |
| **T31** | data=None no provoca errores | `test_t31_data_none_no_provoca_errores` | DTO con `data=None` | **PASS** |
| **T32** | Semántica del DTO de respaldo | `test_t32_semantica_del_dto_de_respaldo` | `CleanupReportDTO` con `backup_available=True` | **PASS** |
| **T33** | Errores y warnings no se pierden | `test_t33_errores_y_warnings_no_se_pierden` | DTO con `warnings` y `error` | **PASS** |

**Nota:** Ningún ID se marca PASS sin una aserción ejecutada; los IDs no automatizables en este entorno se declaran BLOCKED/INCONCLUSIVE, nunca PASS.

**Cobertura de T22–T26:** Los IDs T22–T26 se cubren con los casos SHUT-* de `scripts/tests/test_f4_1_shutdown_real.py` (T22=SHUT-01, T23=SHUT-02, T24=SHUT-03, T25=SHUT-04, T26=SHUT-05).

### Quality Gates (auditoría final independiente): 11/11 Quality Gates en PASS.

| # | Criterio | Estado |
|---|---|---|
| (i) | `py_compile` exit 0 | PASS |
| (ii) | Suite nueva 100% PASS y determinista (32/32 ×3) | PASS |
| (iii) | 4 suites heredadas sin regresión (26+15+32+19 = 92 PASS) | PASS |
| (iv) | Suite GUI 100% PASS y exit 0 (38/38) | PASS |
| (v) | `git diff --check` exit 0 | PASS |
| (vi) | Matriz T01–T33 trazable, sin PASS sin aserción ejecutada (8/8 IDs muestreados con test y aserción real) | PASS |
| (vii) | `btn_clean` deshabilitado (grep: 0 coincidencias de `configure(state="normal")`) | PASS |
| (viii) | No ejecución de limpieza real (tests con dobles; `None*` con mtime intacto) | PASS |
| (ix) | Sin commits/staging ni cambios fuera de alcance | PASS |
| (x) | Máquina de cierre 5B-5 intacta (0 símbolos nuevos; 26/26 SHUT) | PASS |
| (xi) | Informe completo con A–I y dictamen | PASS |

---

## F. Regresión

- La máquina de estado de cierre **5B-5** está intacta en el árbol actual (todos los símbolos y lógicas de 5B-5 persisten sin commit, estructura preservada en working tree).
- **Limitación honesta:** el estado 5B-5 **nunca se commiteó**, así que **no existe línea base byte-a-byte en VCS**. La evidencia es:
  - Estructural: ningún identificador nuevo (`_operation_token`, `_current_operation_token`, `_cleanup_auth_token`, `_cleanup_confirmation_open`, `_last_completed_token`, `_outcome_communicated`, `op_token`) aparece dentro de los bloques congelados (verificación por lectura/grep de `main_window.py`).
  - Comportamental: 26/26 SHUT-tests PASS, 19/19 block_5b4-verification PASS, 15/15 race_conditions PASS, 32/32 integration_logic PASS, 32/32 block_4_lifecycle PASS, 38/38 GUI integration PASS — todos sobre el árbol actual sin revertir a un estado anterior.
- Hashes normalizados sobre los 7 **bloques congelados** de `main_window.py` (no archivos de prueba): normalización exacta `"\n".join(l.strip() for l in bloque.splitlines() if l.strip())` → UTF-8 → sha256 → 16 hex; extracción por **AST** (`ast.parse` + `node.lineno`/`node.end_lineno`), nunca por regex ni por rangos de línea. Los bloques, sus definiciones exactas, sus rangos y sus valores están en la tabla siguiente.
- **Comprobaciones de cordura superadas**: texto normalizado no vacío en los 7 bloques; los 5 hashes de método son distintos entre sí; ninguno es `e3b0c44298fc1c14` (sha256 de la cadena vacía).
- **Ningún bloque contiene los identificadores nuevos** de este bloque (`_operation_token`, `_current_operation_token`, `_cleanup_auth_token`, `_cleanup_confirmation_open`, `_last_completed_token`, `_outcome_communicated`, `op_token`).
- La tabla se calculó **por dos extracciones independientes** (implementador y auditoría final) que **coinciden en los 7 valores**.

### Tabla de hashes sha256 de los 7 bloques congelados

| Bloque | Definición exacta del bloque | Rango (1-indexed) | sha256[:16] |
|---|---|---|---|
| `_do_shutdown` | `FunctionDef` completo: incluye la línea `def` y el docstring | 944–954 | `fb3b5d1f2f024a8e` |
| `_schedule_shutdown_retry_if_needed` | `FunctionDef` completo | 956–981 | `4660b56bc1dc3aea` |
| `_on_shutdown_retry` | `FunctionDef` completo | 983–990 | `18d23ea9307ce8a1` |
| `_finalize_shutdown` | `FunctionDef` completo | 992–1026 | `16480f86691f8042` |
| `on_closing` | `FunctionDef` completo | 929–942 | `8bb73def6e603614` |
| flags `_shutdown_*` / `_adapter_close_*` / `_shutdown_retry_error` | Las declaraciones de esos 7 atributos en `__init__`, **excluyendo `_worker_finished_event`** (línea 56) | 49–55 | `d048c32a388746f7` |
| rama de cierre de `_process_job_queue` | Primer `if self._closing:` del método, hasta su `return` final (no incluye la rama normal posterior) | 600–649 | `70d715e8197a84f7` |

### Suites heredadas que no importan `MainWindow`

Las siguientes 3 suites heredadas replican su propia lógica y **no importan `MainWindow`**; sirven de regresión, no de prueba del código productivo. La cuarta suite heredada, `test_f4_1_shutdown_real.py` (26 PASS), **sí** ejerce el código productivo y se documenta en la sección E:

| Suite | Tests | Propósito |
|---|---|---|
| `race_conditions` | 15 PASS | Pruebas de carrera internas, sin dependencia de MainWindow |
| `integration_logic` | 32 PASS | Lógica de integración aislada |
| `block_5b4_verification` | 19 PASS | Verificación del bloque 5B-4, autonomía propia |

---

## G. Riesgos y pendientes

| ID | Severidad | Motivo de aceptación |
|---|---|---|
| **RA-01** | MEDIA, heredado de 5B-5 | Polling `after(100)` infinito si el worker nunca termina (sin watchdog). Aceptado en 5B-5; **no se modifica en este bloque**. |
| **RA-02** | MEDIA, heredado de 5B-5 | Si `adapter.close()` falla, el handle SQLite queda sin cerrar (WAL sin checkpoint); política P1 = registrar y continuar. Aceptado en 5B-5; **no se modifica aquí**. |
| **RA-B4-01** | BAJA | Payload legacy sin token tolerado en el consumidor: solo alcanzable desde las suites preexistentes de 5B-5; retirada cuando 5B-5 migre a payload con token. |
| **RA-B4-02** | BAJA | `queue.Full` silencioso en el worker: el evento garantiza la detección, pero el contenido del resultado puede perderse (en producción la cola es `queue.Queue()` sin límite, así que `put_nowait` no lanzaría `queue.Full`). |
| **RA-B4-03** | MEDIA | GUI real no verificada: el entorno es headless y todas las pruebas usan dobles de `customtkinter`. No es automatizable aquí → BLOCKED por entorno, nunca PASS. |
| **RA-B4-04** | BAJA | `btn_clean` visible pero inactivo por política (la habilitación pertenece al Bloque 5). |
| **RA-B4-05** | BAJA | En el escenario de cola llena, la pérdida del resultado solo se comunica por texto de estado; si el usuario no lo lee, el resultado operativo se pierde (decisión heredada). |

---

## H. Estado de autorización

**Qué se autorizó:**
- Corrección B1: contador monótono de tokens y validación de identidad en `_process_job_queue`.
- Corrección B2: `try/finally` en `_confirm_cleanup` que cubre creación+espera, liberación de flag, `grab_release()`, `logging.warning`.
- Corrección B3: token de autorización `_cleanup_auth_token` concedido solo al confirmar, consumido en `_run_maintenance`.
- Corrección B4: error visible cuando `adapter` es `None`, comprobado después de `_closing`.
- Corrección B5: contrato de fallback dual (evento + cola) documentado y codificado.
- Corrección C1: `_outcome_communicated` que previene sobrescritura de error específico.

**Qué NO se autorizó y por qué:**
- **Endurecer el payload legacy sin token** (propuesta del `reviewer`, ALTA): obligaría modificar la suite 5B-5 ya auditada (26 tests) y difuminaría la trazabilidad. Riesgo residual BAJA con condición de retirada documentada.
- **Extraer helper `_handle_worker_finished`** (propuesta del `reviewer`, MEDIA): abstracción especulativa YAGNI para dos vías con semántica distinta.
- **Habilitar `btn_clean` para usuario final**: permanece `state="disabled"` por política de seguridad; la autorización pertenece al Bloque 5.

- **Implementar el prompt al pie de la letra** (Etapa A): el working tree ya tenía 5B-2..5B-5 sin commit; rehacer trabajo ya validado degradaría el cierre coordinado auditado de 5B-5.

No se ejecutó ninguna operación destructiva, migración ni cambio de esquema; no se usaron autorizaciones fuera del alcance aprobado; no se habilitó `btn_clean`; no se tocó el motor, los modelos, la base de datos, el CLI, las dependencias, los PDFs, las credenciales ni los documentos canónicos (BASELINE_PLAN, PROJECT_STATUS, IMPLEMENTATION_ROADMAP, QUALITY_AND_TESTING) ni los informes históricos de F4-1.

---

## I. Dictamen

**COMPLETED_WITH_CONDITIONS**

**Justificación:** El objetivo del bloque (robustecer el ciclo de vida de mantenimiento y la recuperación de la GUI) está cumplido y verificado sobre el árbol actual. Se ejecutaron 6 suites de pruebas deterministas con un total de 162 tests todos PASS (32+26+15+32+19+38). Los cambios son reversibles, probados y no modificaron componentes protegidos (motor, BD, CLI, dependencias, PDFs, credenciales).

**Dictamen de la auditoría independiente (Etapa E, 01/12/2026):** `COMPLETED_WITH_CONDITIONS`, 11/11 Quality Gates en PASS, 162/162 tests PASS. Punto de documentación pendiente en el momento de esa auditoría (publicación de la tabla de hashes): **cerrado** con esta versión.

**Condiciones para el Bloque 5 (sin iniciar):**
1. **Verificación de la GUI en un entorno con display real** antes de habilitar `btn_clean` para el usuario final (RA-B4-03). El entorno actual es headless; todas las pruebas GUI usan dobles de `customtkinter`.
2. **Resolver o aceptar explícitamente RA-01** (watchdog del polling) y **RA-02** (`adapter.close()` fallido → WAL sin checkpoint): son riesgos heredados de 5B-5, no introducidos aquí, y condicionan la habilitación de `btn_clean`.
3. **Retirar la tolerancia del payload legacy** (RA-B4-01) cuando la suite 5B-5 migre a payload con token.
4. **Resolver RA-B4-02** (pérdida del resultado en el escenario de cola llena) si en el futuro la cola pasa a estar acotada; hoy es inalcanzable en producción.

**Recomendación:** Este informe cierra el Bloque 4 con condiciones preparadas para el Bloque 5. Queda constancia de que `btn_clean` permanecerá `state="disabled"` hasta la validación completa del Bloque 5.

---

*Fin del informe — F4-1 Bloque 4 — 01/12/2026*
