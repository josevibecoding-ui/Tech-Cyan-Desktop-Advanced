# OPENCODE_BUILD_WORKFLOW.md — Protocolo operativo del agente build

## 1. Propósito

Establecer el flujo de trabajo del agente `build` para tareas de implementación acotadas en la aplicación Windows 11 basada en CustomTkinter.

Este protocolo complementa `AGENTS.md`, `FRONTEND.md`, `BACKEND.md` y `TESTS.md`. No concede permisos adicionales.

## 2. Entrada de cada tarea

Cada solicitud debe identificar, en lo posible:

- Resultado esperado.
- Comportamiento actual o pasos para reproducir.
- Restricciones.
- Módulos conocidos.
- Criterios de aceptación.

Si falta un dato esencial, formular una pregunta concreta. No inventar requisitos.

## 3. Paso 0 — Planificación Persistente (si aplica)

Si la tarea requiere ≥ 5 tool calls, es multi-fase, o implica investigación/implementación con dependencias:
- Ejecutar `pwf_init --name=<slug> --mode=gated` para crear planificación persistente (`.planning/YYYY-MM-DD-<slug>/`).
- Completar `task_plan.md` con objetivo, fases (3-7) y checkboxes.
- Validar formato: `check-complete.sh --validate .planning/.../task_plan.md`.
- Usar `task_plan.md`, `findings.md`, `progress.md` para registrar hallazgos, decisiones, progreso y verificaciones.
- Al cerrar: generar informe en `docs/audits/` o `docs/informes/`, archivar plan con `set-active-plan --archive`.

Ver `AGENTS.md` §37 y skill `planning-with-files`.

## 4. Paso 1 — Leer contratos

Leer `AGENTS.md` y los documentos especializados aplicables. Identificar reglas relevantes y restricciones.

No editar todavía.

## 4. Paso 2 — Baseline

Inspeccionar:

- Directorio raíz.
- Rama y HEAD.
- `git status --short`.
- Diffs existentes de los archivos que podrían afectarse.
- Pruebas y configuración relacionadas.
- Entorno Python y dependencias existentes, solo cuando sean relevantes.

Preservar todos los cambios preexistentes. No ejecutar operaciones destructivas de Git.

## 5. Paso 3 — Diagnóstico

Presentar brevemente:

1. Problema y comportamiento esperado.
2. Evidencia del comportamiento actual.
3. Causa demostrada o hipótesis.
4. Archivos que podrían cambiar.
5. Pruebas pertinentes.
6. Riesgos y dependencias.

No editar hasta terminar el diagnóstico.

## 6. Paso 4 — Delimitar acciones

Clasificar:

- `AUTORIZADAS`: acciones necesarias, locales y dentro de la solicitud.
- `CONDICIONADAS`: acciones que necesitan permiso adicional.
- `EXCLUIDAS`: acciones fuera del alcance.

No ejecutar acciones condicionadas o excluidas. Si la solución exige alguna, detenerse y pedir autorización específica.

## 7. Paso 5 — Implementar

- Realizar el cambio mínimo suficiente.
- Seguir el contrato frontend/backend correspondiente.
- Reutilizar mecanismos existentes.
- No refactorizar módulos no relacionados.
- No añadir dependencias.
- No cambiar contratos públicos sin autorización.
- No modificar pruebas para ocultar defectos.
- Mantener cambios fáciles de revisar.

Si aparece un problema crítico o una contradicción que invalida la solución, detener la parte afectada.

## 8. Paso 6 — Validar

Seguir `TESTS.md`.

- Ejecutar primero pruebas focalizadas.
- Ejecutar pruebas de integración/regresión pertinentes.
- Ejecutar suite completa cuando el alcance lo justifique.
- Registrar comandos y resultados reales.
- Separar `PASS`, `FAIL`, `ERROR`, `NOT_RUN`, `SKIPPED`, `BLOCKED` e `INCONCLUSIVE`.

No declarar éxito por inspección visual del código o porque la aplicación inicia.

## 9. Paso 7 — Revisión del diff

Revisar:

- Archivos modificados y no relacionados.
- Cambios de API/contratos.
- Dependencias.
- Configuración.
- Archivos generados o temporales.
- Riesgos de seguridad y datos.
- Cambios accidentales.

No hacer commit.

## 10. Paso 8 — Informe

Respetar la convención existente. Si no hay una, usar `docs/reports/implementation/`.

Nombre sugerido: `YYYY-MM-DD_<ID_TAREA>_<descripcion>.md`.

El informe debe incluir:

1. Identificador y objetivo.
2. Alcance autorizado y exclusiones.
3. Estado inicial (rama, HEAD, Git status).
4. Diagnóstico y evidencia.
5. Archivos modificados.
6. Resumen técnico de cambios.
7. Comandos exactos ejecutados.
8. Tabla de pruebas: ID, resultado, comando/archivo y evidencia.
9. Conteos reconciliados.
10. Fallos, limitaciones y pruebas no ejecutadas.
11. Riesgos/deuda pendiente.
12. Estado final del repositorio.
13. Dictamen: `PASS`, `PASS_WITH_CONDITIONS`, `NOT_APPROVED`, `BLOCKED` o `INCONCLUSIVE`.
14. Siguiente paso recomendado y si requiere autorización.

No inventar logs, hashes, resultados ni evidencia. Si un artefacto no puede conservarse, registrar la salida relevante y explicar la limitación. No sobrescribir informes anteriores.

## 11. Regla de detención

Detenerse antes de una acción que implique:

- Operación destructiva de Git.
- Cambio arquitectónico.
- Migración o modificación destructiva de datos.
- Nueva dependencia.
- Cambio de contrato público.
- Uso de credenciales o servicios reales.
- Modificación de archivos fuera del repositorio.
- Riesgo de pérdida de datos.
- Alcance ambiguo con consecuencias relevantes.

Entregar diagnóstico y solicitud de autorización concreta.

## 13. Prompt base para una tarea

Lee y aplica `AGENTS.md`, `FRONTEND.md`, `BACKEND.md`, `TESTS.md` y `docs/development/OPENCODE_BUILD_WORKFLOW.md` (ajusta la ruta si el documento se encuentra en otra ubicación).

Objetivo: [DESCRIBIR UNA TAREA CONCRETA].

Primero inspecciona el repositorio y presenta baseline, diagnóstico, archivos afectados, pruebas y riesgos. No edites durante el diagnóstico.

**Si la tarea requiere ≥ 5 tool calls o es multi-fase: inicia planificación persistente con `pwf_init` (Paso 0).**

**Límite skills:** Máximo 2 skills TOTALES por tarea (AGENTS.md §134). Seleccionar las 2 más relevantes según el tipo de tarea (ejemplos, no obligatorios):
- `brainstorming` + `writing-plans` para planificación
- `test-driven-development` + `verification-before-completion` para implementación TDD
- `systematic-debugging` + `code-review` para investigación de fallos
- `planning-with-files` + una skill de dominio para tareas documentales complejas

Separa acciones autorizadas, condicionadas y excluidas. Implementa únicamente las acciones autorizadas y dentro del alcance. Sigue los contratos especializados. Ejecuta pruebas reales, revisa el diff y genera el informe Markdown exigido.

No realices commits, operaciones destructivas de Git, migraciones, cambios arquitectónicos ni instalación de dependencias. Si alguna resulta imprescindible, detente y solicita autorización. No inventes evidencia ni declares PASS sin ejecución.
