---
name: mcp-devtools
description: MCP local de diagnóstico (propuesto, no implementado).
compatibility: opencode
status: exploratory
enabled: false
---

# mcp-devtools

Reglas transversales: ver AGENTS.md.

Estado: **exploratorio, no cargar en V1**. Ver `MCP_DEVTOOLS_SPEC.md`.
Camino operativo de diagnóstico: skill `document-engine`, sección "Comandos allowlisted".

Cuando se implemente: SDK oficial MCP Python, stdio, sin `run_command` genérico,
paths allowlisted, SQLite `mode=ro`/`query_only=ON`, tests allowlisted, timeouts,
límites de salida, sin secretos. Mantener `enabled:false` hasta superar tests de seguridad.