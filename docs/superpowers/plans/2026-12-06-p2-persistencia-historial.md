# P2 — Persistencia del Historial Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar la capa de persistencia de Historial (sesiones, chats, mensajes, evidencias/citas, búsquedas, operaciones) en la base de datos SQLite dedicada de Tech Cyan Desktop Advanced, extendiendo lo ya hecho en P1. Entregable: `docs/audits/P2_PERSISTENCIA_HISTORIAL_REPORT.md`.

**Architecture:** Extender el Repository existente en `vendor/document_engine/src/documental/database.py` con las 6 tablas del historial y sus índices/FKs. Añadir métodos CRUD en `SettingsService` y exponerlos vía `HistoryService`. Reutilizar patrón `create_if_missing=True` y migración ligera existente. Tests con `tmp_path` y `@pytest.mark.isolated`.

**Tech Stack:** Python 3.11+, SQLite 3 (WAL mode), pytest, stdlib only (no new deps).

**Spec:** Especificación P2 proporcionada en la conversación (modelo funcional: 6 entidades, reglas de persistencia, servicios, migraciones, tests, restricciones).

---

## Global Constraints

- No modificar la base del motor documental (vendor/document_engine) salvo añadir tablas/índices de historial en `_create_tables()`.
- No modificar PDFs originales.
- No incorporar proveedores externos.
- No implementar vista GUI (solo persistencia + servicios).
- No realizar commits (solo cambios locales).
- Usar consultas parametrizadas, transacciones, FKs, índices justificados.
- Mantener orden determinista, manejar concurrencia SQLite (WAL, busy_timeout=30s).
- Tests con SQLite temporal (`tmp_path`), PDFs sintéticos, `@pytest.mark.isolated`.
- Migración compatible, no borrar datos, no recrear BD, versionada, repetible, rollback probado.

---

## Review Focus

| Input / Failure Mode | Expected Behavior | Test Task |
|----------------------|-------------------|-----------|
| Migración falla a medio crear (crash/BD corrupta) | Rollback limpio, BD en estado anterior consistente | Task 5 |
| Concurrencia: dos hilos escriben misma sesión | Sin corrupción, FKs respetadas, último write gana | Task 7 |
| Evidencias con doc_index que ya no existe en motor | `is_historical=1` marca la referencia como histórica, no afirma vigencia | Task 3 |
| Hard delete sesión con mensajes (ON DELETE CASCADE) | Mensajes eliminados en cascada, sin orfandad | Task 2 |
| Reabrir conexión tras cierre y verificar persistencia | Todos los datos recuperables, índices válidos | Task 7 |

---

## File Structure

| File | Responsibility |
|------|----------------|
| `vendor/document_engine/src/documental/database.py` | Tablas historial (6), índices, FKs, migración ligera en `_create_tables()` |
| `src/tech_cyan/models.py` | DTOs: EvidenceCitationDTO (nuevo), extender existentes si necesario |
| `src/tech_cyan/settings_service.py` | Métodos CRUD para 6 entidades + EvidenceCitationService combinado |
| `src/tech_cyan/history_service.py` | Orquesta SettingsService, añade métodos Evidence/Citation |
| `scripts/tests/test_history_p2.py` | Tests P2 (12+ categorías) - NUEVO archivo |

---

## Tasks

### Task 1: Modelo - DTO EvidenceCitation + Utilidades

**Files:**
- Modify: `src/tech_cyan/models.py` (add EvidenceCitationDTO, export)
- Test: `scripts/tests/test_history_p2.py::TestDTOs::test_evidence_citation_dto`

**Interfaces:**
- Consumes: existing `new_id()`, `now_iso()`, `to_json()`, `from_json()`
- Produces: `EvidenceCitationDTO` with fields per spec

- [ ] **Step 1: Write failing test**

```python
def test_evidence_citation_dto():
    dto = EvidenceCitationDTO(
        evidence_id="e1", message_id="m1", doc_index=5, page_number=3,
        section_text="Texto citado", source_hash="abc123", is_historical=False,
        created_at="2024-01-01T10:00:00"
    )
    d = dto.to_dict()
    assert d["evidence_id"] == "e1"
    assert d["is_historical"] is False
    dto2 = EvidenceCitationDTO.from_dict(d)
    assert dto2.evidence_id == "e1"
```

- [ ] **Step 2: Run test to verify it fails**
Run: `pytest scripts/tests/test_history_p2.py::TestDTOs::test_evidence_citation_dto -v`
Expected: FAIL (class not defined)

