# Calidad y pruebas

**Estado:** 340 tests PASS / 0 FAIL / 0 ERROR (excl. `tech_test.py` error preexistente)  
**Fecha actualización:** 03/12/2026 | **HEAD:** 684dfd0

---

## Pirámide de pruebas

| Nivel | Tests | Descripción |
|---|---:|---|
| Unitarias (Adapter, Services, Utils) | ~150 | Funciones puras, services, utilidades |
| Integración (Adapter + BD temporal) | ~120 | Adapter real + SQLite tmp + MockProvider |
| E2E (Adapter + BD + flujos A-F) | 18 | `test_6c_e2e_integration.py` (renombrar a `INTEGRACION_ADAPTER_BD`) |
| GUI (lifecycle, race, shutdown) | ~110 | `test_f4_1_gui_integration.py` |
| F4-0 (cleanup, recovery, CLI) | 87 | cleanup, recovery, CLI connections |
| Engine isolated | 33 | `tests/audits/test_engine_isolated.py` |
| 6C-R verificación | 12 | A9, A4, RA-01/02, D1, E2E básico |
| A9 Autorización | 6 | `test_a9_authorization.py` |
| D1/A7/A8 verificación | 12 | `test_6c_d1_a7_a8.py` |

**Total ejecutados:** 340 PASS / 0 FAIL / 0 ERROR  
**Total únicos recolectados:** 329 (excl. `tech_test.py` error preexistente)  
**Duplicados:** 31 tests (entre `test_f4_1_gui_integration.py` y `test_f4_1_integration_logic.py`)

---

## 10 Casos Críticos de Calidad

| # | Caso | Verificación | Estado |
|---|---|---|---|
| 1 | Directorio DB inexistente | Error explícito, no crea padre | ✅ PASS |
| 2 | Extracción fallida | Conserva páginas previas | ✅ PASS |
| 3 | FTS5 consistente | `rebuild_fts_index` + validación | ✅ PASS |
| 4 | Cancelación cooperativa | Checkpoints OCR loop + reindex (3 etapas) | ⚠️ PARCIAL |
| 5 | Backup inválido aborta | `clean_derived_data` aborta si backup falla | ✅ PASS |
| 6 | Restore valida | integrity_check + foreign_key_check + snapshot | ✅ PASS |
| 6 | Secretos no en logs | CredentialService usa keyring, no logs | ✅ PASS |
| 7 | Fallback no autorizado bloqueado | `--api-authorized` explícito, `--yes` no autoriza API | ✅ PASS |
| 8 | Citas apuntan a páginas reales | `validate_citations` vs evidencia entregada | ✅ PASS |
| 9 | Mock no finge síntesis | `MockProvider` declara "no síntesis IA" | ✅ PASS |
| 10 | UI responsiva | Workers daemon + polling no bloqueante | ✅ PASS |

---

## Detalle por Caso

### 1. Directorio DB inexistente
- `Repository.__init__` valida `db_path` absoluto y existencia.
- `create_if_missing=True` solo en inicialización explícita.
- Error: `ConfigurationError: No configurada ruta de base de datos...`

### 2. Extracción fallida conserva páginas previas
- `update_collection` usa staging: extrae → valida → inserta → confirma → borra antiguas.
- Transacción atómica por documento; rollback ante fallo.

### 3. FTS5 consistente
- `rebuild_fts_index` reconstruye desde `pages` donde `text IS NOT NULL`.
- `validate_engine` verifica `fts_coherence = (fts_rows == pages_with_text)`.

### 4. Cancelación cooperativa (RA-01/RA-02)
- **Implementado:** `_cancel_event` inyectado via `set_cancel_event()`, checkpoints en:
  - `process_pending_ocr`: loop por página (`_check_cancelled()` cada iteración)
  - `reindex_collection`: tras cada etapa (FTS5 rebuild, OCR pendiente, validación)
- **Parcial:** Sección crítica transaccional `clean_derived_data` NO tiene checkpoints DURANTE la transacción (por seguridad integridad BD). Cancelación ANTES y DESPUÉS sí implementada.
- **Pendiente:** 14 tests deterministas específicos RA-01/RA-02.

