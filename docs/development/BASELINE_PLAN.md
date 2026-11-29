> **Nota de nomenclatura:** la numeración interna de esta tabla (0, 1, 2, 2.5, …)
> es histórica. La numeración canónica de hitos es la de `IMPLEMENTATION_ROADMAP.md` (0–8).
> Mapeo: Fase 0→0, E1→1, E2→2, E2.5(Adapter)→2, Fase 4→3, Fase 5→4, Fase 6→5,
> Fase 7→6, Fase 8→7, Fase 9→8.

# Línea Base de Planificación - Tech Cyan Desktop Advanced

- Estado del proyecto → `BASELINE_PLAN.md` (canónico, 13/11/2026).
  `PROJECT_STATUS.md` es un resumen; `README.md` está pendiente de actualizar.

## Estado Actual (a 13/11/2026)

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
| 7. Mantenimiento seguro | ✅ **Completada** | • UI "Mantenimiento" con Validar, Reindexar, Limpiar (stub) | Fase 2.5 |
| 8. QA, licencias y PyInstaller onedir | ✅ **Completada** | • Build onedir funcional, Tesseract bundled, licencias AGPL/BSD/Apache | Fase 3 |
| 9. Auditoría y fixes técnicos | ✅ **Completada** | • 19 hallazgos resueltos (3 Must, 7 Should, 4 Nice) | Fase 3 |

## Dependencias entre fases

- **Fase 0** bloquea: Fases 1-9
- **Fase 1** (E1) bloquea: Fases 2-9
- **Fase 2** (E2) bloquea: Fases 3-9
- **Fase 2.5** (Adapter) bloquea: Fases 4-9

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

**Fecha de corte de datos:** 28/11/2026

**Metodología:** Estimaciones relativas basadas en la complejidad relativa de cada fase, sin plazos de negocio forzosos.

**Fecha de corte de datos:** 13/11/2026

**Metodología:** Estimaciones relativas basadas en la complejidad relativa de cada fase, sin plazos de negocio forzosos.
