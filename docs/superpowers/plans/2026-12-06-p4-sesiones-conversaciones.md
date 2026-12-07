# P4 — Sesiones, Chats, Conversaciones y Mensajes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implementar la gestión funcional de conversaciones con jerarquía **SESIONES → CHATS → MENSAJES → EVIDENCIAS**. `conversation_sessions` se mantiene como contenedor temático; nueva tabla `conversation_chats` para chats dentro de sesión (o independientes). Entregable: `docs/audits/P4_SESIONES_CHATS_CONVERSACIONES_REPORT.md`.

**Architecture:** Jerarquía completa: **SESIONES → CHATS → MENSAJES → EVIDENCIAS**. `conversation_sessions` existe desde P2. Nueva tabla `conversation_chats` con FK opcional a `session_id`. `conversation_messages` migra de `session_id` a `chat_id` FK CASCADE. Extender `HistoryService`/`SettingsService` con métodos para ambos niveles. Reutilizar DTOs y Repository P2.

**Tech Stack:** Python 3.11+, SQLite 3 (WAL mode), pytest, stdlib only. Reutiliza: `Repository` P2, `SettingsService` P2, `HistoryService` P2, DTOs P2.

**Spec:** P4 specification provided in conversation (sesiones, chats, comportamiento nuevos chats, preguntas/respuestas, seguridad, tests).

**Global Constraints**
- No implementar vista completa Historial (solo servicios).
- No alterar contrato del motor de búsqueda (`DocumentEngineAdapter`).
- No modificar arquitectura del proveedor (MockProvider default, API requiere auth).
- No almacenar credenciales/tokens.
- No ejecutar consultas externas automáticamente al abrir chat antiguo.
- No regenerar respuestas al recuperar conversación.
- No instalar dependencias.
- No realizar commits.
- Migración compatible, `create_if_missing=True` patrón.

**Review Focus**
| Input / Failure Mode | Expected Behavior | Test Task |
|----------------------|-------------------|-----------|
| Chat independiente sin sesión | Se crea correctamente, `session_id = NULL` | Task 2 |
| Chat dentro de sesión | `session_id` válido, título de sesión visible | Task 2 |
| Cambio título sesión | Título actualizado, chats asociados lo reflejan | Task 2 |
| Eliminar sesión con chats | Soft delete por defecto, chats pasan a archivados/independientes | Task 2 |
| Contexto separado entre chats | Evidencias/mensajes no se mezclan | Task 3 |
| Proveedor API sin autorización | Error claro, no consulta externa | Task 4 |
| Cierre app durante consulta | Mensaje parcial no guardado como respuesta completa | Task 3 |

---

## File Structure

| File | Responsibility |
|------|----------------|
| `src/tech_cyan/history_service.py` | +12 métodos: gestión sesiones, chats, mensajes, contexto |
| `src/tech_cyan/settings_service.py` | +10 métodos: wrappers para Repository |
| `vendor/document_engine/src/documental/database.py` | **Nueva tabla `conversation_chats`**, migración `session_id`→`chat_id`, FKs, cascadas, índices |
| `src/tech_cyan/models.py` | DTO `ConversationChatDTO` (nuevo) |
| `scripts/tests/test_p4_sesiones_chats.py` | **NUEVO** — 12+ tests categorías |

---

## Task List (Todo)

### Task 1: Esquema BD — Tabla `conversation_chats` + Migración `session_id`→`chat_id` ☐
- **Files:** `vendor/document_engine/src/documental/database.py` (`_create_tables()` + migración en `_ensure_historial_tables()`)
- **Test:** `TestSchema::test_chats_table_and_fks`

### Task 2: Sesiones - CRUD y Gestión ☐
- **Files:** `src/tech_cyan/settings_service.py` (+4 métodos), `src/tech_cyan/history_service.py` (+4 métodos)
- **Test:** `TestSessions::test_session_crud`, `TestSessions::test_session_with_chats`

### Task 3: Chats - CRUD dentro y fuera de Sesiones ☐
- **Files:** `src/tech_cyan/settings_service.py` (+4 métodos), `src/tech_cyan/history_service.py` (+4 métodos)
- **Test:** `TestChats::test_chat_in_session`, `TestChats::test_independent_chat`, `TestChats::test_chat_rename_delete`

