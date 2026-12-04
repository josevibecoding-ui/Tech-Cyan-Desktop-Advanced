> **Nota de nomenclatura:** la numeración interna de esta tabla (0, 1, 2, 2.5, …)  
> es histórica. La numeración canónica de hitos es la de `IMPLEMENTATION_ROADMAP.md` (0–9).  
> Mapeo: Fase 0→0, E1→1, E2→2, E2.5(Adapter)→2, Fase 4→3, Fase 5→4, Fase 6→5,  
> Fase 7→6, Fase 7→6, Fase 8→7, Fase 9→8, **Fase 10 (6C-R)→9**.

# Línea Base de Planificación - Tech Cyan Desktop Advanced

- Estado del proyecto → `BASELINE_PLAN.md` (canónico, **03/12/2026**).  
  `PROJECT_STATUS.md` es un resumen; `README.md` actualizado.

## Estado Actual (a 03/12/2026)

| Fase | Estado | Criterios de Aceptación | Dependencias |
|------|--------|------------------------|--------------|
| 0. Reconocimiento no destructivo | ✅ **Completada** | • Auditoria estática completada • Riesgos identificados y categorizados | Ninguna |
| 1. E1: Aislamiento de configuración TCDA | ✅ **Completada** | • 27/27 tests passing • Migración DOC_* → TCDA_* completa • Observaciones de auditoría resueltas | Fase 0 |
| 2. E2: Estabilizar motor | ✅ **Completada** | • Motor estable • 27/27 tests passing • Configuración TCDA aislada | Fase 1 |
| 2.5. DocumentEngineAdapter | ✅ **Completada** | • 12 métodos contractuales implementados/verificados • Tests aislados passing | Fase 2 |
| 3. SQLite Tech Cyan | ✅ **Completada** | • ER + migraciones diseñados • Esquema job_history + migraciones | Fase 2.5 |
| 4. Servicios/Jobs | ✅ **Completada** | • Arquitectura jobs + job_history + run_job + test integración | Fase 2.5 |
| 5. UI base | ✅ **Completada** | • CustomTkinter app con MainWindow, lista docs, búsqueda, barra estado + jobs | Fase 2.5 |
| 6. IA/Proveedores | ✅ **Completada** | • Mock/api providers + UI "Preguntar" con evidencia y citas | Fase 2.5 |
| 7. Mantenimiento seguro | ✅ **Completada** | • UI "Mantenimiento" con Validar, Reindexar, Limpiar (adapter real) | Fase 2.5 |
| 8. QA, licencias y PyInstaller onedir | ✅ **Completada** | • Build onedir funcional, Tesseract bundled, licencias AGPL/BSD/Apache | Fase 3 |
| 9. Auditoría y fixes técnicos | ✅ **Completada** | • 19 hallazgos resueltos (3 Must, 7 Should, 4 Nice) | Fase 3 |
| **10. F4-1 Bloque 6C-R** | ⚠️ **COMPLETED_WITH_CONDITIONS** | • A9, A4, RA-02, TEST-COUNT, E2E(Adapter+BD), D1, A7, A8: ✅ PASS<br>• RA-01: PARCIAL (checkpoints OCR/reindex OK; sección crítica pendiente)<br>• TEST-COUNT reconciliado: 340 PASS / 329 únicos / 31 duplicados<br>• Dictamen: **COMPLETED_WITH_CONDITIONS** | Fase 9 |

## Dependencias entre fases

- **Fase 0** bloquea: Fases 1-10
- **Fase 1** (E1) bloquea: Fases 2-10
- **Fase 2** (E2) bloquea: Fases 3-10
- **Fase 2.5** (Adapter) bloquea: Fases 4-10

## Estimaciones de tiempo (relativas)

| Fase | Estimación semanal | Comentario |
|------|-------------------|------------|
| 0. Reconocimiento | 0.5 semana | Finalizada |
| 1. E1: Aislamiento TCDA | 1 semana | Completa (27/27 tests) |
| 2. E2: Estabilizar motor | 1 semana | Completa |
| 2.5. Adapter CustomTkinter | 1.5 semanas | Completa (12/12 métodos + tests) |
| 3. SQLite Tech Cyan | 1 semana | Completa (ER + migraciones) |
| 4. Servicios/Jobs | 1 semana | Completa (job_history + run_job) |
| 5. UI base | 1 semana | Completa (CustomTkinter + MainWindow) |
| 6. IA | 1 semana | Completa (mock/api + UI Preguntar) |
| 7. Mantenimiento | 0.5 semana | Completa (UI + adapter) |
| 8. QA y empaquetado | 1 semana | Completa (PyInstaller onedir + licencias) |
| 9. Auditoría y fixes | 1 semana | Completa (19 hallazgos resueltos) |
| **10. F4-1 Bloque 6C-R** | **0.5 semana** | **Completada con condiciones** |

**Fecha de corte de datos:** 03/12/2026

**Metodología:** Estimaciones relativas basadas en la complejidad relativa de cada fase, sin plazos de negocio forzosos.

---

## Estado de F4-1 Bloque 6C-R (Resumen)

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

## Próximos pasos (F4-2)

1. Consolidar suite duplicada `test_f4_1_integration_logic.py`
2. Implementar checkpoints RA-01 en sección crítica `clean_derived_data`
3. 14 tests deterministas RA-01/RA-02
4. Renombrar E2E a `INTEGRACION_ADAPTER_BD`
4. Verificar backend Windows Credential Manager real (A8)

---

*Actualizado: 03/12/2026 | HEAD: 684dfd0*