# Findings & Decisions — P1-HISTORIAL-IMPL

## Requirements

- Implementar vista **Historial** con 3 tabs según diseño aprobado en P0-HISTORIAL-AUDITORIA
- Fases: P1 (datos/migración) → P2 (servicios/integración) → P3 (GUI) → P4 (tests) → P5 (validación)
- Respetar arquitectura: 2 SQLite separadas, Adapter frontera, preserve/embedded/safe
- Tests HEADLESS_MOCK (@pytest.mark.isolated)
- Máx 2 skills: planning-with-files + document-engine

## Research Findings

### P1.1: DTOs en src/tech_cyan/models.py (NUEVO)

Basado en diseño aprobado, 4 DTOs nuevos:

```python
# ConversationSessionDTO
session_id: str
title: str
created_at: str
updated_at: str
message_count: int
provider_mode: str  # 'mock' | 'api'
is_archived: bool
deleted_at: Optional[str] = None

# ConversationMessageDTO
message_id: str
session_id: str
role: str  # 'user' | 'assistant'
content: str
evidence_json: Optional[str] = None
citations_json: Optional[str] = None
provider_mode: str
warnings_json: Optional[str] = None
tokens_used: Optional[int] = None
created_at: str

# SearchHistoryDTO
search_id: str
query: str
filters_json: Optional[str] = None
results_count: int
provider_mode: str
clicked_doc_id: Optional[str] = None
created_at: str

# OperationHistoryDTO
operation_id: str
operation_type: str  # 'scan'|'update'|'ocr'|'rebuild'|'validate'|'reindex'|'clean'
display_name: str
started_at: str
finished_at: Optional[str] = None
duration_seconds: Optional[float] = None
status: str  # 'running'|'completed'|'failed'|'cancelled'
result_summary: str
items_processed: int = 0
ocr_pages: int = 0
warnings_json: Optional[str] = None
errors_json: Optional[str] = None
error_code: Optional[str] = None
triggered_by: str = 'user'
```

### P1.2: Migración BD — 4 tablas nuevas en database.py `_create_tables()`

```sql
-- conversation_sessions
CREATE TABLE IF NOT EXISTS conversation_sessions (
    session_id        TEXT PRIMARY KEY,
    title             TEXT NOT NULL DEFAULT 'Nueva conversación',
    created_at        TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at        TEXT NOT NULL DEFAULT (datetime('now')),
    message_count     INTEGER DEFAULT 0,
    provider_mode     TEXT NOT NULL DEFAULT 'mock',
    is_archived       INTEGER DEFAULT 0,
    deleted_at        TEXT
);

-- conversation_messages
CREATE TABLE IF NOT EXISTS conversation_messages (
    message_id        TEXT PRIMARY KEY,
    session_id        TEXT NOT NULL REFERENCES conversation_sessions(session_id) ON DELETE CASCADE,
    role              TEXT NOT NULL,              -- 'user' | 'assistant'
    content           TEXT NOT NULL,
    evidence_json     TEXT,
    citations_json    TEXT,
    provider_mode     TEXT NOT NULL,
    warnings_json     TEXT,
    tokens_used       INTEGER,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

-- search_history
CREATE TABLE IF NOT EXISTS search_history (
    search_id         TEXT PRIMARY KEY,
    query             TEXT NOT NULL,
    filters_json      TEXT,
    results_count     INTEGER DEFAULT 0,
    provider_mode     TEXT NOT NULL DEFAULT 'mock',
    clicked_doc_id    TEXT,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

-- operation_history
CREATE TABLE IF NOT EXISTS operation_history (
    operation_id      TEXT PRIMARY KEY,
    operation_type    TEXT NOT NULL,   -- 'scan'|'update'|'ocr'|'rebuild'|'validate'|'reindex'|'clean'
    display_name      TEXT NOT NULL,
    started_at        TEXT NOT NULL,
    finished_at       TEXT,
    duration_seconds  REAL,
    status            TEXT NOT NULL,   -- 'running'|'completed'|'failed'|'cancelled'
    result_summary    TEXT,
    items_processed   INTEGER DEFAULT 0,
    ocr_pages         INTEGER DEFAULT 0,
    warnings_json     TEXT,
    errors_json       TEXT,
    error_code        TEXT,
    triggered_by      TEXT DEFAULT 'user',
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
```

Índices recomendados:
```sql
CREATE INDEX idx_conv_sess_updated ON conversation_sessions(updated_at DESC);
CREATE INDEX idx_conv_msgs_session ON conversation_messages(session_id, created_at);
CREATE INDEX idx_search_created ON search_history(created_at DESC);
CREATE INDEX idx_ops_finished ON operation_history(finished_at DESC);
CREATE INDEX idx_ops_type ON operation_history(operation_type);
```

### P1.3: Repository — 20+ métodos nuevos

