---
name: testing-quality
description: Diseña y ejecuta pruebas aisladas; cubre los 10 casos críticos.
compatibility: opencode
---

# testing-quality

Reglas transversales: ver AGENTS.md.

## Framework
- `pytest` + `uv run pytest`.
- `@pytest.mark.isolated` obligatorio en todo test nuevo.
- `@pytest.mark.integration` prohibido por defecto (`addopts = -m 'not integration'`).
- Fixtures: `tmp_path` o `tests/fixtures/pdf/`. Nunca `testing/collection/` real.
- `-p no:cacheprovider` en CI y en onedir.

## Los 10 casos críticos (de QUALITY_AND_TESTING.md)
Mapeados al skill que los motiva:
| # | Caso | Skill responsable |
|---|---|---|
| 1 | Directorio DB inexistente | `document-engine` + `sqlite-data-safety` |
| 2 | Extracción fallida conserva páginas previas | `document-engine` |
| 3 | FTS5 consistente | `document-engine` |
| 4 | Cancelación cooperativa | `document-engine` |
| 5 | Backup inválido aborta | `sqlite-data-safety` |
| 6 | Restore valida | `sqlite-data-safety` |
| 7 | Secretos no aparecen en logs | `ai-provider-integration` + `sqlite-data-safety` |
| 8 | Fallback no autorizado bloqueado | `ai-provider-integration` |
| 9 | Citas apuntan a páginas reales | `document-engine` |
| 10 | Mock no finge síntesis | `ai-provider-integration` |
| 11 | UI permanece responsiva | `document-engine` (sección UI) |

## Prevención de tests innecesarios (aplica AGENTS.md §Prevención)
- Antes de crear: `pytest --collect-only -q` + revisar los 10 casos + `docs/adr/`.
- Si no mapea a caso crítico + ADR/issue → no se crea.
- Rechazar directorios de tests paralelos.
- Rechazar tests con >50 líneas de fixture o >3 mocks sin justificación.

## Skip condicional
- Tests que importen `fitz` (PyMuPDF):
  `@pytest.mark.skipif(os.getenv("TCDA_ACCEPT_AGPL") != "1")`.

## Handoff
- Al cerrar fase: `file-organizer organize-after-phase {phase} dry_run=true`.
- Si el test toca SQLite: leer `DATA_MODEL.md`. Si toca Credential Manager:
  leer `SECURITY.md`. Si toca motor: leer `DOCUMENT_ENGINE.md`.