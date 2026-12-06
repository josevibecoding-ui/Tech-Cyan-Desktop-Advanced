# AGENTS.md — Tech Cyan Desktop Advanced

Idioma: español. Entorno: Windows 11 x64, PowerShell 7 (WSL alternativo).
Sin rutas absolutas de equipo. Reportes y commits en español.

## Decisiones confirmadas (no re-preguntar; detalle en docs/adr/)
`preserve` · `embedded` · `safe` · PDF originales solo lectura · dos SQLite separadas ·
sin nube/sync · sin embeddings.

## Flujo de trabajo
1. Inspecciona (estructura, git, dependencias, tests) antes de editar.
2. Distingue existente / propuesto / pendiente.
3. Cambios pequeños, reversibles, probados; plan primero en tareas amplias.
4. Autorización para: migraciones, borrados, cambios arquitectónicos, operaciones sensibles.
5. Reporta solo pruebas realmente ejecutadas y su resultado.

## Fronteras
- UI → servicios → `DocumentEngineAdapter` → motor. Nunca SQL, HTTP ni CLI desde UI.
- Secretos solo en Windows Credential Manager. A IA: solo evidencia limitada y autorizada,
  nunca documentos completos. Sin fallback silencioso.
- Destructivo: backup verificable → confirmación → staging → validación.
  Si el backup falla, abortar.
- Tests solo con `tmp_path` y PDFs sintéticos; nunca contra colección real.

## Entorno PowerShell 7 (Windows 11 x64)
- Shell primario: PowerShell 7 (`pwsh`). WSL Bash solo como alternativa explícita.
- Rutas relativas al repo; nunca `C:\Users\<nombre>\...` en scripts, docs ni commits.
- Comandos en formato PowerShell: `Get-ChildItem`, `Select-String`, `Copy-Item`,
  `Move-Item`, `Get-Content`. No mezclar sintaxis Bash (`ls -la`, `grep`, `sed`, `awk`)
  salvo en bloque marcado explícitamente como `bash` para WSL.
- Nombres reservados Windows: `CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`,
  `None`, `null`, `.` — renombrar antes de crear/mover; nunca commitear.
