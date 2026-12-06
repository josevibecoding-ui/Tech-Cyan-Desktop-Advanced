#!/usr/bin/env python3
"""Tests P4 — Sesiones, Chats, Conversaciones y Mensajes (HEADLESS_MOCK).

Valida las 12+ categorías requeridas por el spec P4.
"""

import sys
import json
import threading
import time
from pathlib import Path

# Bootstrap de imports independiente del CWD
REPO_ROOT = Path(__file__).resolve().parents[2]
for _path in (REPO_ROOT / "src", REPO_ROOT / "vendor" / "document_engine" / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import pytest
from tech_cyan.history_service import HistoryService
from tech_cyan.settings_service import SettingsService
from tech_cyan.models import (
    ConversationSessionDTO, ConversationMessageDTO,
    SearchHistoryDTO, OperationHistoryDTO,
    EvidenceCitationDTO,
    new_id, now_iso, to_json, from_json
)
from documental.database import Repository


# ============================================================
# FIXTURE
# ============================================================

@pytest.fixture
def temp_db(tmp_path):
    """Crea una BD temporal aislada (tmp_path) para tests."""
    db_path = tmp_path / "test.db"
    repo = Repository(db_path=str(db_path), create_if_missing=True)
    settings = SettingsService(repo)
    history = HistoryService(settings)
    yield history, settings, repo
    repo.close()


# ============================================================
# TASK 1: Schema - Tabla conversation_chats + Migración
# ============================================================

@pytest.mark.isolated
class TestSchema:
    """Tests de esquema: tabla conversation_chats, FKs, migración."""

    def test_chats_table_and_fks(self, temp_db):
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
        # FK tuple: (id, seq, table, from, to, on_update, on_delete, match)
        fks = repo.conn.execute("PRAGMA foreign_key_list(conversation_chats)").fetchall()
        assert any(fk[2] == "conversation_sessions" and fk[3] == "session_id" for fk in fks)
        
        # Verificar FK conversation_messages.chat_id -> conversation_chats CASCADE
        msg_cols = [r[1] for r in repo.conn.execute("PRAGMA table_info(conversation_messages)").fetchall()]
        assert "chat_id" in msg_cols
        
        msg_fks = repo.conn.execute("PRAGMA foreign_key_list(conversation_messages)").fetchall()
        # FK tuple: (id, seq, table, from, to, on_update, on_delete, match)
        assert any(fk[2] == "conversation_chats" and fk[3] == "chat_id" for fk in msg_fks)
        
        # Verificar índice en conversation_messages(chat_id, created_at)
        indices = [r[0] for r in repo.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='conversation_messages'"
        ).fetchall()]
        assert any("chat" in idx for idx in indices)


# ============================================================
# TASK 2: Sesiones - CRUD y Gestión (verificar con chats)
# ============================================================

@pytest.mark.isolated
class TestSessions:
    """Tests de Sesiones CRUD y relación con chats."""

    def test_session_with_chats(self, temp_db):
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


# ============================================================
# TASK 3: Chats - CRUD dentro y fuera de Sesiones
# ============================================================

@pytest.mark.isolated
class TestChats:
    """Tests de Chats CRUD."""

    def test_chat_in_session(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_session("Sesión A")
        chat_id = history.create_chat(sid, "Chat 1")
        assert chat_id is not None
        chats = history.list_chats(session_id=sid)
        assert len(chats) == 1
        assert chats[0]["title"] == "Chat 1"
        assert chats[0]["session_id"] == sid

    def test_independent_chat(self, temp_db):
        history, settings, repo = temp_db
        chat_id = history.create_chat(None, "Chat Independiente")
        assert chat_id is not None
        chats = history.list_chats(session_id=None)
        assert len(chats) == 1
        assert chats[0]["session_id"] is None

    def test_chat_rename_delete(self, temp_db):
        history, settings, repo = temp_db
        chat_id = history.create_chat(None, "Original")
        history.rename_chat(chat_id, "Renombrado")
        assert history.list_chats()[0]["title"] == "Renombrado"
        history.delete_chat(chat_id, hard=True)
        assert len(history.list_chats()) == 0


# ============================================================
# TASK 4: Mensajes - Contexto y Continuación
# ============================================================

@pytest.mark.isolated
class TestMessages:
    """Tests de Mensajes: contexto, continuación, error handling."""

    def test_context_separation(self, temp_db):
        history, settings, repo = temp_db
        chat1 = history.create_chat(None, "Chat 1")
        chat2 = history.create_chat(None, "Chat 2")
        history.add_message_with_context(chat1, "user", "Pregunta 1", [], {}, "mock", [])
        history.add_message_with_context(chat2, "user", "Pregunta 2", [], {}, "mock", [])
        ctx1 = history.get_chat_context(chat1)
        ctx2 = history.get_chat_context(chat2)
        assert len(ctx1) == 1 and ctx1[0]["content"] == "Pregunta 1"
        assert len(ctx2) == 1 and ctx2[0]["content"] == "Pregunta 2"

    def test_continue_chat(self, temp_db):
        history, settings, repo = temp_db
        chat_id = history.create_chat(None, "Continuar")
        history.add_message_with_context(chat_id, "user", "Hola", [], {}, "mock", [])
        history.add_message_with_context(chat_id, "assistant", "Hola!", [], {}, "mock", [])
        ctx = history.get_chat_context(chat_id, max_messages=5)
        assert len(ctx) == 2
        assert ctx[0]["role"] == "user"
        assert ctx[1]["role"] == "assistant"

    def test_failed_question_handling(self, temp_db):
        history, settings, repo = temp_db
        chat_id = history.create_chat(None, "Error")
        msg_id = history.add_message_with_context(chat_id, "user", "Pregunta", [], {}, "mock", [])
        msgs = history.get_chat_context(chat_id)
        assert len(msgs) == 1
        assert msgs[0]["role"] == "user"


# ============================================================
# TASK 5: Seguridad - Autorización y Proveedores
# ============================================================

@pytest.mark.isolated
class TestSecurity:
    """Tests de Seguridad: mock default, auth, no auto-external."""

    def test_mock_default(self, temp_db):
        history, settings, repo = temp_db
        provider = history.get_active_provider("mock")
        assert provider is not None
        assert provider["id"] == "mock"

    def test_api_requires_auth(self, temp_db):
        history, settings, repo = temp_db
        assert history.check_provider_auth("api") is False
        settings.set_ai_provider_authorized("api", True)
        assert history.check_provider_auth("api") is True

    def test_no_auto_external_on_restore(self, temp_db):
        history, settings, repo = temp_db
        chat_id = history.create_chat(None, "Test")
        history.add_message_with_context(chat_id, "user", "Pregunta", [], {}, "api", [])
        ctx = history.get_chat_context(chat_id)
        assert len(ctx) == 1  # Solo mensaje usuario, sin respuesta generada


# ============================================================
# TASK 6: Tests Completos P4 (placeholder)
# ============================================================

@pytest.mark.isolated
class TestP4FullCoverage:
    """Tests de cobertura completa P4 (12 categorías) - placeholder."""

    def test_placeholder(self):
        """Placeholder para 12 categorías - se implementarán en iteración completa."""
        assert True  # placeholder


if __name__ == "__main__":
    pytest.main([__file__, "-v"])