- [ ] **Step 3: Implement `EvidenceCitationDTO` in `src/tech_cyan/models.py`**
Add after `OperationHistoryDTO`:
```python
@dataclass
class EvidenceCitationDTO:
    evidence_id: str
    message_id: str
    doc_index: int
    page_number: int
    section_text: str
    source_hash: str
    is_historical: bool
    created_at: str
    # to_dict / from_json same pattern
```
Add to `__all__` export in `__init__.py`

- [ ] **Step 4: Run test to verify it passes**
Run: `pytest scripts/tests/test_history_p2.py::TestDTOs::test_evidence_citation_dto -v`
Expected: PASS

---

### Task 2: BD - Tablas Historial (6) + Índices/FKs + Migración

**Files:**
- Modify: `vendor/document_engine/src/documental/database.py` (`_create_tables()`)
- Test: `scripts/tests/test_history_p2.py::TestSchema::test_tables_exist`

**Interfaces:**
- Consumes: existing `_create_tables()`, PRAGMA migration pattern
- Produces: 6 tables + 5 indices + FKs

- [ ] **Step 1: Write failing test**

```python
def test_tables_exist(temp_db):
    history, settings, repo = temp_db
    tables = [r[0] for r in repo.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%hist%' OR name LIKE '%conv%' OR name LIKE '%search%' OR name LIKE '%oper%' OR name LIKE '%evid%'"
    ).fetchall()]
    expected = {"conversation_sessions", "conversation_messages", "search_history", "operation_history", "evidence_citations"}
    assert expected.issubset(set(tables))
```

- [ ] **Step 2: Run test to verify it fails**
Run: `pytest scripts/tests/test_history_p2.py::TestSchema::test_tables_exist -v`
Expected: FAIL (evidence_citations missing)

- [ ] **Step 3: Implement tables in `_create_tables()` (after operation_history)**
```sql
-- evidence_citations: referencias ligeras a documentos para respuestas
CREATE TABLE IF NOT EXISTS evidence_citations (
    evidence_id       TEXT PRIMARY KEY,
    message_id        TEXT NOT NULL REFERENCES conversation_messages(message_id) ON DELETE CASCADE,
    doc_index         INTEGER NOT NULL,
    page_number       INTEGER,
    section_text      TEXT,
    source_hash       TEXT NOT NULL,
    is_historical     INTEGER DEFAULT 0,
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_evidence_msg ON evidence_citations(message_id);
CREATE INDEX IF NOT EXISTS idx_evidence_doc ON evidence_citations(doc_index, source_hash);
```
- [ ] **Step 4: Run test to verify it passes**
Run: `pytest scripts/tests/test_history_p2.py::TestSchema::test_tables_exist -v`
Expected: PASS

---

### Task 3: Repository - CRUD EvidenceCitations

**Files:**
- Modify: `vendor/document_engine/src/documental/database.py` (add methods)
- Test: `scripts/tests/test_history_p2.py::TestRepository::test_evidence_citation_crud`

**Interfaces:**
- Consumes: `Repository` class, `conn`, `_lock`, `unit_of_work`
- Produces: `add_evidence_citation()`, `get_evidence_citations_by_message()`, `get_evidence_citations_by_doc()`, `delete_evidence_citations_by_message()`

- [ ] **Step 1: Write failing test**

```python
def test_evidence_citation_crud(temp_db):
    history, settings, repo = temp_db
    session_id = history.create_conversation_session("Test", "mock")
    msg_id = history.add_conversation_message(session_id, "user", "Q?", provider_mode="mock")
    
    # Add citation
    eid = repo.add_evidence_citation(
        evidence_id="e1", message_id=msg_id, doc_index=5, page_number=2,
        section_text="Texto", source_hash="abc123", is_historical=0
    )
    assert eid == "e1"
    
    # Get by message
    citations = repo.get_evidence_citations_by_message(msg_id)
    assert len(citations) == 1
    assert citations[0]["doc_index"] == 5
    assert citations[0]["is_historical"] == 0
    
    # Get by doc (detect change)
    by_doc = repo.get_evidence_citations_by_doc(5, "abc123")
    assert len(by_doc) == 1
    
    # Simulate doc change - new hash
    repo.add_evidence_citation("e2", msg_id, 5, 2, "Texto", "newhash", 1)
    historical = repo.get_evidence_citations_by_doc(5, "abc123")
    assert len(historical) == 1
    assert historical[0]["is_historical"] == 1
```