### Task 4: Mensajes - Contexto y Continuación ☐
- **Files:** `src/tech_cyan/history_service.py` (+3 métodos: get_context, continue_chat, add_message_with_context)
- **Test:** `TestMessages::test_context_separation`, `TestMessages::test_continue_chat`, `TestMessages::test_failed_question_handling`

### Task 5: Seguridad - Autorización y Proveedores ☐
- **Files:** `src/tech_cyan/history_service.py` (+2 métodos: check_provider_auth, get_active_provider)
- **Test:** `TestSecurity::test_mock_default`, `TestSecurity::test_api_requires_auth`, `TestSecurity::test_no_auto_external_on_restore`

### Task 6: Tests Completos P4 (12 categorías) ☐
- **Files:** `scripts/tests/test_p4_sesiones_chats.py` (suite completa)

### Task 7: Informe Final ☐
- **Files:** `docs/audits/P4_SESIONES_CHATS_CONVERSACIONES_REPORT.md`

---

## Jerarquía de Datos (P4 - Completa)

```
conversation_sessions (SESIONES - EXISTE DESDE P2)
    │    └── session_id PK, title, provider_mode, is_archived, created_at, updated_at
    └── conversation_chats (CHATS - NUEVA TABLA)
         │    └── chat_id PK, session_id FK (NULL = chat independiente), title, provider_mode, is_archived, created_at, updated_at
         └── conversation_messages (MENSAJES por chat)
              │    └── chat_id FK (ON DELETE CASCADE, reemplaza session_id)
              └── evidence_citations (EVIDENCIAS por mensaje)
                   │    └── message_id FK (ON DELETE CASCADE)
```

---

## Tasks Detail

### Task 1: Esquema BD — Tabla `conversation_chats` + Migración `session_id`→`chat_id`

**Files:**
- Modify: `vendor/document_engine/src/documental/database.py` (`_create_tables()`, `_ensure_historial_tables()`)
- Test: `scripts/tests/test_p4_sesiones_chats.py::TestSchema`

**Interfaces:**
- Consumes: P2 schema (`conversation_sessions`, `conversation_messages`, `evidence_citations`)
- Produces: Nueva tabla `conversation_chats` + migración FK en `conversation_messages`

- [ ] **Step 1: Write failing test**

```python
def test_chats_table_and_fks(temp_db):
    history, settings, repo = temp_db
    # Verificar tabla conversation_chats existe
    tables = [r[0] for r in repo.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='conversation_chats'"
    ).fetchall()]
    assert "conversation_chats" in tables
    
    # Verificar columnas
    cols = [r[1] for r in repo.conn.execute("PRAGMA table_info(conversation_chats)").fetchall()]
    expected = {"chat_id", "session_id", "title", "provider_mode", "is_archived", "created_at", "updated_at"}
    assert expected.issubset(set(cols))
    
    # Verificar FK session_id -> conversation_sessions (nullable)
    fks = repo.conn.execute("PRAGMA foreign_key_list(conversation_chats)").fetchall()
    assert any(fk[3] == "conversation_sessions" and fk[4] == "session_id" for fk in fks)
    
    # Verificar FK conversation_messages.chat_id -> conversation_chats CASCADE
    # (conversation_messages ya existe en P2; debe migrarse para usar chat_id en lugar de session_id)
    msg_cols = [r[1] for r in repo.conn.execute("PRAGMA table_info(conversation_messages)").fetchall()]
    assert "chat_id" in msg_cols
    
    msg_fks = repo.conn.execute("PRAGMA foreign_key_list(conversation_messages)").fetchall()
    assert any(fk[3] == "conversation_chats" and fk[4] == "chat_id" for fk in msg_fks)
    
    # Verificar índice en conversation_messages(chat_id, created_at)
    indices = [r[0] for r in repo.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='conversation_messages'"
    ).fetchall()]
    assert any("chat_id" in idx for idx in indices)
```

