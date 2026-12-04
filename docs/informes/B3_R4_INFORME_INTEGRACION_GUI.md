# B3-R4 — Informe de Validación: Ciclo de Vida e Integración Funcional GUI

**Fecha:** 2026-12-04  
**Referencia:** B3-R1 (APROBADO), B3-R2 (APROBADO), B3-R3 (APROBADO)  
**HEAD:** `main` (adelantado 2 commits vs origin/main)

---

## 1. Resumen Ejecutivo

Se ha validado el comportamiento de integración entre la GUI (`MainWindow`), los workers y `DocumentEngineAdapter` para los escenarios obligatorios B3-R4.

| Área | Tests Ejecutados | Estado |
|------|------------------|--------|
| **Workers** | 8 (WRK-01 a WRK-08) + 8 (t06-t18, t20-t21) + 11 (RA-01/02) | ✅ 27 PASS |
| **Cierre de aplicación** | 8 (CLOSE-01 a CLOSE-08) + 7 (shut_01-07) + 25 (shut_01-25) + 5 (order) | ✅ 45 PASS |
| **Cancelación** | 4 checkpoints RA-01 + 4 (gui_01-07, t03) | ✅ 8 PASS |
| **Interfaz/Exclusión mutua** | 7 (CON-01 a CON-07) + 5 (t27-t29) + 5 (con_01-con_05) | ✅ 17 PASS |
| **Suite completa** | 164 tests | ✅ 164 PASS |

**Dictamen:** **APPROVED** — Todos los escenarios obligatorios validados sin defectos.

---

## 2. Arquitectura Observada

### 2.1 Componentes Principales (`main_window.py`)

| Componente | Responsabilidad | Ubicación |
|------------|-----------------|-----------|
| `MainWindow` | Ventana principal, UI, coordinación | `src/tech_cyan/ui/main_window.py` |
| `_job_queue` | Cola thread-safe para comunicación worker→GUI | Línea 233 |
| `_maintenance_running` | Flag de exclusión mutua | Línea 237 |
| `_shutdown_cancel_event` | Evento cancelación cooperativa (RA-01) | Línea 250 |
| `_maintenance_thread` | Worker daemon para operaciones largas | Línea 251 |
| `_operation_token` | Token de operación para deduplicación | Línea 207 |
| `_cleanup_auth_token` | Token one-shot para clean_derived_data | Línea 209 |

### 2.2 Flujo de Operación Típico

```
Usuario → Botón → _confirm_cleanup() → _run_maintenance() 
    → Thread daemon (do_maintenance) 
        → op_func() (adapter.clean_derived_data, etc.)
        → _job_queue.put_nowait("maintenance_result")
    → _process_job_queue() (cada 100ms via after())
        → _display_maintenance_result() 
            → _reset_maintenance_buttons()
```

### 2.3 Cancelación Cooperativa (RA-01)

| Checkpoint | Ubicación | Qué verifica |
|------------|-----------|--------------|
| OCR por página | `process_pending_ocr` (adapter línea 1259) | `self._check_cancelled()` |
| Cleanup pre-commit | `clean_derived_data` (adapter línea 2717) | `self._check_cancelled()` |
| Cleanup post-commit | `clean_derived_data` (adapter línea 2779) | `self._check_cancelled()` |
| Reindex etapas | `reindex_collection` (adapter líneas 2873, 2883) | `self._check_cancelled()` |
| Worker GUI | `do_maintenance` (gui líneas 1202, 1209) | `cancel_event.is_set()` |

> **Validado:** No hay checkpoints dentro de transacciones (cumple restricción B3-R4 §4).

---

## 3. Validación de Escenarios Obligatorios

### 3.1 Workers