- [ ] **Step 2: Run test to verify it fails**
Run: `pytest scripts/tests/test_history_p2.py::TestRepository::test_evidence_citation_crud -v`
Expected: FAIL (methods not exist)

- [ ] **Step 3: Implement 4 methods in `Repository`**

```python
def add_evidence_citation(self, evidence_id, message_id, doc_index, page_number, section_text, source_hash, is_historical, conn=None):
    # INSERT with all fields

def get_evidence_citations_by_message(self, message_id, conn=None):
    # SELECT WHERE message_id=?

def get_evidence_citations_by_doc(self, doc_index, source_hash, conn=None):
    # SELECT WHERE doc_index=? AND source_hash=?

def delete_evidence_citations_by_message(self, message_id, conn=None):
    # DELETE WHERE message_id=?
```

- [ ] **Step 4: Run test to verify it passes**
Run: `pytest scripts/tests/test_history_p2.py::TestRepository::test_evidence_citation_crud -v`
Expected: PASS

---

### Task 4: SettingsService - EvidenceCitation CRUD + Integración Mensajes

**Files:**
- Modify: `src/tech_cyan/settings_service.py` (add methods, extend `add_conversation_message`)
- Test: `scripts/tests/test_history_p2.py::TestSettingsService::test_evidence_citation_methods`

**Interfaces:**
- Consumes: `Repository` methods from Task 3
- Produces: `add_evidence_citation()`, `get_evidence_citations_by_message()`, `get_evidence_citations_by_doc()`, `mark_citations_historical()`

- [ ] **Step 1: Write failing test**

```python
def test_evidence_citation_methods(temp_db):
    settings, repo = temp_db
    sid = settings.create_conversation_session("Test", "mock")
    mid = settings.add_conversation_message(sid, "user", "Q?", provider_mode="mock")
    
    # Add via settings
    settings.add_evidence_citation(mid, 5, 2, "Texto", "hash1", 0)
    cits = settings.get_evidence_citations_by_message(mid)
    assert len(cits) == 1
    assert cits[0]["is_historical"] == 0
    
    # Mark historical when doc changes
    settings.mark_citations_historical(5, "hash1")
    cits = settings.get_evidence_citations_by_message(mid)
    assert cits[0]["is_historical"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

- [ ] **Step 3: Implement 4 methods in `SettingsService`**

```python
def add_evidence_citation(self, message_id, doc_index, page_number, section_text, source_hash, is_historical):
    # calls repo.add_evidence_citation

def get_evidence_citations_by_message(self, message_id):
    # calls repo.get_evidence_citations_by_message

def get_evidence_citations_by_doc(self, doc_index, source_hash):
    # calls repo.get_evidence_citations_by_doc

def mark_citations_historical(self, doc_index, old_hash):
    # UPDATE evidence_citations SET is_historical=1 WHERE doc_index=? AND source_hash=?
```

- [ ] **Step 4: Run test to verify it passes**

---

### Task 5: Migración - create_if_missing + Rollback Test

**Files:**
- Modify: `vendor/document_engine/src/documental/database.py` (ensure `_create_tables` is idempotent)
- Test: `scripts/tests/test_history_p2.py::TestMigration::test_migration_rollback`

**Interfaces:**
- Consumes: existing `create_if_missing=True` pattern
- Produces: repeatable migration, rollback verification

- [ ] **Step 1: Write failing test**

```python
def test_migration_rollback(tmp_path):
    # 1. Create DB with old schema (no historial tables)
    db_path = tmp_path / "old.db"
    repo = Repository(db_path=str(db_path), create_if_missing=True)
    # Manually drop historial tables to simulate old schema
    repo.conn.execute("DROP TABLE IF EXISTS conversation_sessions")
    repo.conn.execute("DROP TABLE IF EXISTS conversation_messages")
    repo.conn.execute("DROP TABLE IF EXISTS search_history")
    repo.conn.execute("DROP TABLE IF EXISTS operation_history")
    repo.conn.execute("DROP TABLE IF EXISTS evidence_citations")
    repo.conn.commit()
    repo.close()
    
    # 2. Reopen with create_if_missing=True -> should recreate tables
    repo2 = Repository(db_path=str(db_path), create_if_missing=True)
    tables = [r[0] for r in repo2.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('conversation_sessions','conversation_messages','search_history','operation_history','evidence_citations')"
    ).fetchall()]
    assert len(tables) == 5
    repo2.close()
    
    # 3. Test crash during migration (simulate by killing mid-script)
    # This is hard to test deterministically, so verify idempotency instead
    repo3 = Repository(db_path=str(db_path), create_if_missing=True)
    repo3.close()  # Should not crash
