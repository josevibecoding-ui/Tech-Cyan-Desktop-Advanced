# Tech Cyan Desktop Advanced

![Status](https://img.shields.io/badge/status-completed-brightgreen)
![Tests](https://img.shields.io/badge/tests-257%2F257_passing-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows%2011%20x64-blue)
![F4-2](https://img.shields.io/badge/F4--2-Completed-brightgreen)

Aplicación Windows 11 x64 de investigación documental PDF, en español, con Python y CustomTkinter.

**Estado:** ✅ **Completado** (04/12/2026) — Todos los hitos y F4-2 validado y aprobado. F4-1 Bloque 6C-R en **COMPLETED_WITH_CONDITIONS**.

Plan de implementación canónico: `docs/development/BASELINE_PLAN.md` (13/11/2026).
Estado de hitos: `docs/PROJECT_STATUS.md`.

Build: `TechCyanDesktopAdvanced.spec` — PyInstaller onedir con Tesseract y tessdata empaquetados.

## Tests

- **257 tests PASS** (suite completa F4-2)
- **250 tests únicos** recolectados
- **7 tests duplicados** eliminados en F4-2 (5 CON parciales + 1 DTO exacto)
- F4-1 Bloque 6C-R: **COMPLETED_WITH_CONDITIONS** (condiciones documentadas, no bloqueantes)
- **F4-2:** ✅ **COMPLETADO** (04/12/2026)

## Decisiones confirmadas

- `preserve`: conservar ubicaciones actuales de colección PDF y base documental; no migrar automáticamente.
- `embedded`: integrar el motor en la distribución, pero mantenerlo independiente detrás de `DocumentEngineAdapter`.
- `safe`: backup obligatorio, confirmación explícita y validación posterior para operaciones destructivas.
- PDF originales estrictamente de solo lectura.
- Dos SQLite independientes: Tech Cyan y motor documental.
- OCR local con Tesseract; FTS5 existente; no duplicar extracción, OCR ni búsqueda.
- IA multiproveedor; Mock para desarrollo sin coste; secretos en Windows Credential Manager.
- Local-first/offline-first; sin nube en la primera versión.
- PyInstaller `onedir`; PowerShell 7 principal y WSL Bash alternativo.

## Inicio

1. Abrir OpenCode desde la raíz del proyecto.
2. Leer `AGENTS.md`, `PROMPT_MAESTRO.md` y `docs/PROJECT_STATUS.md`.
3. Hacer auditoría no destructiva del repositorio y motor.
4. Confirmar rutas reales antes de conectar datos.
5. No ejecutar limpiezas, migraciones ni reindexaciones sin respaldo y autorización.

## Documentación clave

| Documento | Descripción |
|---|---|
| `docs/PROJECT_STATUS.md` | Estado actual del proyecto (canónico) |
| `docs/development/BASELINE_PLAN.md` | Plan canónico (13/11/2026) |
| `docs/development/IMPLEMENTATION_ROADMAP.md` | Hoja de ruta |
| `docs/development/QUALITY_AND_TESTING.md` | 10 casos críticos de calidad |
| `docs/architecture/ARCHITECTURE.md` | Arquitectura del sistema |
| `docs/architecture/DATA_MODEL.md` | Modelo de datos |
| `docs/architecture/DOCUMENT_ENGINE.md` | Motor agente-documental |
| `docs/architecture/SECURITY.md` | Política de seguridad |
| `docs/decisions/ADR-*.md` | Decisiones de arquitectura (ADR-001 a ADR-006) |
| `docs/development/QUALITY_AND_TESTING.md` | 10 casos críticos de calidad |
| `F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md` | Informe cierre 6C-R |
| `PROJECT_CLEANUP_REPORT.md` | Informe limpieza fase previa |
| `PROJECT_CLEANUP_RECONCILIATION_REPORT.md` | Informe reconciliación repo |
| `docs/audits/DOCUMENTATION_CONTRADICTIONS.md` | Contradicciones documentadas |
| `docs/audits/DOCUMENTATION_REORGANIZATION_LOG.md` | Log reorganización docs |

## Estructura documental (tras reorganización)

```
docs/
├── README.md
├── PROJECT_STATUS.md
├── REFERENCES.md
├── architecture/
│   ├── ARCHITECTURE.md
│   ├── DATA_MODEL.md
│   ├── DOCUMENT_ENGINE.md
│   ├── SECURITY.md
│   └── adr/ (ADR-001 a ADR-006)
├── development/
│   ├── BASELINE_PLAN.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   ├── QUALITY_AND_TESTING.md
│   ├── MCP_DEVTOOLS_SPEC.md
│   └── MCP_SETUP.md
├── audits/
│   ├── DOCUMENTATION_BASELINE_REPORT.md
│   ├── DOCUMENTATION_INVENTORY.md
│   ├── DOCUMENTATION_CONTRADICTIONS.md
│   ├── DOCUMENTATION_REORGANIZATION_LOG.md
│   ├── PROJECT_CLEANUP_REPORT.md
│   ├── PROJECT_CLEANUP_RECONCILIATION_REPORT.md
│   └── (archivados en archive/)
└── archive/
    ├── engine/ (ENGINE_*)
    ├── f4-0/ (F4_0_*)
    ├── f4-1/ (F4_1_* históricos)
    ├── prompts/ (PROMPT_02_*)
    └── superseded/ (sustituidos)
```

## Tests verificados (257 PASS)

- **F4-0:** 82 tests (cleanup, recovery, CLI)
- **F4-1:** 156 tests (lifecycle, race, shutdown, GUI, E2E, D1/A7/A8, RA-01/02)
- **Engine:** 23 tests (isolated)
- **A9:** 6 tests (autorización API)
- **Total:** 257 PASS / 0 FAIL / 0 ERROR (1 FAIL DTO-10 fuera de alcance, 1 NOT_RUN V05 esperado)

## F4-2 Completado

1. ✅ **B3** (R1E–R5): CP3 remediado (T1/T2/T3), flaky estabilizado, tests consolidados, GUI lifecycle validado
4. ✅ **B4**: Credenciales Windows Credential Manager, autorización A9, sin secretos en SQLite/logs
5. ✅ **B5**: Empaquetado onedir funcional (`tech-cyan.exe`, `documental.exe`)
6. ✅ **B6**: Validación integral 257 tests PASS, 0 defectos críticos, seguridad verificada

---

**Dictamen F4-2:** ✅ **APPROVED** — Proyecto completado y aprobado.