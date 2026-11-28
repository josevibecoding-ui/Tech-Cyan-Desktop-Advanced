---
name: file-organizer
description: Organiza y reubica archivos; valida .gitignore, ADRs y licencias.
compatibility: opencode
---

# file-organizer

Reglas transversales: ver AGENTS.md.

## Hitos canónicos (de IMPLEMENTATION_ROADMAP.md)
0. Reconocimiento · 1. Estabilizar motor · 2. DocumentEngineAdapter ·
3. SQLite Tech Cyan · 4. Servicios/jobs · 5. UI base · 6. IA ·
7. Mantenimiento seguro · 8. QA y empaquetado.

`organize-after-phase` valida `phase ∈ {0..8}`; si no, error.

## Precondiciones (antes de mover nada)
1. `git status --porcelain` limpio en los paths a mover (o `--allow-dirty` explícito).
2. `BASELINE_PLAN.md` / `PROJECT_STATUS.md` leídos; fase citada en el reporte.
3. `dry_run: true` por defecto en la primera ejecución de la sesión.
4. Autorización explícita (`--yes`) para archivos fuera de la tabla.
5. Si existe `TESTING_REAL_RESTRICTIONS_RELEASE.md`: abortar y pedir decisión.

## Archivos PROHIBIDOS (nunca mover, nunca borrar)
- Config/docs raíz: `AGENTS.md`, `README.md`, `PROMPT_MAESTRO.md`, `opencode.json`,
  `pyproject.toml`, `docs/PROJECT_STATUS.md`, `BASELINE_PLAN.md`,
  `IMPLEMENTATION_ROADMAP.md`, `QUALITY_AND_TESTING.md`, `docs/adr/**`, `.gitignore`.
- Código/datos: `src/**`, `vendor/**`, `documental/**`, `tests/**`, `data/**`,
  `*.sqlite*`.
- Secretos: `.env*`, `*.key`, `*.pem`, `credentials.*`, `*.token`.
- Artefactos de herramientas: `.pytest_cache/**`, `.mypy_cache/**`,
  `.ruff_cache/**`, `__pycache__/**`, `.coverage`, `htmlcov/**`, `*.egg-info/**`,
  `build/**`, `dist/**`, `.venv/**`.
- Nombres reservados Windows: `CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`,
  `None`, `null`, `.` → renombrar a `<slug>_<timestamp>.<ext>` antes de mover.

## Tabla de movimiento (solo estos)
| Archivo | Destino |
|---|---|
| `TESTING_REAL_RESTRICTIONS_RELEASE.md` | NO MOVER → reportar (viola AGENTS.md) |
| `fix_*.patch` sin aplicar | `organized_files/patches/` (con autorización) |
| `test_*.txt` | `testing/reports/` |
| `TECH_Cyan-Desktop-*.py` sin `# CLI coverage:`/`# CLI gap:` | reportar deuda, no mover |
| Archivo suelto fuera de tabla | `organized_files/` con `--yes` explícito |

## check-status (solo lectura, siempre permitido)
Reporta:
- `git status --porcelain` y archivos sueltos en raíz.
- `.gitignore` vs lista canónica (`.pytest_cache/`, `__pycache__/`, `*.egg-info/`,
  `build/`, `dist/`, `.venv/`, `.coverage`, `htmlcov/`).
- ADRs 001–009: frontmatter `Estado: aceptada|propuesta|rechazada`, sin `HEADER`/`TODO`.
- Licencias PyMuPDF (ADR-006): `LICENSES/AGPL-3.0.txt`, `THIRD_PARTY_LICENSES.md`,
  `SOURCE_OFFER.txt` presentes/ausentes.
- Deuda de scripts: `TECH_Cyan-Desktop-*.py`, `scripts/*.py`, `fix_*.patch` sin
  anotación CLI.
- Conteo de archivos en `organized_files/`.

## Salida
- Escribe bloque `## Organización <timestamp>` en `PROJECT_STATUS.md` con:
  archivos movidos, renombrados, omitidos, deuda detectada, `next: testing-quality`.
- Reporte en español. Solo movimientos reales, no "sugeridos".

## Handoff
Al terminar: `testing-quality` para validar que no se rompió nada.