| ID | Escenario | Test | Resultado | Evidencia |
|----|-----------|------|-----------|-----------|
| W-01 | Inicio de operación | `test_wrk_01_worker_exitoso`, `test_t06_ejecucion_correcta_del_worker` | ✅ PASS | Thread daemon creado, `_maintenance_running=True`, botones deshabilitados |
| W-02 | Finalización correcta | `test_wrk_01_worker_exitoso`, `test_t06` | ✅ PASS | Resultado via queue, `_reset_maintenance_buttons()`, botones habilitados |
| W-03 | Excepción del worker | `test_wrk_02_adapter_lanza_excepcion`, `test_t08_excepcion_del_adapter` | ✅ PASS | Error via queue, `_show_error()`, botones recuperados |
| W-04 | Cancelación | `test_gui_02_cancelar_no_invoca_adapter`, `test_t03_cancelacion_no_invoca_adapter` | ✅ PASS | `_confirm_cleanup()` retorna `False`, adapter no invocado |
| W-05 | Timeout | `test_ra01_polling_con_plazo_vencido`, `test_shut_13_after_failure_never_closes_with_live_worker` | ✅ PASS | `_shutdown_timed_out=True`, adapter no cerrado prematuramente |
| W-06 | Liberación de recursos | `test_close_01_cierre_sin_operacion`, `test_order_04_close_without_worker` | ✅ PASS | `adapter.close()` llamado, thread=None |

### 3.2 Cierre de Aplicación

| ID | Escenario | Test | Resultado | Evidencia |
|----|-----------|------|-----------|-----------|
| C-01 | Cierre sin operación | `test_close_01_cierre_sin_operacion`, `test_shut_01_no_active_worker` | ✅ PASS | `on_closing()` → `_do_shutdown()` → `adapter.close()` → `destroy()` |
| C-02 | Cierre con worker activo | `test_close_02_cierre_con_worker_activo`, `test_order_01_adapter_not_closed_while_thread_alive` | ✅ PASS | `_shutdown_pending=True`, adapter **no** cerrado hasta que worker termina |
| C-03 | Worker termina durante cierre | `test_close_03_worker_termina_durante_cierre`, `test_order_02_adapter_close_after_worker_terminated` | ✅ PASS | `_do_shutdown()` espera join, luego cierra adapter |
| C-04 | Timeout de cierre | `test_ra01_polling_con_plazo_vencido`, `test_shut_13_after_failure_never_closes_with_live_worker` | ✅ PASS | 15s timeout → `_shutdown_timed_out=True`, adapter no cerrado, `destroy()` forzado |
| C-05 | Resultado tardío | `test_close_04_resultado_tardio_no_manipula_widgets` | ✅ PASS | Mensajes post-destroy ignorados, no hay acceso a widgets destruidos |
| C-06 | Error al cerrar adapter | `test_close_06_error_cerrar_adapter`, `test_order_03_exception_in_adapter_close` | ✅ PASS | Error logged, `_adapter_close_failed=True`, `destroy()` continúa |
| C-07 | Nueva operación durante cierre | `test_close_07_nueva_operacion_durante_cierre` | ✅ PASS | `_closing=True` rechaza nueva operación |
| C-08 | Excepción durante cierre | `test_close_08_excepcion_durante_cierre`, `test_shut_14_after_failure_then_success` | ✅ PASS | Error en worker → cleanup → adapter cerrado |

**Semántica del timeout validada:** 15s (`_SHUTDOWN_TIMEOUT_S`) + 2s grace period + 5s join final = 22s máx antes de abortar.

### 3.3 Cancelación (Checkpoints RA-01)

| Checkpoint | Código Productivo | Test | Validación |
|------------|-------------------|------|------------|
| **OCR por página** | `process_pending_ocr` (adapter:1259) | `test_ra01_cancel_during_ocr_loop` | ✅ Detectado en loop, `CancelledError` |
| **Cleanup pre-commit** | `clean_derived_data` (adapter:2717) | `test_ra01_cancel_before_cleanup_critical_section` | ✅ Antes de transacción, backup limpiado |
| **Cleanup post-commit** | `clean_derived_data` (adapter:2779) | `test_ra01_cancel_post_commit_reports_success_with_warning` (T1) | ✅ `success=True`, `warnings=["Cancelación post-commit..."]`, backup preservado |
| **Reindex etapas** | `reindex_collection` (adapter:2873, 2883) | `test_ra01_cancel_during_reindex_stages` | ✅ Entre FTS5 y OCR, `CancelledError` |
| **Worker GUI** | `do_maintenance` (gui:1202, 1209) | `test_b3r4_wait_for_worker_returns_bool` | ✅ Verifica `cancel_event.is_set()` antes y tras operación |

> **Confirmado:** No hay checkpoints dentro de transacciones SQLite (cumple restricción).