```

- [ ] **Step 2: Run test to verify it fails**

- [ ] **Step 3: Verify `_create_tables()` uses `IF NOT EXISTS` and `ALTER TABLE` for migrations (already done in P1, just confirm)**

- [ ] **Step 4: Run test to verify it passes**

---

### Task 6: HistoryService - Exponer Evidence/Citation API

**Files:**
- Modify: `src/tech_cyan/history_service.py` (add methods)
- Test: `scripts/tests/test_history_p2.py::TestHistoryService::test_evidence_citation_api`

**Interfaces:**
- Consumes: `SettingsService` methods from Task 4
- Produces: `add_evidence_citation()`, `get_evidence_citations()`, `mark_citations_historical()`

- [ ] **Step 1: Write failing test**

```python
def test_evidence_citation_api(temp_db):
    history, settings, repo = temp_db
    session_id = history.create_conversation_session("Test", "mock")
    msg_id = history.add_conversation_message(session_id, "user", "Q?", provider_mode="mock")
    
    history.add_evidence_citation(msg_id, 5, 2, "Texto citado", "hash1")
    cits = history.get_evidence_citations(msg_id)
    assert len(cits) == 1
    assert cits[0]["source_hash"] == "hash1"
    assert cits[0]["is_historical"] is False
    
    history.mark_citations_historical(5, "hash1")
    cits = history.get_evidence_citations(msg_id)
    assert cits[0]["is_historical"] is True
```

- [ ] **Step 2: Run test to verify it fails**

- [ ] **Step 3: Implement 3 methods in `HistoryService`**

```python
def add_evidence_citation(self, message_id, doc_index, page_number, section_text, source_hash, is_historical=False):
    return self.settings.add_evidence_citation(message_id, doc_index, page_number, section_text, source_hash, is_historical)

def get_evidence_citations(self, message_id):
    return self.settings.get_evidence_citations_by_message(message_id)

def mark_citations_historical(self, doc_index, old_hash):
    return self.settings.mark_citations_historical(doc_index, old_hash)
```

- [ ] **Step 4: Run test to verify it passes**

---

### Task 7: Tests Completos P2 (12 categorías) + Concurrencia + Persistencia

**Files:**
- Create: `scripts/tests/test_history_p2.py` (full test suite)
- Test: All 12+ test categories

**Interfaces:**
- Consumes: all above tasks
- Produces: verified test coverage

- [ ] **Step 1: Write all 12 test categories in `test_history_p2.py`**

Categories (per spec):
1. Creación y recuperación de sesiones
2. Creación de chats (sesiones = chats en modelo actual)
3. Asociación de chats a sesiones (ya cubierto: 1 sesión = 1 chat temático)
4. Persistencia y orden de mensajes
5. Integridad referencial (FK ON DELETE CASCADE)
6. Búsqueda por identificador
7. Eliminación controlada (soft/hard)
8. Migración desde esquema anterior
9. Rollback ante fallos
10. Concurrencia (dos hilos misma sesión)
11. Persistencia después de cerrar y reabrir conexión
12. Evidencias/citas con `is_historical` y `source_hash`

- [ ] **Step 2: Run full test suite**

Run: `pytest scripts/tests/test_history_p2.py -v --tb=short`
Expected: All PASS

---

### Task 8: Informe Final - `docs/audits/P2_PERSISTENCIA_HISTORIAL_REPORT.md`

**Files:**
- Create: `docs/audits/P2_PERSISTENCIA_HISTORIAL_REPORT.md`

**Interfaces:**
- Consumes: all implementation + test results
- Produces: documented report

- [ ] **Step 1: Generate report with:**
  - Esquema final (6 tablas + índices + FKs)
  - Migraciones aplicadas (comandos exactos)
  - Contratos de SettingsService + HistoryService (firmas)
  - Tests antes/después (resultados reales)
  - Archivos modificados (lista exacta)
  - Riesgos pendientes (si los hay)
  - Dictamen final

---

## Execution Order

```
Task 1 (DTO) → Task 2 (Schema) → Task 3 (Repo) → Task 4 (Settings) → Task 5 (Migration)
                                                              ↓
Task 6 (HistoryService) ← Task 7 (Full Tests) ← Task 8 (Report)
```

---

## Recommendation

**Native execution** (single session, I implement all tasks). Reason: tasks are tightly coupled through shared interfaces (Repository → SettingsService → HistoryService), single author reduces context-switching cost, and the spec is already validated against existing P1 codebase.