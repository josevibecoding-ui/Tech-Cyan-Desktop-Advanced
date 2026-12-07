# Kit de instrucciones OpenCode — CustomTkinter / Windows 11 (ARCHIVADO)

> **Archivado el 05/12/2026** — Este documento fue la guía de instalación del "Kit de instrucciones OpenCode" genérico. Cumplió su propósito histórico: la instalación del kit ya se completó en el proyecto.
>
> **Estado actual de los componentes del kit:**
> - `AGENTS_INSTRUCCIONES.md`: **Nunca existió** en este repositorio (gap del kit original)
> - `FRONTEND.md`, `BACKEND.md`, `TESTS.md`: ✅ Ya instalados en raíz como contratos del proyecto
> - `OPENCODE_BUILD_WORKFLOW.md`: ✅ Ya instalado en `docs/development/`
> - `AGENTS.md`: ✅ Ya integra secciones "Documentación especializada" (§148-163) e "Integración de Superpowers" (§164-181) que cubren lo que el kit pretendía
>
> **Decisión de archivado (L1 - DOC-1-A6-BASELINE-LEEME):**
> - El kit ya se instaló; `AGENTS_INSTRUCCIONES.md` nunca existió (gap del kit original)
> - `AGENTS.md` ya integra lo pertinente (secciones §148-181), supersede al kit
> - `LEEME_INTEGRACION.md` era guía de instalación ya ejecutada (obsoleto como norma)
> - La nota "Importante" (líneas 53-55 del original) sigue vigente como principio: "base genérica conservadora, comparar con arquitectura real, ajustar sin eliminar protecciones"
>
> **Valor conservado:** Referencia histórica de cómo se adoptó el kit OpenCode en este proyecto.
>
> **Ubicación original:** Raíz del proyecto (`LEEME_INTEGRACION.md`) → Movido a `docs/archive/integration-kit/` el 05/12/2026 (actividad DOC-1-A6-BASELINE-LEEME, recomendación L1).

---

# Kit de instrucciones OpenCode — CustomTkinter / Windows 11 (CONTENIDO ORIGINAL)

## Contenido

- `AGENTS_INSTRUCCIONES.md`: bloque que debes integrar en el `AGENTS.md` existente. No es un reemplazo del archivo.
- `FRONTEND.md`: contrato de interfaz CustomTkinter.
- `BACKEND.md`: contrato de servicios, lógica y persistencia.
- `TESTS.md`: contrato de pruebas y evidencia.
- `OPENCODE_BUILD_WORKFLOW.md`: protocolo de ejecución del agente build y prompt base.

## Instalación recomendada

Copia los cuatro documentos especializados a la raíz del repositorio:

```text
PROJECT_ROOT/
├── AGENTS.md                  # existente; integrar instrucciones
├── FRONTEND.md
├── BACKEND.md
├── TESTS.md
└── docs/
    └── development/
        └── OPENCODE_BUILD_WORKFLOW.md
```

Puedes conservar `OPENCODE_BUILD_WORKFLOW.md` en otra ruta, pero actualiza la referencia en `AGENTS.md` y en el prompt base.

## Orden de integración

1. Haz una copia de seguridad normal de los documentos antes de editarlos; no uses operaciones destructivas de Git.
2. Revisa el `AGENTS.md` actual.
3. Integra el contenido de `AGENTS_INSTRUCCIONES.md` sin borrar restricciones existentes.
4. Copia `FRONTEND.md`, `BACKEND.md` y `TESTS.md` a la raíz.
5. Copia `OPENCODE_BUILD_WORKFLOW.md` a `docs/development/`.
6. Comprueba que no haya contradicciones con las instrucciones actuales del proyecto.
7. Revisa `git diff` y `git status --short`.
8. No hagas commit automáticamente.

## Primera prueba

Abre OpenCode desde la raíz del proyecto y selecciona el agente `build`. Envía el prompt base del protocolo con una tarea real, pequeña, reproducible y de bajo riesgo.

No empieces con un rediseño general ni una modificación transversal. El propósito inicial es evaluar si `build`:

- Lee los contratos antes de editar.
- Diagnostica antes de modificar.
- Respeta el alcance.
- Mantiene la separación frontend/backend.
- Ejecuta pruebas reales.
- Revisa su diff.
- Genera un informe reproducible.

## Importante

Estos documentos son una base genérica y deliberadamente conservadora. Antes de adoptar el kit como norma definitiva, compara sus reglas con la arquitectura, nombres de carpetas, comandos de pruebas, política Git y restricciones reales del repositorio. Ajusta rutas y convenciones sin eliminar protecciones ya existentes.