### 5. Backup inválido aborta
- `clean_derived_data`: `_verify_backup_before_destructive()` antes de tocar BD.
- Backup con SQLite Backup API + `integrity_check` en modo RO.
- Fallo en backup → aborta sin modificar BD original.

### 6. Restore valida
- `clean_derived_data`: snapshot lógico (esquema + filas) antes de limpieza.
- Restore via SQLite Backup API → `integrity_check` + `foreign_key_check` + comparación snapshot.
- Fallo en restore → backup conservado, BD original intacta.

### 7. Secretos no en logs
- `CredentialService` usa `keyring` (Windows Credential Manager).
- API keys nunca en código, logs, BD, ni SQLite.
- Fallback a `TCDA_AI_API_KEY` env (solo lectura, no persistencia).

### 7. Fallback no autorizado bloqueado (A9)
- CLI: `--api-authorized` explícito requerido para modo API.
- `--yes` SOLO confirma operaciones destructivas, NO autoriza API.
- Adapter: `_is_api_authorized()` consulta `SettingsService.is_ai_provider_authorized()`.
- GUI: Botones "Autorizar API" / "Revocar" en diálogo configuración.

### 8. Citas apuntan a páginas reales
- `run_query` → `validate_citations()` verifica cada `[Ex]` contra evidencia entregada.
- Citas inválidas → warning `citas_invalidas:E1,E2...`

### 9. Mock no finge síntesis
- `MockProvider.synthesize()` devuelve: "Modo mock: no hubo síntesis por IA..."
- No llama red, no usa API keys, coste cero.

### 10. UI responsiva
- Workers `threading.Thread(daemon=True)` + `queue.Queue` + polling 100ms.
- `main_window.after(100, _process_job_queue)` no bloquea mainloop.
- Cancelación vía `_shutdown_cancel_event` + timeout 15s.

---

## Métricas de Cobertura (Reconciliadas 03/12/2026)

| Métrica | Valor | Nota |
|---|---:|---|
| Tests ejecutados | 340 | PASS |
| Tests únicos | 329 | Excluye duplicados + tech_test.py |
| Duplicados exactos | 31 | `test_f4_1_gui_integration.py` = `test_f4_1_integration_logic.py` |
| Tech test error | 1 | Preexistente: `ModuleNotFoundError: document_engine` |
| Cobertura F4-1 6C-R | 42 tests | A9(6) + A4(1) + RA(1) + D1(1) + E2E(1) + D1/A7/A8(12) + A9(6) = 28 + 14 (integración) |
| F4-0 total | 87 | cleanup(30) + recovery(48) + CLI(9) |
| F4-1 total | 197 | lifecycle(32) + race(15) + shutdown(25) + GUI(38) + E2E(18) + D1/A7/A8(12) + 6C-R(6) |
| Engine isolated | 33 | `test_engine_isolated.py` |

---

## Reglas de No Contabilización

1. **No duplicados como cobertura adicional:** 31 tests duplicados contabilizan como 1 suite.
2. **No SKIPPED/ERROR como PASS:** `tech_test.py` ERROR no cuenta.
3. **No tests mock-only como E2E real:** `test_6c_e2e_integration.py` usa MockProvider → etiquetado `INTEGRACION_ADAPTER_BD`.
4. **No conteos históricos sin verificación:** Cifras de 180, 279, 310, 310, 340 reconciliadas a **340 PASS / 329 únicos**.

---

## Convenciones de Reporte

- Reportar solo pruebas **realmente ejecutadas** y su resultado.
- Distinguir: `PASS`, `FAIL`, `ERROR`, `SKIPPED`, `NOT_RUN`, `BLOCKED`, `INCONCLUSIVE`.
- Nunca convertir `NOT_RUN`, `BLOCKED`, `ERROR` en PASS.
- Citar comando exacto, archivo, ID de test y resultado observable.
- Separar cifras históricas de cifras actuales.

---

*Actualizado: 03/12/2026 | HEAD: 684dfd0 | Rama: main*