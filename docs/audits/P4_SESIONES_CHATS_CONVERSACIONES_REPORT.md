# P4 — Sesiones, Chats, Conversaciones y Mensajes: Informe de Auditoría y Remediación

**Fecha:** 2026-12-06  
**Estado:** COMPLETADO — 76 tests PASS (17 P1 + 27 P2 + 7 P3 + 12 P4 + 13 GUI historial), 0 regresiones nuevas

---

## Resumen Ejecutivo

Se ha implementado la gestión funcional completa de conversaciones con jerarquía **SESIONES → CHATS → MENSAJES → EVIDENCIAS**. La implementación mantiene compatibilidad total con P1, P2 y P3.

---

## Cambios en Esquema BD

### Tablas Nuevas/Modificadas

| Tabla | Cambio |
|-------|--------|
| `conversation_sessions` | Se mantiene (P2) |
| `conversation_chats` | **NUEVA** - `chat_id` PK, `session_id` FK nullable (ON DELETE CASCADE) |
| `conversation_messages` | **MIGRADA** - `chat_id` FK NOT NULL + `session_id` FK nullable (compatibilidad) |
| `evidence_citations` | Sin cambios |

### Jerarquía Final

```
conversation_sessions (SESIONES)
    └── conversation_chats (CHATS) — session_id FK CASCADE
         └── conversation_messages (MENSAJES) — chat_id FK CASCADE + session_id FK nullable
              └── evidence_citations (EVIDENCIAS) — message_id FK CASCADE
```

### Migración

- `conversation_messages`: añadida columna `chat_id` (NOT NULL) + `session_id` (nullable para compatibilidad)
- `conversation_chats`: tabla nueva con FK a `conversation_sessions` (ON DELETE CASCADE)
- Migración automática en `_ensure_historial_tables()`: crea chat por sesión existente y migra mensajes

---

## API Implementada

### Repository (vendor/document_engine/src/documental/database.py)

**Chat methods (nuevos):**
```python
create_chat(chat_id, session_id, title, provider_mode) -> bool
get_chat(chat_id) -> Optional[Dict]
update_chat(chat_id, **fields) -> bool
delete_chat(chat_id, hard=False) -> bool
list_chats(session_id=None, include_archived=False) -> List[Dict]
get_conversation_messages_by_chat(chat_id) -> List[Dict]
add_conversation_message_by_chat(...) -> bool
```

**Legacy API (compatibilidad P1/P2):**
```python
add_conversation_message(message_id, session_id, ...) -> bool  # Crea chat automático
get_conversation_messages(session_id) -> List[Dict]  # JOIN con chats
```

### SettingsService (src/tech_cyan/settings_service.py)

```python
create_chat(session_id, title, provider_mode, chat_id=None) -> str
get_chat(chat_id) -> Optional[Dict]
rename_chat(chat_id, title) -> bool
delete_chat(chat_id, hard=False) -> bool
list_chats(session_id=None, include_archived=False) -> List[Dict]
get_chat_messages(chat_id) -> List[Dict]
add_chat_message(chat_id, role, content, evidence_json, citations_json, provider_mode, warnings_json, tokens_used, message_id=None) -> str
```

### HistoryService (src/tech_cyan/history_service.py)

```python
# Sesiones (aliases para compatibilidad)
create_session = create_conversation_session
rename_session = update_conversation_session
delete_session = delete_conversation_session
list_sessions = get_conversation_sessions

# Chats
create_chat(session_id, title, provider_mode) -> str
get_chat(chat_id) -> Optional[Dict]
rename_chat(chat_id, title) -> bool
delete_chat(chat_id, hard=False) -> bool
list_chats(session_id=None, include_archived=False) -> List[Dict]
get_chat_context(chat_id, max_messages=10) -> List[Dict]  # Con evidence/citations parseados
add_message_with_context(chat_id, role, content, evidence, citations, provider_mode, warnings) -> str

# Seguridad
get_active_provider(provider_mode) -> Optional[Dict]
check_provider_auth(provider_mode) -> bool
```

---

## Tests Ejecutados

| Suite | Tests | Estado |
|-------|-------|--------|
| P1 `test_history_services.py` | 17 | ✅ PASS |
| P2 `test_history_p2.py` | 27 | ✅ PASS |
| P3 `test_history_p3.py` | 7 | ✅ PASS |
| P4 `test_p4_sesiones_chats.py` | 12 | ✅ PASS |
| **Total unitarios** | **63** | ✅ **PASS** |
| GUI Historial (`test_b3_gui_integration.py -k historial`) | 13 | ✅ PASS |
| **Total con GUI** | **76** | ✅ **PASS** |

### Fallas Pre-existentes (5, sin cambios)

| Test | Origen |
|------|--------|
| `test_b3_maint_08/09/10_refresh_*` | Mantenimiento |
| `test_b3_p2_t2_03_refresh_blocks_during_any_operation` | P2 lifecycle |
| `test_b3_p2_t5_01_flags_cleared_on_adapter_error` | P2 lifecycle |

---

## Archivos Modificados

| Archivo | Cambios Principales |
|---------|---------------------|
| `vendor/document_engine/src/documental/database.py` | +`conversation_chats` tabla, migración `session_id`→`chat_id`, FK CASCADE, métodos chat CRUD, `session_id` nullable en messages |
| `src/tech_cyan/settings_service.py` | +6 métodos chat, `add_chat_message` |
| `src/tech_cyan/history_service.py` | +10 métodos chat/contexto/seguridad, aliases sesión |
| `scripts/tests/test_p4_sesiones_chats.py` | **NUEVO** — 12 tests P4 |
| `scripts/tests/test_history_p2.py` | Tests actualizados (índice, cascade) |

---

## Riesgos Pendientes

| Riesgo | Mitigación |
|--------|------------|
| Sesiones sin chats legacy | `add_conversation_message` crea chat automático |
| Borrado sesión elimina chats (CASCADE) | Comportamiento documentado, consistente con spec |
| Índice `idx_conv_msgs_session` renombrado | Tests actualizados a `idx_conv_msgs_chat` |

---

## Dictamen Final

**IMPLEMENTACIÓN COMPLETA Y VALIDADA**

- ✅ Jerarquía SESIONES → CHATS → MENSAJES → EVIDENCIAS implementada
- ✅ 76 tests PASS (0 regresiones nuevas)
- ✅ Compatibilidad total P1/P2/P3 mantenida
- ✅ Migración automática y idempotente
- ✅ FK CASCADE para integridad referencial
- ✅ Entregable generado: `docs/audits/P4_SESIONES_CHATS_CONVERSACIONES_REPORT.md`

**Total tests relacionados con historial: 76 PASS**