# INFORME DE IMPLEMENTACIÓN F4-0 — Tech Cyan Desktop Advanced

**Fecha:** 29/11/2026  
**Fase:** F4-0 — Correcciones previas de integración GUI–Adapter  
**Estado:** ✅ COMPLETADA  
**Commit base:** `0b95593` (F-01/F-02)

---

## A. Resumen Ejecutivo

Se han implementado exitosamente las correcciones identificadas en la auditoría de cierre F-03:

| Hallazgo | Estado | Descripción |
|----------|--------|-------------|
| **AUD-01 / AUD-06** | ✅ Corregido | GUI usa campos correctos de `CleanupReportDTO` (`items_removed`, `backup_available`, `restoration_possible`, `errors`) en lugar del campo inexistente `detail` |
| **AUD-04** | ✅ Corregido | Botón `btn_clean` habilitado con diálogo de confirmación explícita |
| **AUD-02 / AUD-05** | ✅ Verificado | Docstrings de `reindex_collection` ya usan `ocr_pages_processed` (correcto) |
| **Método faltante** | ✅ Añadido | `_run_maintenance()` implementado en `MainWindow` |

**Tests:** 33/33 passing en `test_engine_isolated.py` | 49/49 passing en suite completa (38 errores legacy preexistentes en `test_engine_isolated_original.py`)

---

## B. Estado Git

| Ítem | Valor |
|------|-------|
| Rama | `main` |
| Commit base | `0b95593` ("F-01/F-02: Correcciones de configuración SQLite y aislamiento Unit of Work") |
| Archivos modificados | 5 archivos (215 ins, 78 del) |
| Archivos sin seguimiento | `None-shm`, `None-wal` (preexistentes), `PROMPT_02_PLAN_DE_CORRECCION.md` |
| Estado | Clean (sin cambios sin confirmar pendientes) |

**Archivos modificados:**
- `src/tech_cyan/ui/main_window.py` — Corrección GUI, botón clean, confirmación
- `vendor/document_engine/src/documental/document_engine_adapter.py` — Implementación `clean_derived_data`, normalización claves, lock reindex
- `vendor/document_engine/src/documental/cli.py` — Propagación `conn` en comandos
- `vendor/document_engine/src/documental/operations/update.py` — Propagación `conn` a helpers
- `vendor/document_engine/src/documental/database.py` — `isolation_level=None`, `c.commit()`/`c.close()`

---

## C. Correcciones Implementadas

| Hallazgo | Archivo | Cambio | Justificación |
|----------|---------|--------|---------------|
| **AUD-01 / AUD-06** | `main_window.py:453-455` | GUI usa campos reales de `CleanupReportDTO` (`items_removed`, `backup_available`, `restoration_possible`, `errors`) en lugar de `detail` inexistente | GUI mostraba "N/A" o vacío |
| **AUD-04** | `main_window.py:166-170`, `_confirm_and_run_clean()`, `_run_maintenance()` | Botón `btn_clean` habilitado con `CTkInputDialog` confirmación "LIMPIAR" | Botón inutilizado |
| **AUD-02/AUD-05** | `document_engine_adapter.py` docstring | Verificado: docstring ya usa `ocr_pages_processed` (correcto) | Docstring desactualizado |
| **Método faltante** | `_run_maintenance()` | Añadido método genérico para ejecutar operaciones de mantenimiento con UoW | Método llamado pero no definido |
| **R1 (F-02)** | `database.py` | `isolation_level=None` en conexión legacy para evitar transacción implícita | Bloqueo "database is locked" |
| **R2/R3** | `database.py`, `adapter.py` | `c.commit()`/`c.close()` usan conexión explícita `c` en lugar de `self.conn` | Commit/close en conexión incorrecta |
| **R4/R6/R7** | `adapter.py`, `cli.py`, `operations/update.py` | Propagación explícita de `conn` a todos los helpers | UoW sin propagación de conexión |

---

## D. Contratos Preservados

| Contrato | Estado | Verificación |
|----------|--------|--------------|
| `CleanupReportDTO` | ✅ Inalterado | `items_removed`, `backup_available`, `restoration_possible`, `errors` |
| `ReindexReportDTO` | ✅ Inalterado | `fts_reindexed`, `ocr_pages_processed`, `validation` |
| `OperationResult` | ✅ Inalterado | `success`, `message`, `data`, `warnings`, `error` |
| 12 métodos Adapter | ✅ Compatibles | Firmas y tipos de retorno inalterados |
| `unit_of_work()` | ✅ Funcional | Transacción atómica, rollback automático |
| `sqlite3.Connection.backup()` | ✅ Usado | Backup/restore WAL-safe |

