---
name: external-tools
description: Docs oficiales de librerías y git/gh, sin MCP externo.
compatibility: opencode
---

# external-tools

Reglas transversales: ver AGENTS.md.
Absorbe: `docs-lookup` + `github-ops`.

## Documentación de librerías
1. Versión: `python -c "import <pkg>; print(<pkg>.__version__)"` o `pip show <pkg>`.
2. Local primero: `python -m pydoc <pkg>`, `help(objeto)`, stubs `.pyi` del venv.
3. Web solo página oficial de esa versión; no foros ni tutoriales.
4. Verificar firma: `python -c "import inspect, <pkg>; print(inspect.signature(<pkg>.funcion))"`.
Reglas: no pegar docs completas; citar solo la firma usada. Sin red, `pydoc`/`help` bastan.
No cargar para código propio del repo.

## Git/GitHub
- Estado: `git status --short`, `git log --oneline -10`, `git diff`.
- Remoto (si `gh`): `gh issue list`, `gh pr view <n>`, `gh pr diff <n>` — solo lectura.
- Auth: credential helper de git o `gh auth login`; nunca tokens en comandos, logs ni repo.
Reglas: prohibido `push --force`, rebase de ramas compartidas, edición de historial
sin autorización. No abrir/editar issues/PRs sin confirmación.