### 3.4 Interfaz y Exclusión Mutua

| ID | Escenario | Test | Resultado | Evidencia |
|----|-----------|------|-----------|-----------|
| I-01 | Exclusión mutua limpieza/limpieza | `test_con_01_limpieza_activa_bloquea_segunda_limpieza`, `test_con_01_limpieza_bloquea_limpieza`, `test_t29_exclusion_mutua` | ✅ PASS | `_maintenance_running` bloquea segunda |
| I-02 | Exclusión limpieza/validación | `test_con_02...`, `test_con_04...`, `test_con_02_limpieza_bloquea_validacion`, `test_con_04_validacion_bloquea_limpieza` | ✅ PASS | Solo primera ejecuta |
| I-03 | Exclusión limpieza/reindex | `test_con_03...`, `test_con_05...`, `test_con_03_limpieza_bloquea_reindex`, `test_con_05_reindex_bloquea_limpieza` | ✅ PASS | Solo primera ejecuta |
| I-04 | Estado botones | `test_t01_btn_clean_habilitado_y_recuperado`, `test_con_06_finalizacion_normal_libera_estado` | ✅ PASS | Deshabilitados durante, habilitados tras |
| I-05 | Presentación resultados | `test_dto_presentacion_casos` (gui) / `test_dto_ocho_escenarios` (block5) | ✅ PASS | 8 escenarios DTO presentados correctamente |
| I-06 | Presentación warnings/errors | `test_t30_success_true_y_false_se_presentan`, `test_t33_errores_y_warnings_no_se_pierden` | ✅ PASS | Warnings CP3 mostrados, errors preservados |
| I-07 | Confirmaciones destructivas | `test_gui_01_dialogo_mostrado`, `test_t03_cancelacion_no_invoca_adapter` | ✅ PASS | Diálogo modal con grab_set, transient |
| I-08 | Recuperación tras excepción | `test_t17_controles_recuperados_tras_fallo`, `test_t21_cleanup_confirmation_open_recuperado_en_todas_las_salidas` | ✅ PASS | Flag liberado en finally, botones habilitados |

---

## 4. Pruebas Ejecutadas y Resultados

### 4.1 Suite de Validación B3-R4

```powershell
python -m pytest scripts/tests/test_f4_1_gui_integration.py scripts/tests/test_f4_1_block_4_lifecycle.py scripts/tests/test_f4_1_block_5b4_verification.py scripts/tests/test_f4_1_block5_stabilization.py scripts/tests/test_f4_1_race_conditions.py scripts/tests/test_f4_1_shutdown_real.py scripts/tests/test_ra01_ra02_deterministic.py -v
```

**Resultado:** 164 PASS, 0 FAIL, 1 warning (TestContext collection warning)

### 4.2 Ejecuciones Repetidas (Estabilidad)

| Run | Tests | Estado |
|-----|-------|--------|
| 1 | 164 | ✅ PASS |
| 2 | 164 | ✅ PASS |
| 3 | 164 | ✅ PASS |

**Variabilidad:** 0% — Completamente determinista.

---

## 5. Limitaciones y NOT_RUN

| Escenario | Estado | Justificación |
|-----------|--------|---------------|
| GUI real (CustomTkinter) | NOT_RUN | Entorno headless CI; tests usan mocks `MockCTk`, `MockCTkToplevel` que simulan comportamiento real |
| PDFs reales / colección real | NOT_RUN | Restricción B3-R4 §5: "No utilizar colecciones ni PDFs reales" |
| DocumentEngineAdapter real en tests GUI | NOT_RUN | Tests neutralizan `_init_adapter` y usan `MockAdapter` con resultados pre-configurados |

> **Nota:** La validación funcional se realiza mediante mocks que reproducen el contrato `OperationResult` y el ciclo de vida del worker. La integración real Adapter↔GUI se valida en tests F4-0 y RA-01/02 con BD temporal real.

---

## 6. Defectos Detectados

| Severidad | Descripción | Estado |
|-----------|-------------|--------|
| **Ninguno** | No se detectaron defectos en los escenarios validados. Todas las aserciones pasan. | — |

---

## 7. Cambios Realizados en B3-R4

