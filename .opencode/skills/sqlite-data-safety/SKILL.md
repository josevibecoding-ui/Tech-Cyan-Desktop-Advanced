---
name: sqlite-data-safety
description: Dos DB, PRAGMAs, migraciones y backup verificable.
compatibility: opencode
---

# sqlite-data-safety

Reglas transversales: ver AGENTS.md.

## Dos DB separadas (ADR-002)
- Tech Cyan: `data/techcyan.sqlite` (settings, provider_profiles, maintenance_history,
  backup_history, job_history, audit_log, schema_migrations).
- Motor: `data/motor.sqlite` (documents, pages, meta, artifacts, processing_runs,
  pages_fts). Esquema fijo; no modificar desde Tech Cyan.

## PRAGMAs por defecto
`journal_mode=WAL`, `foreign_keys=ON`, `synchronous=NORMAL`, `busy_timeout=5000`.

## Migraciones
Tabla `schema_migrations(version INTEGER PK, applied_at TEXT, checksum TEXT)`.
Cada migración: archivo `migrations/NNN_descripcion.sql` + checksum SHA256.
Prohibido `DROP TABLE` sin registro en `maintenance_history`.

## Backup verificable (ADR-003)
1. `VACUUM INTO 'backup_<timestamp>.sqlite'` (o `.backup`).
2. `PRAGMA integrity_check` → debe retornar `ok`.
3. SHA256 del backup → registrar en `backup_history`.
4. Restore: verificar `integrity_check` tras restaurar.
Si cualquier paso falla: abortar, no continuar.

## Secretos
Nunca en `settings` ni `provider_profiles`. Solo Windows Credential Manager.

## Tests
Cubrir casos críticos 1, 5, 6 de `QUALITY_AND_TESTING.md`. Ver `testing-quality`.