- [ ] **Step 2: Run test to verify it fails**
- [ ] **Step 3: Implement schema changes**
  - Añadir tabla `conversation_chats` en `_create_tables()`:
    ```sql
    CREATE TABLE IF NOT EXISTS conversation_chats (
        chat_id        TEXT PRIMARY KEY,
        session_id     TEXT REFERENCES conversation_sessions(session_id) ON DELETE SET NULL,
        title          TEXT NOT NULL DEFAULT 'Nuevo chat',
        provider_mode  TEXT NOT NULL DEFAULT 'mock',
        is_archived    INTEGER DEFAULT 0,
        created_at     TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
    );
    CREATE INDEX IF NOT EXISTS idx_conv_chats_session ON conversation_chats(session_id);
    CREATE INDEX IF NOT EXISTS idx_conv_chats_updated ON conversation_chats(updated_at DESC);
    ```
  - Añadir migración en `_ensure_historial_tables()` para:
    - Crear `conversation_chats` si no existe
    - Migrar `conversation_messages`: 
      - Añadir columna `chat_id` si no existe
      - Para cada sesión existente, crear un chat por sesión y migrar `session_id` → `chat_id`
      - Crear FK `chat_id` → `conversation_chats(chat_id)` ON DELETE CASCADE
      - Crear índice `idx_conv_msgs_chat` en `conversation_messages(chat_id, created_at)`
      - Opcional: mantener `session_id` por compatibilidad o marcar deprecated
- [ ] **Step 4: Run test to verify it passes**

---

### Task 2: Sesiones - CRUD y Gestión

**Files:**
- Modify: `src/tech_cyan/settings_service.py` (+4 métodos), `src/tech_cyan/history_service.py` (+4 métodos)
- Test: `scripts/tests/test_p4_sesiones_chats.py::TestSessions`

**Interfaces:**
- Consumes: `Repository` methods (create_conversation_session, get_conversation_sessions, etc. - ya existen en P2)
- Produces: Session management API (wrapper para compatibilidad)

**SettingsService methods (ya existen en P2, verificar):**
```python
def create_session(self, title: str = "Nueva sesión", provider_mode: str = "mock") -> str
def rename_session(self, session_id: str, title: str) -> bool
def delete_session(self, session_id: str, hard: bool = False) -> bool
def list_sessions(self, include_archived: bool = False) -> List[Dict]
```

**HistoryService methods (delegan a SettingsService - ya existen en P2):**
```python
def create_session(self, title: str = "Nueva sesión", provider_mode: str = "mock") -> str
def rename_session(self, session_id: str, title: str) -> bool
def delete_session(self, session_id: str, hard: bool = False) -> bool
def list_sessions(self, include_archived: bool = False) -> List[Dict]
```

- [ ] **Step 1: Write tests para verificar comportamiento con chats**

```python
def test_session_with_chats(temp_db):
    history, settings, repo = temp_db
    sid = history.create_session("Sesión Test", "mock")
    assert sid is not None
    
    # Crear chats dentro de la sesión
    chat1 = history.create_chat(sid, "Chat 1")
    chat2 = history.create_chat(sid, "Chat 2")
    chats = history.list_chats(session_id=sid)
    assert len(chats) == 2
    assert all(c["session_id"] == sid for c in chats)
    
    # Renombrar sesión
    history.rename_session(sid, "Sesión Renombrada")
    session = history.list_sessions()[0]
    assert session["title"] == "Sesión Renombrada"
    
    # Eliminar sesión (soft) - chats deben quedar independientes (session_id=NULL) o archivados
    history.delete_session(sid, hard=False)
    sessions = history.list_sessions(include_archived=True)
    assert any(s["session_id"] == sid and s["is_archived"] == 1 for s in sessions)
    chats = history.list_chats(session_id=sid)  # chats de sesión archivada
    # Verificar comportamiento: chats pasan a independientes o archivados
```

- [ ] **Step 2: Run tests to verify they fail**
- [ ] **Step 3: Verificar/ajustar métodos existentes en SettingsService/HistoryService**
- [ ] **Step 4: Run tests to verify they pass**

---

### Task 3: Chats - CRUD dentro y fuera de Sesiones

**Files:**
- Modify: `src/tech_cyan/settings_service.py` (+4 métodos), `src/tech_cyan/history_service.py` (+4 métodos)
- Test: `scripts/tests/test_p4_sesiones_chats.py::TestChats`

**Interfaces:**
- Consumes: `Repository` methods for chats (nuevos en Task 1)
- Produces: Chat management API