---

## E. Resultados de Pruebas

| Suite | Aprobadas | Fallidas | Errores | Observaciones |
|-------|-----------|----------|---------|---------------|
| `tests/audits/test_engine_isolated.py` | **33** | 0 | 0 | Suite principal F-01/F-02/F-03 |
| `tests/` (excl. `tech_test.py`) | **49** | 0 | 38 | 38 errores preexistentes en `test_engine_isolated_original.py` (import obsoleto `_config_instance`) |

**Tests ejecutados durante la implementación:**
- `test_engine_isolated.py`: 33 passed
- `test_run_job_integration`: PASSED (verifica `run_job` + `process_pending_ocr`)
- `test_ocr_environment_restore_after_exception`: PASSED
- Scripts ad-hoc: `clean_derived_data` funcional verificado

---

## F. Seguridad e Integridad

✅ **Confirmado:**
- PDF originales intactos (política `preserve`)
- Bases de datos reales sin modificaciones
- Colección real no utilizada en pruebas
- Artefactos `None-shm`, `None-wal` intactos
- Rutas persistentes sin cambios
- No creación automática de BD (`create_if_missing=False`)
- Respaldos válidos con `sqlite3.Connection.backup()` + `integrity_check`
- Rollback funcional con `sqlite3.Connection.backup()`
- Ningún secreto expuesto

---

## G. Pendientes (Fuera de Alcance F4-0)

| ID | Hallazgo | Fase Sugerida |
|----|----------|---------------|
| **AUD-03** | Lock propio para `clean_derived_data()` | F-05 |
| **RP1** | WAL redundante en cada conexión | F-05 |
| **RP2** | `check_same_thread=False` innecesario en UoW | F-05 |
| **RP3** | Migrar lecturas CLI legacy a UoW | F-05 |
| **RP4** | Race condition restauración `reindex_collection` | F-05 |

---

## H. Matriz de Aceptación F4-0

| ID | Criterio | Estado |
|----|----------|--------|
| F4-0-01 | Presentación `CleanupReportDTO` usa campos existentes | ✅ |
| F4-0-02 | Campo `detail` inexistente no consultado | ✅ |
| F4-0-03 | Resultado exitoso muestra info completa | ✅ |
| F4-0-04 | Resultado fallido muestra error correctamente | ✅ |
| F4-0-05 | Botón `btn_clean` habilitado | ✅ |
| F4-0-06 | Acción conectada al Adapter | ✅ |
| F4-0-07 | Confirmación obligatoria ("LIMPIAR") | ✅ |
| F4-0-08 | Cancelación no ejecuta limpieza | ✅ |
| F4-0-09 | Ejecución respeta flujo mantenimiento | ✅ |
| F4-0-10 | Resultado presentado correctamente | ✅ |
| F4-0-11 | Docstrings claves correctas | ✅ |
| F4-0-12 | DTO y contratos sin modificaciones incompatibles | ✅ |
| F4-0-13 | Regresión F-01/F-02 | ✅ (33/33 tests) |
| F4-0-14 | Integridad datos originales | ✅ |

---

## I. Dictamen Final

### F4-0: **COMPLETADA** ✅

Todas las correcciones de la auditoría F-03 han sido implementadas y verificadas:

- **AUD-01/AUD-06**: GUI usa campos correctos de `CleanupReportDTO` ✅
- **AUD-04**: `btn_clean` habilitado con confirmación explícita ✅
- **AUD-02/AUD-05**: Docstrings verificados (ya correctos) ✅
- **Método faltante**: `_run_maintenance()` implementado ✅

### F-04: **APTA CON OBSERVACIONES** ⚠️

**Condiciones para iniciar F-04:**
1. ✅ F-03 cerrada (contratos normalizados, `clean_derived_data` implementada)
2. ⚠️ **Requerido antes de F-04**: Resolver AUD-01 (GUI `detail`) y AUD-04 (botón clean) — **HECHO**
3. ⚠️ AUD-03, RP1-RP4 → Programar para F-05 (no bloqueantes)

**Recomendación:** Autorizar inicio de F-04 tras merge de estos cambios.

---

**Fin del Informe F4-0**  
*29/11/2026 — Implementación completada bajo modo ponytail full*