- Rutas > 260 chars: preferir `\\?\` o acortar; documentar en el reporte.
- Encoding: UTF-8 sin BOM por defecto. CRLF solo si el archivo ya lo usa.

## Optimización de recursos (contexto, tokens, tiempo)
- Leer solo archivos/rangos relevantes a la tarea. No cargar el repo entero.
- Cargar skills bajo demanda; máximo 2 skills por tarea.
- Tests focalizados (`pytest -k`, `-m isolated`) antes de la suite completa.
- Medir antes de optimizar. No añadir dependencias ni abstracciones prematuras.
- Cachear resultados de reconocimiento (`git status`, `pytest --collect-only`)
  durante la sesión; no repetirlos sin motivo.
- Context7/GitHub MCP solo cuando haga falta; no habilitar MCP propio hasta probarlo.

## Evitar redundancias
- No repetir en el chat lo que ya está en `AGENTS.md`, `README.md` o ADRs:
  referenciar con ruta y sección.
- No duplicar boilerplate entre skills. Cada skill define su contrato específico;
  el flujo común vive aquí, una sola vez.
- No reescribir archivos completos si un parche quirúrgico basta.
- Un solo documento canónico por tema:
  - Estado del proyecto → `BASELINE_PLAN.md` (canónico, 13/11/2026).
  `PROJECT_STATUS.md` es resumen; `README.md` pendiente de actualizar.
  - Hitos → `IMPLEMENTATION_ROADMAP.md`.
  - Testing → `QUALITY_AND_TESTING.md`.
  - ADRs → `docs/adr/`.
  - MCP → `MCP_DEVTOOLS_SPEC.md` + `MCP_SETUP.md`.
- Si dos fuentes se contradicen, **detenerse y pedir decisión**; no elegir en silencio.

## Evitar alucinaciones
- Distinguir siempre: **existente** (verificado en repo), **propuesto** (en docs
  pero no implementado), **pendiente** (acordado, sin código).
- No afirmar que un archivo, función o test existe sin verificarlo
  (`Test-Path`, `Select-String`, `git ls-files`, `pytest --collect-only`).
- No inventar rutas, comandos CLI, tablas SQLite ni contratos. Si no se conoce
  la firma real, usar `python -m pydoc`, `help()` o `inspect.signature`.
- No presentar propuestas como código existente. Etiquetar borradores como
  `> BORRADOR — no implementado`.
- Reportar incertidumbre explícitamente: "no verificado", "pendiente de confirmar".
- Si una tarea requiere datos que no están en el contexto, pedirlos; no rellenar
  con suposiciones plausibles.

## Prevención de artefactos innecesarios

### Scripts
- **No crear `TECH_Cyan-Desktop-*.py` ni `scripts/*.py` si el CLI del motor
  (`status`, `scan`, `update`, `search`, `ask`, `show`, `rebuild-index`, `ocr`,
  `validate`) ya cubre la operación.** Preferir CLI o adapter Python.
- Si el CLI no cubre el caso, el script nuevo debe:
  1. Llevar en la primera línea `# CLI gap: <descripción>` (o `# CLI coverage: <cmd>`).
  2. Ser temporal: vivir en `organized_files/scripts/` con fecha, no en raíz.
  3. Estar referenciado en un ADR o en `PROJECT_STATUS.md`.
- Prohibido crear `fix_*.patch` sin ADR que lo motive.
- Antes de crear, revisar `organized_files/` y `docs/adr/` para detectar duplicados.
- Los scripts existentes que violen esta regla se reportan como deuda en
  `file-organizer check-status`, no se borran sin autorización.

### Herramientas de test temporales (`scripts/tests/temp/`)
- **Todo script/asset temporal de test** (debug, fix, analyze, check, structure_output) **debe vivir en `scripts/tests/temp/`** en su subdirectorio correspondiente:
  - `scripts/tests/temp/analyze/` — scripts de análisis (`analyze_structure*.py`, extractores, etc.)
  - `scripts/tests/temp/debug/` — scripts de depuración (`debug_*.py`, mocks, etc.)
  - `scripts/tests/temp/fixes/` — scripts de corrección/parches (`fix_*.py`, `.patch`)
  - `scripts/tests/temp/debug/` — scripts de verificación (`check_*.py`)
  - `scripts/tests/temp/structure_output/` — salidas de diagnóstico (`structure_output*.txt`)
- **No dejar** scripts/archivos sueltos en la raíz del proyecto ni en `scripts/`.
- Al terminar la depuración, **mover a `.bak` o eliminar**; no commitear basura.
- Ejecutar `pytest` desde raíz; los tests en `scripts/tests/temp/*` se ignoran si renombran a `.bak`.

### Documentación de auditoría (`docs/audits/`)
- **Todo informe de auditoría, reporte de validación, evidencia, matriz o log** **debe guardarse en `docs/audits/`**, nunca en la raíz del proyecto.
- Archivos típicos: `*_AUDIT_REPORT.md`, `*_AUDIT_REPORT.md`, `*_REPORT.md`, `*_EVIDENCE.md`, `*_MATRIX.csv`, `*_INVENTORY.md`, `*_LOG.md`, `*_RECONCILIATION_REPORT.md`, `*_RECONCILIATION_REPORT.md`, `*_VERIFICATION_REPORT.md`, `*_CORRECTIONS.md`, `*_EVIDENCE.md`, `archive_integrity_audit.csv`, `B3_R1A_DESIGN_CORREGIDO.csv`, etc.
- **No guardar** reportes de auditoría en la raíz del proyecto (`B3_*.md`, `*_REPORT.md`, `*_MATRIX.csv` en raíz = violación).
- Los informes JUnit XML (`test_results.xml`) se guardan en raíz solo si se generan con `pytest --junitxml=test_results.xml` (única excepción).

### Tests
- **No crear un test si ya existe cobertura equivalente** en `tests/` o en los
  10 casos críticos de `QUALITY_AND_TESTING.md`.
- Todo test nuevo debe mapear a un caso crítico, a un ADR o a un issue.
  Si no mapea a nada, no se crea.
- Todo test nuevo lleva `@pytest.mark.isolated`. Tests sin marker o con
  `@pytest.mark.integration` requieren autorización explícita.
- Prohibido crear directorios de tests paralelos (`tests/audits/`, `tests2/`).
  Los tests viven en `tests/` (o `tests/fixtures/pdf/` para PDFs sintéticos).
- Si un test requiere >50 líneas de fixture o >3 mocks, es señal de mal diseño:
  rediseñar antes de escribir el test.

## Instrucciones que deben mantenerse (no eliminar al editar este archivo)
- Las cinco decisiones confirmadas.
- Las cuatro fronteras.
- El flujo de trabajo de 5 pasos.
- La regla "no re-preguntar decisiones confirmadas".
- La regla "reporta solo pruebas realmente ejecutadas".
- El idioma español y el entorno Windows 11 x64 + PowerShell 7.
- Las secciones `## Prevención de artefactos innecesarios` y `## Evitar alucinaciones`.

## Detalles bajo demanda (no cargar por defecto)
- Arquitectura: `ARCHITECTURE.md` · Motor: `DOCUMENT_ENGINE.md` · Datos: `DATA_MODEL.md` ·
  Remediación: `ENGINE_REMEDIATION_PLAN.md` · Seguridad: `SECURITY.md`.
- Estado y planificación: `BASELINE_PLAN.md`, `PROJECT_STATUS.md`,
  `IMPLEMENTATION_ROADMAP.md`, `QUALITY_AND_TESTING.md`.
- ADRs: `docs/decisions/ADR-001-*` … `ADR-006-*`.
- MCP: `MCP_DEVTOOLS_SPEC.md`, `MCP_SETUP.md`, `REFERENCES.md`.

## Skills (cargar solo los de la tarea; máximo 2 por tarea)

Las skills de proyecto (file-organizer, testing-quality, document-engine, sqlite-data-safety, packaging-windows, ai-provider-integration, external-tools, mcp-devtools, planning-with-files) se invocan via `skill` tool desde `.opencode/skills/`. Cada una define su contrato específico: cuándo cargarla y qué ámbito cubre.

Las skills de Superpowers (brainstorming, writing-plans, test-driven-development, systematic-debugging, verification-before-completion, code-review, using-superpowers, find-skills) se invocan via plugin MCP/OpenCode.

**Máximo 2 skills TOTALES por tarea** (proyecto + Superpowers combinadas).

Skill exploratorio (no cargar en V1): `mcp-devtools` — ver `MCP_DEVTOOLS_SPEC.md`.
Camino operativo de diagnóstico: skill `document-engine`, sección "Comandos allowlisted".

## Documentación especializada

Antes de editar código, leer los contratos aplicables:

- `FRONTEND.md` — interfaz CustomTkinter, navegación, widgets, accesibilidad, concurrencia visual y compatibilidad Windows. Obligatorio al trabajar en la UI.
- `BACKEND.md` — lógica de negocio, servicios, contratos, persistencia e integraciones. Obligatorio al trabajar en servicios, repositorios o el adapter.
- `TESTS.md` — estrategia, aislamiento, pruebas y evidencia. Obligatorio al diseñar, modificar o ejecutar pruebas.

Cuando una tarea abarque varias capas, leer la documentación combinada correspondiente.

Jerarquía: `AGENTS.md` prevalece sobre los documentos especializados. Si dos instrucciones parecen contradecirse, **detenerse y pedir decisión**; no elegir en silencio.

No duplicar en `AGENTS.md` las reglas ya definidas en los contratos especializados. Cada documento define su ámbito específico; el flujo común vive aquí, una sola vez.

No asumir que una instrucción documental equivale a funcionalidad implementada. El código existente es evidencia del comportamiento actual, no autorización automática para cambiar el diseño documentado.

## Integración de Superpowers

Utilizar el plugin Superpowers cuando sus habilidades aporten valor al análisis, planificación, implementación, depuración o revisión del código.

- Identificar y consultar las habilidades pertinentes antes de utilizarlas.
- Cargar solo los skills de la tarea; máximo 2 por tarea.
- No cargar varios skills que repitan la misma función.
- Aplicar TDD para correcciones funcionales y Systematic Debugging para investigar fallos.
- Utilizar Writing Plans y Executing Plans en tareas complejas o multifase.
- Aplicar Code Review y Verification Before Completion cuando corresponda.
- Evitar habilidades y procesos redundantes en tareas pequeñas.
- Respetar siempre las instrucciones de `AGENTS.md` y los contratos `FRONTEND.md`, `BACKEND.md` y `TESTS.md`.
- No permitir que Superpowers amplíe el alcance, autorice cambios arquitectónicos, añada dependencias o ejecute acciones destructivas sin aprobación expresa.
- Registrar las habilidades utilizadas y sus resultados relevantes en el informe de trabajo.

**Principio:** utilizar Superpowers de forma selectiva para mejorar la calidad sin incrementar innecesariamente la complejidad, los pasos o el consumo de recursos.

Si las skills no están instaladas o disponibles, no inventar ni simular su utilización.

**Límite unificado de skills:** El límite de "máximo 2 skills por tarea" (AGENTS.md §134) aplica a la **suma total** de skills de proyecto (`.opencode/skills/`) y skills de Superpowers (plugin MCP). No se pueden cargar 2 de proyecto + 2 de Superpowers = 4; el total combinado no debe exceder 2.

## Integración de planning-with-files

La skill `planning-with-files` (instalada en `.opencode/skills/planning-with-files/` + plugin nativo `opencode-planning-with-files`) provee **planificación persistente basada en archivos** para tareas de complejidad suficiente (multi-fase, investigación, implementación con dependencias, auditorías documentales).

### Cuándo usarla
- **SÍ**: Tareas multi-fase, investigación, implementación con dependencias, auditorías documentales — donde la planificación persistente aporte valor.
- **NO**: Preguntas simples, edición single-file, lookups rápidos, tareas de bajo alcance.

### Procedimiento general (respetar sin imponer cantidad fija de fases)

1. **Iniciar**: `pwf_init --name=<slug> --mode=gated`  
   Crea `.planning/YYYY-MM-DD-<slug>/` con 3 archivos obligatorios: `task_plan.md`, `findings.md`, `progress.md`.

2. **Planificar**: Completar `task_plan.md`  
   - `## Goal` (1 frase)  
   - `## Phases`: definir las fases necesarias según complejidad y alcance; usar checkboxes y estados `pending|in_progress|complete` conforme al formato validado por la skill (`check-complete.sh --validate`).  
   - `## Key Questions`, `## Decisions Made`, `## Errors Encountered`.

3. **Ejecutar y registrar**:  
   - `findings.md`: Hallazgos, decisiones técnicas, issues, recursos (actualizar tras cada descubrimiento — "Regla 2-acciones").  
   - `progress.md`: Log cronológico, Test Results (tabla comando/esperado/real/status), Error Log, 5-Question Reboot Check al final de sesión.  
   - Actualizar `task_plan.md` tras cada fase: checkboxes `[x]`, `Status: complete`, `## Next Step`.

4. **Cerrar y archivar**:  
   - Verificar `pwf_check` → todas las fases definidas en `complete`.  
   - Generar informe en `docs/audits/` o `docs/informes/` (Plan ≠ Informe; el informe es histórico/evidencia).  
   - **Archivar solo con autorización explícita del usuario**: `set-active-plan.ps1 -Archive <plan_id> -Yes`. La finalización de fases no autoriza archivado automático. Plan se mueve a `.planning/.archive/`.

### Herramientas nativas verificadas (Plugin OpenCode)
- `pwf_init` (name, mode=gated|autonomous) — Crea plan  
- `pwf_status` — Resume plan activo  
- `pwf_check` — Verifica completitud fases

### Archivos operativos obligatorios (3, no más)
| Archivo | Propósito | Cuándo actualizar |
|---------|-----------|-----------------|
| `task_plan.md` | Fases, Goal, Next Step, Decisions, Errors | Tras cada fase (checkboxes, Status, Next Step) |
| `findings.md` | Hallazgos, decisiones, issues, recursos | Tras cada descubrimiento (Regla 2-acciones) |
| `progress.md` | Log, Test Results, Error Log, 5-Question Reboot | Continuo; 5-Question al final de sesión |

### Separación de tipos documentales (invariante)
| Tipo | Ejemplos | Ubicación | Persistencia |
|------|----------|-----------|--------------|
| Normativa | AGENTS.md, FRONTEND.md, BACKEND.md, TESTS.md, ADRs | Raíz / `docs/decisions/` | Permanente |
| Técnica | ARCHITECTURE.md, DATA_MODEL.md, QUALITY_AND_TESTING.md | `docs/architecture/`, `docs/development/` | Permanente |
| Planificación operativa | `task_plan.md`, `findings.md`, `progress.md` | `.planning/YYYY-MM-DD-<slug>/` | Temporal, archivable |
| Informes históricos | `P0_*.md`, `P1_*.md`, `F4-2_*.md` | `docs/audits/`, `docs/informes/` | Permanente, inmutable |

### Invariantes (no negociables)
- **Plan ≠ Informe**. Plan = operacional/táctico (`.planning/`); Informe = histórico/evidencia (`docs/audits/`).  
- **No modificar informes históricos** retroactivamente.  
- **Cambios normativos** (AGENTS.md, FRONTEND.md, TESTS.md, ADRs) requieren autorización usuario (AGENTS.md §14).  
- **Máximo 2 skills TOTALES por tarea** (incluye planning-with-files si se usa como skill).  
- **No duplicar** archivos de planificación; un plan por tarea compleja; reusar plan existente si retoma misma tarea.

> **Detalles de scripts, argumentos, formatos y recuperación** (`init-session`, `check-complete`, `set-active-plan`, `resolve-plan-dir`, `session-catchup`, `gate-stop`, `inject-plan`, `ledger-summary`, `skill-hook`) permanecen en la skill especializada (`.opencode/skills/planning-with-files/`). AGENTS.md establece cuándo usar la planificación, sus invariantes y el procedimiento general.

## Compatibilidad con Ponytail
Ponytail aplica YAGNI a nivel de código. Pero antes de escribir cualquier
script nuevo, verificar si el CLI del motor ya cubre la función
(ver §Prevención de artefactos innecesarios). Si el CLI cubre, no crear script,
aunque Ponytail sugiera una solución mínima.

**Compatibilidad con planning-with-files:** Ponytail aplica YAGNI a código; planning-with-files a planificación. Usar ambos sin duplicar artefactos.

## Memoria persistente (Engram)
- Tras una compactación o reset de contexto: llamar `mem_context` para
  recuperar el estado de la sesión antes de continuar.
- Guardar proactivamente con `mem_save` tras trabajo significativo:
  decisiones tomadas, hallazgos de auditoría, rutas confirmadas, riesgos
  aceptados.
- No guardar secretos, tokens ni rutas absolutas de usuario.

## Protocolo ante errores de edición y calidad de código (`edit-recovery`)

1. **Cuando `edit` falle con `Could not find oldString in ...` o cualquier otro error de coincidencia:**
   - **Nunca** reintentes `edit` a ciegas.
   - Llama de inmediato a `resolve_edit_error` pasando:
     - `file_path`: ruta del archivo afectado.
     - `error_message`: el mensaje de error exacto recibido.
     - `failed_old_string`: el texto exacto que pasaste en `oldString`.
   - Ejecuta `read` sobre el archivo en el rango de líneas detectado para confirmar el estado actual, espacios, saltos de línea e indentación exacta.
   - Reintenta `edit` aplicando **únicamente** el cambio necesario con el texto exacto del archivo real, sin duplicar bloques ni dejar código suelto.

2. **Cuando `edit` no esté disponible o falle por segunda vez consecutiva tras haber leído el archivo:**
   - Prepara el contenido completo con los cambios puntuales.
   - Ejecuta `validate_code_syntax` antes de guardar para verificar llaves, corchetes, paréntesis, comillas, directivas (Bash, PowerShell, Laravel Blade) y ausencia de código duplicado o suelto.
   - Usa `write` para actualizar el archivo.

3. **Auditoría final tras ediciones complejas:**
   - Si modificaste o refactorizaste bloques extensos, ejecuta `audit_code_quality` sobre el archivo para confirmar que no quedaron funciones/bloques duplicados, variables o imports sin usar, ni código inalcanzable tras `return`/`throw`/`raise`.
