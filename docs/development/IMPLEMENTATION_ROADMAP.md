# Hoja de ruta

0. ✅ Reconocimiento no destructivo.
1. ✅ Estabilizar motor y pruebas aisladas.
2. ✅ Definir e implementar DocumentEngineAdapter.
3. ✅ Diseñar ER y migraciones SQLite Tech Cyan.
4. ✅ Servicios y jobs.
5. ✅ UI base.
6. ✅ Investigación IA y proveedores.
7. ✅ Mantenimiento seguro.
8. ✅ QA, licencias y PyInstaller onedir.
9. ✅ Auditoría y fixes técnicos (19 hallazgos resueltos).
10. ⚠️ **F4-1 Bloque 6C-R** — `COMPLETED_WITH_CONDITIONS` (03/12/2026)

Cada fase debe tener criterios de aceptación; operaciones sensibles requieren aprobación.

---

## Estado de F4-1 Bloque 6C-R

| Criterio | Estado | Condición |
|---|---|---|
| A9: Autorización API | ✅ PASS | CLI `--api-authorized`, GUI botones, Adapter `SettingsService` |
| A4: `collection_root` única | ✅ PASS | SettingsService > meta > env; migración idempotente |
| RA-01: Cancelación cooperativa | ⚠️ PARCIAL | Checkpoints OCR/reindex OK. Pendiente: sección crítica `clean_derived_data` |
| RA-02: Cierre seguro | ✅ PASS | Timeout 15s, singleton reset, adapter no cierra con worker vivo |
| TEST-COUNT | ✅ PASS | 340 PASS / 329 únicos / 31 duplicados |
| E2E Adapter+BD | ✅ PASS | 18 tests (MockProvider). Renombrar a `INTEGRACION_ADAPTER_BD` |
| D1: Contratos DTO | ✅ PASS | 12 métodos (11 contractuales + close), OperationResult plano |
| A7: Config persistente | ✅ PASS | SettingsService persiste/recupera proveedor, modelo, base_url, collection_root |
| A8: Credenciales | ✅ PASS | Keyring + fallback env + revocación. Backend Windows real no verificado |

**Dictamen:** `COMPLETED_WITH_CONDITIONS` — Condiciones documentadas, no bloqueantes para F4-2.

---

## Hitos Completados (03/12/2026)

| Hito | Descripción | Estado |
|---|---|---|
| 1 | E1: Aislamiento TCDA (27 tests) | ✅ |
| 2 | Config TCDA_* aislada | ✅ |
| 2.5 | DocumentEngineAdapter (12 métodos) | ✅ |
| 3 | SQLite Tech Cyan (ER + migraciones) | ✅ |
| 4 | Servicios/Jobs (`job_history`, `run_job`) | ✅ |
| 5 | UI base (CustomTkinter + MainWindow + jobs) | ✅ |
| 6 | IA/Proveedores (mock/api + UI Preguntar) | ✅ |
| 7 | Mantenimiento seguro (Validar, Reindexar, Limpiar) | ✅ |
| 8 | QA, licencias, PyInstaller onedir (tech-cyan.exe) | ✅ |
| 9 | Auditoría + 19 fixes (3 Must, 7 Should, 4 Nice) | ✅ |
| **6C-R** | **Reconciliación + remediación F4-1** | **⚠️ COMPLETED_WITH_CONDITIONS** |

---

## Próximos Hitos (F4-2)

| Prioridad | Hito | Descripción | Estado |
|---|---|---|---|
| 1 | Consolidar suite duplicada | `test_f4_1_integration_logic.py` → renombrar/eliminar (31 tests = gui_integration) | Pendiente |
| 2 | RA-01 checkpoints completos | Checkpoints DURANTE sección crítica `clean_derived_data` (redesign atómico) | Pendiente |
| 3 | Tests deterministas RA-01/02 | 14 tests específicos (cancelación antes/durante/después, timeout, worker error) | Pendiente |
| 3 | Renombrar E2E | `test_6c_e2e_integration.py` → `test_integration_adapter_bd.py` | Pendiente |
| 4 | A8 Backend Windows real | Verificar Windows Credential Manager real (no solo API/fallback) | Pendiente |
| 5 | F4-2 Funcionalidades nuevas | Según prioridad de negocio (no definido) | No iniciado |

---

## Condiciones Pendientes F4-1 (No Bloqueantes)

1. **RA-01 sección crítica:** `clean_derived_data` transacción sin checkpoints internos. Requiere redesign atómico para permitir cancelación segura durante limpieza.
2. **Tests deterministas:** 14 casos específicos RA-01/RA-02 no implementados como tests separados.
3. **Suite duplicada:** `test_f4_1_integration_logic.py` (31 tests = `test_f4_1_gui_integration.py`). Consolidar en F4-2.
4. **E2E naming:** Renombrar a `INTEGRACION_ADAPTER_BD` (no GUI real ni API real).
5. **A8 backend real:** Windows Credential Manager no verificado (tests usan API + fallback env).

---

## Criterios de Aceptación F4-2 (Preliminar)

- [ ] 0 tests duplicados en suite completa
- [ ] RA-01: Cancelación durante sección crítica implementada y testeada
- [ ] 14 tests deterministas RA-01/02 PASS
- [ ] E2E renombrado y documentado como `INTEGRACION_ADAPTER_BD`
- [ ] A8: Backend Windows Credential Manager verificado con test real
- [ ] 0 tests FAIL/ERROR en suite completa
- [ ] Documentación canónica actualizada (PROJECT_STATUS, README, QUALITY_AND_TESTING)

---

*Actualizado: 03/12/2026 | HEAD: 684dfd0*