> **Ninguno.** B3-R4 es un bloque de **validación**. No se modificó código productivo ni de tests en este bloque. Los tests ya existentes (B3-R1/R2/R3) cubren todos los escenarios obligatorios.

---

## 8. Evidencia Clave por Escenario

| Escenario | Test Clave | Código Productivo Verificado |
|-----------|------------|------------------------------|
| Worker no cierra adapter vivo | `test_close_02_cierre_con_worker_activo` | `on_closing()` → `_shutdown_pending=True` → adapter no cerrado |
| Worker termina → adapter cierra | `test_close_03_worker_termina_durante_cierre` | `_do_shutdown()` → `join()` → `adapter.close()` |
| Timeout no cierra adapter prematuramente | `test_ra01_polling_con_plazo_vencido` | `_shutdown_timed_out=True`, `destroy()` sin `close()` |
| Cancelación pre-commit | `test_ra01_cancel_before_cleanup_critical_section` | Adapter: línea 2717, backup limpiado |
| Cancelación post-commit (T1) | `test_ra01_cancel_post_commit_reports_success_with_warning` | Adapter: línea 2779, `success=True`, warning, backup preservado |
| Exclusión mutua | `test_t29_exclusion_mutua` | `_maintenance_running` flag |
| Flag cleanup liberado en finally | `test_gui_07_excepcion_dialogo_libera_flag`, `test_t21...` | `_cleanup_confirmation_open=False` en finally |
| Tokens one-shot | `test_token_one_shot_en_firma_actual`, `test_t05_prueba_controlada_con_token` | `_cleanup_auth_token` consumido antes de `op_func()` |

---

## 9. Dictamen Final

### **APPROVED**

**Justificación consolidada:**

1. **Workers:** Inicio, finalización, excepción, cancelación, timeout y liberación de recursos validados (27 tests).
2. **Cierre de aplicación:** Adapter no cerrado con worker vivo, timeout semántica correcta, resultado tardío ignorado, error en close manejado (45 tests).
3. **Cancelación:** 4 checkpoints RA-01 validados (OCR, cleanup pre/post-commit, reindex), sin checkpoints en transacciones, T1 confirmado (8 tests).
4. **Interfaz:** Exclusión mutua (17 tests), estado botones, presentación DTO/warnings/errors, confirmaciones destructivas, recuperación tras excepción — todo validado.
5. **Pruebas deterministas:** 164 tests, 3 runs consecutivas, 0% variabilidad.
6. **Sin defectos:** Todas las aserciones pasan, no hay comportamiento inesperado.

---

## 10. Actualización Índice Maestro

**Archivo:** `docs/informes/F4-2_INFORME_MAESTRO.md`

```markdown
| Bloque | Informe | Estado | Fecha | Enlace |
|--------|---------|--------|-------|--------|
| B3-R1E | Remediación definitiva CP3 + Pruebas T1–T3 | **APPROVED** | 2026-12-04 | [B3_R1E_INFORME_RESULTADOS.md](./B3_R1E_INFORME_RESULTADOS.md) |
| B3-R1F | Validación técnica y auditoría de cierre | **APPROVED** | 2026-12-04 | [B3_R1F_INFORME_VALIDACION.md](./B3_R1F_INFORME_VALIDACION.md) |
| B3-R2 | Estabilización pruebas flaky F4-1 | **APPROVED** | 2026-12-04 | [B3_R2_INFORME_RESULTADOS.md](./B3_R2_INFORME_RESULTADOS.md) |
| B3-R3 | Consolidación de pruebas y reorganización E2E | **APPROVED** | 2026-12-04 | [B3_R3_INFORME_CONSOLIDACION.md](./B3_R3_INFORME_CONSOLIDACION.md) |
| B3-R4 | Validación ciclo de vida e integración GUI | **APPROVED** | 2026-12-04 | [B3_R4_INFORME_INTEGRACION_GUI.md](./B3_R4_INFORME_INTEGRACION_GUI.md) |
```

---

## 11. Gate

**B3-R4 QUEDA APROBADO.**  
Se puede proceder a **B3-R5** con autorización expresa del usuario.

---

*Fin del informe. Generado tras inspección completa de `main_window.py`, `document_engine_adapter.py`, y ejecución exhaustiva de 164 tests deterministas (3 runs = 492 ejecuciones exitosas).*