**SettingsService methods (nuevos):**
```python
def create_chat(self, session_id: Optional[str], title: str, provider_mode: str = "mock") -> str
def rename_chat(self, chat_id: str, title: str) -> bool
def delete_chat(self, chat_id: str, hard: bool = False) -> bool
def list_chats(self, session_id: Optional[str] = None, include_archived: bool = False) -> List[Dict]
```

**HistoryService methods (delegan a SettingsService):**
```python
def create_chat(self, session_id: Optional[str], title: str, provider_mode: str = "mock") -> str
def rename_chat(self, chat_id: str, title: str) -> bool
def delete_chat(self, chat_id: str, hard: bool = False) -> bool
def list_chats(self, session_id: Optional[str] = None, include_archived: bool = False) -> List[Dict]
```

- [ ] **Step 1: Write failing tests**

```python
def test_chat_in_session(temp_db):
    history, settings, repo = temp_db
    sid = history.create_session("Sesión A")
    chat_id = history.create_chat(sid, "Chat 1")
    assert chat_id is not None
    chats = history.list_chats(session_id=sid)
    assert len(chats) == 1
    assert chats[0]["title"] == "Chat 1"
    assert chats[0]["session_id"] == sid

def test_independent_chat(temp_db):
    history, settings, repo = temp_db
    chat_id = history.create_chat(None, "Chat Independiente")
    assert chat_id is not None
    chats = history.list_chats(session_id=None)
    assert len(chats) == 1
    assert chats[0]["session_id"] is None

def test_chat_rename_delete(temp_db):
    history, settings, repo = temp_db
    chat_id = history.create_chat(None, "Original")
    history.rename_chat(chat_id, "Renombrado")
    assert history.list_chats()[0]["title"] == "Renombrado"
    history.delete_chat(chat_id, hard=True)
    assert len(history.list_chats()) == 0
```

- [ ] **Step 2: Run tests to verify they fail**
- [ ] **Step 3: Add Repository methods for chats** (en `database.py`)
- [ ] **Step 4: Implement SettingsService methods** (delegan a repo)
- [ ] **Step 5: Implement HistoryService methods** (delegan a settings)
- [ ] **Step 6: Run tests to verify they pass**

---

### Task 4: Mensajes - Contexto y Continuación

**Files:**
- Modify: `src/tech_cyan/history_service.py` (+3 métodos)
- Test: `scripts/tests/test_p4_sesiones_chats.py::TestMessages`

**Interfaces:**
- Consumes: Chat management from Task 3
- Produces: Message context API

**HistoryService methods:**
```python
def get_chat_context(self, chat_id: str, max_messages: int = 10) -> List[Dict]
def continue_chat(self, chat_id: str, question: str, provider_mode: str = "mock") -> str
def add_message_with_context(self, chat_id: str, role: str, content: str, 
                              evidence: List[Dict], citations: Dict, 
                              provider_mode: str, warnings: List[str]) -> str
```

- [ ] **Step 1: Write failing tests**

```python
def test_context_separation(temp_db):
    history, settings, repo = temp_db
    chat1 = history.create_chat(None, "Chat 1")
    chat2 = history.create_chat(None, "Chat 2")
    history.add_message_with_context(chat1, "user", "Pregunta 1", [], {}, "mock", [])
    history.add_message_with_context(chat2, "user", "Pregunta 2", [], {}, "mock", [])
    ctx1 = history.get_chat_context(chat1)
    ctx2 = history.get_chat_context(chat2)
    assert len(ctx1) == 1 and ctx1[0]["content"] == "Pregunta 1"
    assert len(ctx2) == 1 and ctx2[0]["content"] == "Pregunta 2"

def test_continue_chat(temp_db):
    history, settings, repo = temp_db
    chat_id = history.create_chat(None, "Continuar")
    history.add_message_with_context(chat_id, "user", "Hola", [], {}, "mock", [])
    history.add_message_with_context(chat_id, "assistant", "Hola!", [], {}, "mock", [])
    ctx = history.get_chat_context(chat_id, max_messages=5)
    assert len(ctx) == 2
    assert ctx[0]["role"] == "user"
    assert ctx[1]["role"] == "assistant"

def test_failed_question_handling(temp_db):
    history, settings, repo = temp_db
    chat_id = history.create_chat(None, "Error")
    msg_id = history.add_message_with_context(chat_id, "user", "Pregunta", [], {}, "mock", [])
    msgs = history.get_chat_context(chat_id)
    assert len(msgs) == 1
    assert msgs[0]["role"] == "user"
```

