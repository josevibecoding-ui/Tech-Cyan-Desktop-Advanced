---
name: ai-provider-integration
description: Proveedores IA, credenciales y fallback explícito (ADR-005).
compatibility: opencode
---

# ai-provider-integration

Reglas transversales: ver AGENTS.md.

## Contratos
`Provider`, `ProviderRegistry`, `ProviderManager`, `CredentialStore`,
`FallbackPolicy`, `ResponseNormalizer`. DTO estructurados; errores tipados.

## Mock
`MockProvider` debe declarar `synthesized: false` en la respuesta.
Nunca finge síntesis real.

## Credenciales
Solo Windows Credential Manager. Nunca en SQLite ni logs.
Variables de entorno solo para sesión actual.

## Evidencia
Solo fragmentos limitados y autorizados. Nunca documentos completos.
Distinguir `citation_id` (válido), `reference_text` (real) y
`semantic_support` (soporte semántico).

## Fallback
Nunca silencioso. Si el primario falla: registrar, notificar, mostrar
proveedor/modelo usado.

## Tests
Cubrir casos críticos 7, 8, 10 de `QUALITY_AND_TESTING.md`. Ver `testing-quality`.