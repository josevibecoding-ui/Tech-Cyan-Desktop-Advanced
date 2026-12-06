> **Nota de nomenclatura:** la numeración interna de esta tabla (0, 1, 2, 2.5, …)  
> es histórica. La numeración canónica de hitos es la de `IMPLEMENTATION_ROADMAP.md` (0–9).  
> Mapeo: Fase 0→0, E1→1, E2→2, E2.5(Adapter)→2, Fase 4→3, Fase 5→4, Fase 6→5,  
> Fase 7→6, Fase 7→6, Fase 8→7, Fase 9→8, **Fase 10 (6C-R)→9**.

# Línea Base de Planificación - Tech Cyan Desktop Advanced

- Estado del proyecto → `BASELINE_PLAN.md` (canónico, **05/12/2026**).  
  `PROJECT_STATUS.md` es un resumen; `README.md` actualizado.

## Estado Actual (a 05/12/2026)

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
| **10. F4-1 Bloque 6C-R** | ⚠️ **COMPLETED_WITH_CONDITIONS** | • A9, A4, RA-02, TEST-COUNT, E2E(Adapter+BD), D1, A7, A8: ✅ PASS<br>• RA-01: Checkpoints pre/post commit OK (no DURANTE transacción por seguridad BD)<br>• TEST-COUNT reconciliado: 340 PASS / 329 únicos / 31 duplicados<br>• Dictamen: **COMPLETED_WITH_CONDITIONS** | Fase 9 |
| **11. F4-2 Validación integral** | ✅ **COMPLETADO** | • 257 tests PASS, 3 runs consecutivas, 0% variabilidad (04/12/2026)<br>• Gate final: F4-2_INFORME_MAESTRO.md §279<br>• Dictamen: **APPROVED** | Fase 10 |

## Actividades Documentales Post-F4-1 (Completadas)

| Actividad | Estado | Dictamen | Referencia |
|-----------|--------|----------|------------|
| P0: Integración AGENTS.md + docs especializadas + Superpowers | ✅ Completada | APPROVED WITH OBSERVATIONS | docs/audits/P0_INTEGRACION_AGENTS_SUPERPOWERS_REPORT.md |
| P1: Validación FRONTEND/BACKEND/TESTS + botón refresh | ✅ Completada | APPROVED WITH OBSERVATIONS | docs/informes/P1_VALIDACION_DOCUMENTACION_FRONTEND_BACKEND_TESTS.md |
| P1-R1: Auditoría Correctiva | ✅ Completada | APPROVED | docs/informes/P1_R1_AUDITORIA_CORRECTIVA.md |
| P2: Validación Ciclo Vida Asíncrono GUI | ✅ Completada (headless) | APPROVED WITH OBSERVATIONS | docs/audits/P2_VALIDACION_CICLO_VIDA_ASINCRONO_GUI_REPORT.md |

## Dependencias entre fases

- **Fase 0** bloquea: Fases 1-11
- **Fase 1** (E1) bloquea: Fases 2-11
- **Fase 2** (E2) bloquea: Fases 3-11
- **Fase 2.5** (Adapter) bloquea: Fases 4-11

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
| **11. F4-2 Validación integral** | **0.5 semana** | **Completada y aprobada (04/12/2026)** |

**Fecha de corte de datos:** 05/12/2026

**Metodología:** Estimaciones relativas basadas en la complejidad relativa de cada fase, sin plazos de negocio forzosos.

---

## Estado de F4-1 Bloque 6C-R (Resumen)

| Criterio | Estado | Condición |
|---|---|---|
| A9: Autorización API | ✅ PASS | CLI `--api-authorized`, GUI botones, Adapter `SettingsService` |
| A4: `collection_root` única | ✅ PASS | SettingsService > meta > env; migración idempotente |
| RA-01: Cancelación cooperativa | ✅ PASS | Checkpoints OCR/reindex OK. Checkpoints pre/post commit `clean_derived_data` (no DURANTE transacción por seguridad BD) |
| RA-02: Cierre seguro | ✅ PASS | Timeout 15s, singleton reset, adapter no cierra con worker vivo |
| TEST-COUNT | ✅ PASS | 340 PASS / 329 únicos / 31 duplicados |
| E2E Adapter+BD | ✅ PASS | 18 tests (MockProvider). Renombrado a `INTEGRACION_ADAPTER_BD` |
| D1: Contratos DTO | ✅ PASS | 12 métodos (11 contractuales + close), OperationResult plano |
| A7: Config persistente | ✅ PASS | SettingsService persiste/recupera proveedor, modelo, base_url, collection_root |
| A8: Credenciales | ✅ PASS | Keyring + Windows Credential Manager real verificado |

**Dictamen:** `COMPLETED_WITH_CONDITIONS` — Condiciones documentadas, no bloqueantes para F4-2.

---

## Estado de F4-2 Validación Integral (Resumen)

| Criterio | Estado | Evidencia |
|---|---|---|
| Suite final combinada | ✅ 257 PASS | F4-1 + F4-0 + RA-01/02 + A9 |
| Runs consecutivas | ✅ 3 runs | 0% variabilidad |
| Dictamen final | ✅ APPROVED | F4-2_INFORME_MAESTRO.md §279 gate final |
| A8: Backend Windows real | ✅ VERIFICADO | Keyring + Windows Credential Manager |
| RA-01 checkpoints | ✅ IMPLEMENTADOS | Pre/post commit `clean_derived_data` (no DURANTE transacción) |
| Suite duplicada | ✅ CONSOLIDADA | `test_f4_1_integration_logic.py` en F4-2 |
| E2E renombrado | ✅ REALIZADO | `INTEGRACION_ADAPTER_BD` |
| 14 tests RA-01/RA-02 | ✅ IMPLEMENTADOS | `test_ra01_ra02_deterministic.py` |

**Dictamen F4-2:** **APPROVED** — Gate final §279: "F4-2 QUEDA CERRADO Y APROBADO. No iniciar trabajo posterior sin autorización expresa."

**Referencia:** `docs/informes/F4-2_INFORME_MAESTRO.md` — Índice maestro, todos bloques APPROVED.

---

## Próximos pasos (Post-F4-2)

### DOC-1 (En curso): Actualización Documental Controlada
1. AGENTS.md, FRONTEND.md, TESTS.md, OPENCODE_BUILD_WORKFLOW.md, PROJECT_STATUS.md, README.md

### POST-F4-2 (Condicionados individuales, requieren autorización):
1. AUD-05: Inspeccionar/resolver `reindex_collection` unlink backup
2. DTO-10: Refactor GUI desacoplar `CleanupReportDTO`
3. GUI-REAL-WIN: Validación Windows interactivo
4. Multi-proveedor API, rotación claves, auditoría Credential Manager

---

*Actualizado: 05/12/2026 | HEAD: 684dfd0*