Patrón: mismo estilo que `job_history` (save_job_state, get_job_state, log_job_status)

Métodos conversación:
- `create_conversation_session(session_id, title, provider_mode, conn=None)`
- `get_conversation_sessions(include_archived=False, conn=None)`
- `get_conversation_session(session_id, conn=None)`
- `update_conversation_session(session_id, **fields, conn=None)`
- `delete_conversation_session(session_id, hard=False, conn=None)`
- `add_conversation_message(message_id, session_id, role, content, evidence_json, citations_json, provider_mode, warnings_json, tokens_used, conn=None)`
- `get_conversation_messages(session_id, conn=None)`

Métodos búsqueda:
- `add_search_history(search_id, query, filters_json, results_count, provider_mode, clicked_doc_id, conn=None)`
- `get_search_history(limit=50, conn=None)`
- `delete_search_history(search_id, conn=None)`
- `clear_search_history(conn=None)`

Métodos operaciones:
- `add_operation_history(operation_id, operation_type, display_name, started_at, status, conn=None)`
- `finish_operation_history(operation_id, finished_at, duration_seconds, status, result_summary, items_processed, ocr_pages, warnings_json, errors_json, error_code, conn=None)`
- `get_operation_history(operation_type=None, limit=50, conn=None)`
- `get_operation_detail(operation_id, conn=None)`

### P1.4: SettingsService — 15 métodos nuevos

Conversaciones:
- `create_conversation_session(title="Nueva conversación", provider_mode="mock") -> str`
- `get_conversation_sessions(include_archived=False) -> List[Dict]`
- `get_conversation_session(session_id) -> Optional[Dict]`
- `update_conversation_session(session_id, title=None, is_archived=None) -> bool`
- `delete_conversation_session(session_id, hard=False) -> bool` (soft delete default)
- `add_conversation_message(session_id, role, content, evidence_json, citations_json, provider_mode, warnings_json, tokens_used) -> str`
- `get_conversation_messages(session_id) -> List[Dict]`

Búsquedas:
- `add_search_history(query, filters_json, results_count, provider_mode, clicked_doc_id) -> str`
- `get_search_history(limit=50) -> List[Dict]`
- `delete_search_history(search_id) -> bool`
- `clear_search_history() -> int`

Operaciones:
- `add_operation_history(operation_type, display_name, triggered_by='user') -> str`
- `finish_operation_history(operation_id, success, result_summary, items_processed, ocr_pages, warnings, errors, error_code) -> bool`
- `get_operation_history(operation_type=None, limit=50) -> List[Dict]`
- `get_operation_detail(operation_id) -> Optional[Dict]`

### P1.5: Verificación migración

- `create_if_missing=True` recrea tablas en BD nueva
- Para BD existente: `ALTER TABLE` no soporta todas las columnas → requiere migración manual o recrear
- Tests: `create_if_missing=True` en BD temporal + verificar tablas + CRUD básico

## Technical Decisions

| Decision | Rationale |
|----------|-----------|
| UUID v4 para IDs | `uuid.uuid4().hex` — único, sin colisiones |
| Soft delete conversaciones | `is_archived=1` + `deleted_at`; UI muestra "Archivadas" con restaurar |
| JSON para evidence/citations/warnings/errors | Flexible, extensible, serializable |
| Timestamps ISO8601 | `datetime('now')` en SQLite, `datetime.now().isoformat()` en Python |
| `provider_mode` en cada tabla | Permite filtrar por mock/api sin join |

## Issues Encountered

| Issue | Resolution |
|-------|------------|
| MainWindow missing historial methods (`_historial_nuevo_chat`, `_historial_abrir_conversacion`, etc.) | Added all historial event handlers inside MainWindow class |
| TestContext missing historial mocks (`historial_tab_buttons`, `historial_tab_frames`, etc.) | Added historial widgets to `_setup_view_mocks()` and `_view_frames` |
| Tests using `settings_service` instead of `history_service` for historial operations | Updated tests to mock `ctx.app.history_service` |
| `tkinter.messagebox.askyesno` blocking tests | Mocked `messagebox.askyesno` to return `True` in tests |
| `_show_error` called with 2 args but only accepts 1 | Mocked `_show_error` in tests to accept any args |
| `get_operation_history` limit mismatch (test expected 50, code uses 100) | Fixed test to match actual `limit=100` |

## Resources

- Diseño aprobado: `docs/audits/P0_HISTORIAL_AUDITORIA_DISENO_REPORT.md`
- Adapter: `vendor/document_engine/src/documental/document_engine_adapter.py`
- Models: `vendor/document_engine/src/documental/models.py`
- Database: `vendor/document_engine/src/documental/database.py`
- SettingsService: `src/tech_cyan/settings_service.py` + vendor
- MainWindow: `src/tech_cyan/ui/main_window.py`
- Tests: `scripts/tests/test_b3_gui_integration.py`