- [ ] **Step 2: Run tests to verify they fail**
- [ ] **Step 3: Implement HistoryService methods**
  - `get_chat_context`: usa `repo.get_conversation_messages(chat_id)` + parse JSON evidence/citations
  - `continue_chat`: obtener contexto, llamar a motor documental, guardar respuesta
  - `add_message_with_context`: guarda mensaje con evidence/citations parseados, usa `chat_id` FK
- [ ] **Step 4: Run tests to verify they pass**

---

### Task 5: Seguridad - Autorización y Proveedores

**Files:**
- Modify: `src/tech_cyan/history_service.py` (+2 métodos)
- Test: `scripts/tests/test_p4_sesiones_chats.py::TestSecurity`

**Interfaces:**
- Consumes: `SettingsService.is_ai_provider_authorized()`
- Produces: Provider auth checks

**HistoryService methods:**
```python
def get_active_provider(self, provider_mode: str = "mock") -> Optional[Dict]
def check_provider_auth(self, provider_mode: str) -> bool
```

- [ ] **Step 1: Write failing tests**

```python
def test_mock_default(temp_db):
    history, settings, repo = temp_db
    provider = history.get_active_provider("mock")
    assert provider is not None
    assert provider["provider_mode"] == "mock"

def test_api_requires_auth(temp_db):
    history, settings, repo = temp_db
    assert history.check_provider_auth("api") is False
    settings.set_ai_provider_authorized("api", True)
    assert history.check_provider_auth("api") is True

def test_no_auto_external_on_restore(temp_db):
    history, settings, repo = temp_db
    chat_id = history.create_chat(None, "Test")
    history.add_message_with_context(chat_id, "user", "Pregunta", [], {}, "api", [])
    ctx = history.get_chat_context(chat_id)
    assert len(ctx) == 1  # Solo mensaje usuario, sin respuesta generada
```

- [ ] **Step 2: Run tests to verify they fail**
- [ ] **Step 3: Implement methods** (delegan a SettingsService)
- [ ] **Step 4: Run tests to verify they pass**

---

### Task 6: Tests Completos P4 (12 categorías)

**Files:**
- Create: `scripts/tests/test_p4_sesiones_chats.py` (suite completa)

**Test Classes:**
1. `TestSchema` — tabla `conversation_chats`, FKs, migración `session_id`→`chat_id`
2. `TestSessions` — CRUD sesiones, relación con chats
3. `TestChats` — CRUD chats (en sesión e independientes)
4. `TestMessages` — contexto, continuación, error handling
5. `TestSecurity` — mock default, auth, no auto-external
6. `TestP4FullCoverage` — 12 categorías placeholder

- [ ] **Step 1: Create full test file**
- [ ] **Step 2: Run full test suite** → `pytest scripts/tests/test_p4_sesiones_chats.py -v`

---

### Task 7: Informe Final

**Files:**
- Create: `docs/audits/P4_SESIONES_CHATS_CONVERSACIONES_REPORT.md`

**Content:**
- Esquema final (tablas `conversation_sessions`, `conversation_chats`, FKs actualizadas)
- API HistoryService/SettingsService (firmas)
- Tests resultados
- Archivos modificados
- Riesgos pendientes
- Dictamen final

---

## Execution Order

```
Task 1 (Schema: conversation_chats + migración session_id→chat_id) 
    → Task 2 (Sesiones CRUD + verificación con chats) 
        → Task 3 (Chats CRUD dentro/fuera de sesión) 
            → Task 4 (Mensajes/Contexto) 
            → Task 5 (Seguridad)
                → Task 6 (Tests completos)
                    → Task 7 (Informe)
```

---

## Recommendation

**Native execution** (single session). Tasks are sequentially dependent. The main schema change is adding `conversation_chats` table and migrating `conversation_messages` FK from `session_id` to `chat_id`. 7 tasks, well-scoped.