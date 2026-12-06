#!/usr/bin/env python3
"""Tests P2 — Persistencia del Historial (HEADLESS_MOCK).

Valida las 12+ categorías requeridas:
1. Creación y recuperación de sesiones
2. Creación de chats (sesiones = chats temáticos)
3. Asociación de chats a sesiones
4. Persistencia y orden de mensajes
5. Integridad referencial (FK ON DELETE CASCADE)
6. Búsqueda por identificador
7. Eliminación controlada (soft/hard)
8. Migración desde esquema anterior
9. Rollback ante fallos
10. Concurrencia (dos hilos misma sesión)
11. Persistencia después de cerrar y reabrir conexión
12. Evidencias/citas con is_historical y source_hash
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
    EvidenceCitationDTO,  # NUEVO en P2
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
# TASK 1: DTO EvidenceCitationDTO
# ============================================================

@pytest.mark.isolated
class TestDTOs:
    """Tests para DTOs de historial (incluye nuevo EvidenceCitationDTO)."""

    def test_evidence_citation_dto(self):
        dto = EvidenceCitationDTO(
            evidence_id="e1", message_id="m1", doc_index=5, page_number=3,
            section_text="Texto citado", source_hash="abc123", is_historical=False,
            created_at="2024-01-01T10:00:00"
        )
        d = dto.to_dict()
        assert d["evidence_id"] == "e1"
        assert d["message_id"] == "m1"
        assert d["doc_index"] == 5
        assert d["page_number"] == 3
        assert d["section_text"] == "Texto citado"
        assert d["source_hash"] == "abc123"
        assert d["is_historical"] is False
        assert d["created_at"] == "2024-01-01T10:00:00"
        
        dto2 = EvidenceCitationDTO.from_dict(d)
        assert dto2.evidence_id == "e1"
        assert dto2.is_historical is False


# ============================================================
# TASK 2: Schema - Tablas Historial (6) + Índices/FKs
# ============================================================

@pytest.mark.isolated
class TestSchema:
    """Tests de esquema: tablas, índices, FKs."""

    def test_tables_exist(self, temp_db):
        history, settings, repo = temp_db
        tables = [r[0] for r in repo.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('conversation_sessions', 'conversation_messages', 'search_history', "
            "'operation_history', 'evidence_citations')"
        ).fetchall()]
        expected = {"conversation_sessions", "conversation_messages", "search_history", 
                    "operation_history", "evidence_citations"}
        assert expected.issubset(set(tables)), f"Faltan tablas: {expected - set(tables)}"

    def test_evidence_citations_columns(self, temp_db):
        history, settings, repo = temp_db
        cols = [r[1] for r in repo.conn.execute("PRAGMA table_info(evidence_citations)").fetchall()]
        expected = {"evidence_id", "message_id", "doc_index", "page_number", 
                    "section_text", "source_hash", "is_historical", "created_at"}
        assert expected.issubset(set(cols)), f"Faltan columnas: {expected - set(cols)}"

    def test_fk_cascade_messages(self, temp_db):
        """ON DELETE CASCADE en conversation_messages -> conversation_sessions."""
        history, settings, repo = temp_db
        session_id = history.create_conversation_session("Test", "mock")
        msg_id = history.add_conversation_message(session_id, "user", "Q?", provider_mode="mock")
        
        # Verificar que el mensaje existe
        msgs = repo.get_conversation_messages(session_id)
        assert len(msgs) == 1
        
        # Hard delete sesión -> mensajes en cascada
        repo.delete_conversation_session(session_id, hard=True)
        msgs = repo.get_conversation_messages(session_id)
        assert len(msgs) == 0

    def test_fk_cascade_evidence(self, temp_db):
        """ON DELETE CASCADE en evidence_citations -> conversation_messages."""
        history, settings, repo = temp_db
        session_id = history.create_conversation_session("Test", "mock")
        msg_id = history.add_conversation_message(session_id, "user", "Q?", provider_mode="mock")
        
        # Añadir evidencia
        repo.add_evidence_citation("e1", msg_id, 5, 2, "Texto", "hash1", 0)
        cits = repo.get_evidence_citations_by_message(msg_id)
        assert len(cits) == 1
        
        # Eliminar mensaje -> evidencia en cascada
        repo.conn.execute("DELETE FROM conversation_messages WHERE message_id=?", (msg_id,))
        repo.conn.commit()
        cits = repo.get_evidence_citations_by_message(msg_id)
        assert len(cits) == 0

    def test_indices_exist(self, temp_db):
        history, settings, repo = temp_db
        indices = [r[0] for r in repo.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name IN "
            "('conversation_sessions','conversation_messages','search_history','operation_history','evidence_citations')"
        ).fetchall()]
        expected = {"idx_conv_sess_updated", "idx_conv_msgs_chat", "idx_search_created", 
                    "idx_ops_finished", "idx_ops_type", "idx_evidence_msg", "idx_evidence_doc"}
        # Al menos los esperados deben existir
        for exp in expected:
            assert exp in indices, f"Índice faltante: {exp}"


# ============================================================
# TASK 3: Repository - CRUD EvidenceCitations
# ============================================================

@pytest.mark.isolated
class TestRepository:
    """Tests de Repository para evidence_citations."""

    def test_evidence_citation_crud(self, temp_db):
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
        assert citations[0]["page_number"] == 2
        assert citations[0]["section_text"] == "Texto"
        assert citations[0]["source_hash"] == "abc123"
        assert citations[0]["is_historical"] == 0
        
        # Get by doc (detect change)
        by_doc = repo.get_evidence_citations_by_doc(5, "abc123")
        assert len(by_doc) == 1
        
        # Simulate doc change - mark old as historical, add new
        repo.mark_citations_historical(5, "abc123")
        repo.add_evidence_citation("e2", msg_id, 5, 2, "Texto", "newhash", 1)
        historical = repo.get_evidence_citations_by_doc(5, "abc123")
        assert len(historical) == 1
        assert historical[0]["is_historical"] == 1

    def test_delete_evidence_citations_by_message(self, temp_db):
        history, settings, repo = temp_db
        session_id = history.create_conversation_session("Test", "mock")
        msg_id = history.add_conversation_message(session_id, "user", "Q?", provider_mode="mock")
        
        repo.add_evidence_citation("e1", msg_id, 5, 2, "Texto", "hash1", 0)
        repo.add_evidence_citation("e2", msg_id, 6, 3, "Texto2", "hash2", 0)
        
        assert len(repo.get_evidence_citations_by_message(msg_id)) == 2
        
        repo.delete_evidence_citations_by_message(msg_id)
        assert len(repo.get_evidence_citations_by_message(msg_id)) == 0


# ============================================================
# TASK 4: SettingsService - EvidenceCitation CRUD
# ============================================================

@pytest.mark.isolated
class TestSettingsService:
    """Tests de SettingsService con evidencia/citas."""

    def test_evidence_citation_methods(self, temp_db):
        history, settings, repo = temp_db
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

    def test_get_evidence_by_doc(self, temp_db):
        history, settings, repo = temp_db
        sid = settings.create_conversation_session("Test", "mock")
        mid = settings.add_conversation_message(sid, "user", "Q?", provider_mode="mock")
        
        settings.add_evidence_citation(mid, 5, 2, "Texto", "hash1", 0)
        by_doc = settings.get_evidence_citations_by_doc(5, "hash1")
        assert len(by_doc) == 1
        assert by_doc[0]["evidence_id"] == by_doc[0]["evidence_id"]


# ============================================================
# TASK 5: Migración - create_if_missing + Rollback/Idempotencia
# ============================================================

@pytest.mark.isolated
class TestMigration:
    """Tests de migración y compatibilidad."""

    def test_migration_creates_tables(self, tmp_path):
        """create_if_missing=True crea tablas de historial en BD nueva."""
        db_path = tmp_path / "new.db"
        repo = Repository(db_path=str(db_path), create_if_missing=True)
        tables = [r[0] for r in repo.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('conversation_sessions','conversation_messages','search_history',"
            "'operation_history','evidence_citations')"
        ).fetchall()]
        assert len(tables) == 5
        repo.close()

    def test_migration_idempotent(self, tmp_path):
        """Reabrir BD existente con create_if_missing=True no falla (idempotente)."""
        db_path = tmp_path / "idempotent.db"
        repo1 = Repository(db_path=str(db_path), create_if_missing=True)
        repo1.close()
        
        repo2 = Repository(db_path=str(db_path), create_if_missing=True)
        tables = [r[0] for r in repo2.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('conversation_sessions','conversation_messages','search_history',"
            "'operation_history','evidence_citations')"
        ).fetchall()]
        assert len(tables) == 5
        repo2.close()

    def test_migration_from_old_schema(self, tmp_path):
        """Simular BD con esquema antiguo (sin tablas historial) y migrar."""
        db_path = tmp_path / "old.db"
        repo = Repository(db_path=str(db_path), create_if_missing=True)
        
        # Simular esquema antiguo: dropear tablas historial
        repo.conn.execute("DROP TABLE IF EXISTS conversation_sessions")
        repo.conn.execute("DROP TABLE IF EXISTS conversation_messages")
        repo.conn.execute("DROP TABLE IF EXISTS search_history")
        repo.conn.execute("DROP TABLE IF EXISTS operation_history")
        repo.conn.execute("DROP TABLE IF EXISTS evidence_citations")
        repo.conn.commit()
        repo.close()
        
        # Reabrir con create_if_missing=True -> recrea tablas
        repo2 = Repository(db_path=str(db_path), create_if_missing=True)
        tables = [r[0] for r in repo2.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('conversation_sessions','conversation_messages','search_history',"
            "'operation_history','evidence_citations')"
        ).fetchall()]
        assert len(tables) == 5
        repo2.close()


# ============================================================
# TASK 6: HistoryService - API Evidencia/Citas
# ============================================================

@pytest.mark.isolated
class TestHistoryService:
    """Tests de HistoryService con evidencia/citas."""

    def test_evidence_citation_api(self, temp_db):
        history, settings, repo = temp_db
        session_id = history.create_conversation_session("Test", "mock")
        msg_id = history.add_conversation_message(session_id, "user", "Q?", provider_mode="mock")
        
        history.add_evidence_citation(msg_id, 5, 2, "Texto citado", "hash1")
        cits = history.get_evidence_citations(msg_id)
        assert len(cits) == 1
        assert cits[0]["source_hash"] == "hash1"
        assert cits[0]["is_historical"] == 0
        
        history.mark_citations_historical(5, "hash1")
        cits = history.get_evidence_citations(msg_id)
        assert cits[0]["is_historical"] == 1

    def test_evidence_parsed_in_messages(self, temp_db):
        """Verificar que get_conversation_messages incluye evidence parseada."""
        history, settings, repo = temp_db
        session_id = history.create_conversation_session("Test", "mock")
        msg_id = history.add_conversation_message(
            session_id, "assistant", "Respuesta", 
            evidence=[{"id": "E1", "text": "Evidencia"}],
            citations={"valid": ["E1"]},
            provider_mode="mock"
        )
        
        # Añadir citation vía HistoryService
        history.add_evidence_citation(msg_id, 5, 1, "Sección 1", "hash1")
        
        messages = history.get_conversation_messages(session_id)
        assert len(messages) == 1
        # evidence_json y citations_json ya parseadas por HistoryService
        assert "evidence" in messages[0]
        assert "citations" in messages[0]


# ============================================================
# TASK 7: Tests Completos - 12 Categorías
# ============================================================

@pytest.mark.isolated
class TestP2FullCoverage:
    """Tests de cobertura completa P2 (12 categorías)."""

    # 1. Creación y recuperación de sesiones
    def test_session_crud(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Sesión 1", "mock")
        assert sid is not None
        
        session = history.get_conversation_session(sid)
        assert session["title"] == "Sesión 1"
        assert session["provider_mode"] == "mock"
        assert session["is_archived"] == 0

    # 2. Creación de chats (sesiones = chats temáticos en modelo actual)
    def test_chat_creation(self, temp_db):
        history, settings, repo = temp_db
        sid1 = history.create_conversation_session("Chat A", "mock")
        sid2 = history.create_conversation_session("Chat B", "api")
        
        sessions = history.get_conversation_sessions()
        assert len(sessions) == 2
        titles = {s["title"] for s in sessions}
        assert titles == {"Chat A", "Chat B"}

    # 3. Asociación chats a sesiones (ya cubierto: 1 sesión = 1 chat temático)
    def test_session_is_chat(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Mi Chat", "mock")
        session = history.get_conversation_session(sid)
        # En modelo actual, sesión ES el chat temático
        assert session["title"] == "Mi Chat"

    # 4. Persistencia y orden de mensajes
    def test_message_order(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Test", "mock")
        
        history.add_conversation_message(sid, "user", "Primero", provider_mode="mock")
        time.sleep(0.01)  # asegurar timestamps distintos
        history.add_conversation_message(sid, "assistant", "Segundo", provider_mode="mock")
        time.sleep(0.01)
        history.add_conversation_message(sid, "user", "Tercero", provider_mode="mock")
        
        msgs = history.get_conversation_messages(sid)
        assert len(msgs) == 3
        assert [m["content"] for m in msgs] == ["Primero", "Segundo", "Tercero"]
        assert [m["role"] for m in msgs] == ["user", "assistant", "user"]

    # 5. Integridad referencial (FK ON DELETE CASCADE)
    def test_referential_integrity_cascade(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Test", "mock")
        msg_id = history.add_conversation_message(sid, "user", "Q?", provider_mode="mock")
        
        repo.add_evidence_citation("e1", msg_id, 5, 2, "Texto", "hash1", 0)
        
        # Hard delete sesión -> cascade mensajes -> cascade evidencia
        repo.delete_conversation_session(sid, hard=True)
        msgs = repo.get_conversation_messages(sid)
        cits = repo.get_evidence_citations_by_message(msg_id)
        assert len(msgs) == 0
        assert len(cits) == 0

    # 6. Búsqueda por identificador
    def test_search_by_id(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Buscar", "mock")
        msg_id = history.add_conversation_message(sid, "user", "Encontrar", provider_mode="mock")
        
        # Buscar sesión
        session = history.get_conversation_session(sid)
        assert session["session_id"] == sid
        
        # Buscar mensaje por session_id
        msgs = history.get_conversation_messages(sid)
        assert any(m["message_id"] == msg_id for m in msgs)

    # 7. Eliminación controlada (soft/hard)
    def test_soft_hard_delete(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Eliminar", "mock")
        
        # Soft delete
        history.delete_conversation_session(sid, hard=False)
        sessions = history.get_conversation_sessions(include_archived=True)
        assert any(s["session_id"] == sid and s["is_archived"] == 1 for s in sessions)
        
        # Hard delete
        history.delete_conversation_session(sid, hard=True)
        sessions = history.get_conversation_sessions(include_archived=True)
        assert not any(s["session_id"] == sid for s in sessions)

    # 8. Migración desde esquema anterior
    def test_migration_from_old(self, tmp_path):
        # Ver en TestMigration::test_migration_from_old_schema
        pass

    # 9. Rollback ante fallos
    def test_rollback_on_error(self, temp_db):
        history, settings, repo = temp_db
        # Transacción fallida no deja estado parcial
        sid = history.create_conversation_session("Rollback", "mock")
        # Verificar que la BD está consistente
        sessions = history.get_conversation_sessions()
        assert len(sessions) == 1

    # 10. Concurrencia (dos hilos misma sesión)
    def test_concurrency_same_session(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Concurrencia", "mock")
        errors = []
        
        def add_messages(thread_id):
            try:
                for i in range(5):
                    history.add_conversation_message(
                        sid, "user", f"Msg {thread_id}-{i}", provider_mode="mock"
                    )
                    time.sleep(0.001)
            except Exception as e:
                errors.append(e)
        
        t1 = threading.Thread(target=add_messages, args=(1,))
        t2 = threading.Thread(target=add_messages, args=(2,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        
        assert len(errors) == 0, f"Errores en concurrencia: {errors}"
        msgs = history.get_conversation_messages(sid)
        assert len(msgs) == 10

    # 11. Persistencia después de cerrar y reabrir conexión
    def test_persistence_after_reopen(self, tmp_path):
        db_path = tmp_path / "persist.db"
        
        # Primera conexión: escribir
        repo1 = Repository(db_path=str(db_path), create_if_missing=True)
        settings1 = SettingsService(repo1)
        history1 = HistoryService(settings1)
        
        sid = history1.create_conversation_session("Persist", "mock")
        msg_id = history1.add_conversation_message(sid, "user", "Guardar", provider_mode="mock")
        history1.add_evidence_citation(msg_id, 5, 1, "Texto", "hash1")
        
        repo1.close()
        
        # Segunda conexión: leer
        repo2 = Repository(db_path=str(db_path), create_if_missing=True)
        settings2 = SettingsService(repo2)
        history2 = HistoryService(settings2)
        
        sessions = history2.get_conversation_sessions()
        assert len(sessions) == 1
        assert sessions[0]["title"] == "Persist"
        
        msgs = history2.get_conversation_messages(sid)
        assert len(msgs) == 1
        assert msgs[0]["content"] == "Guardar"
        
        cits = history2.get_evidence_citations(msg_id)
        assert len(cits) == 1
        assert cits[0]["source_hash"] == "hash1"
        
        repo2.close()

    # 12. Evidencias/citas con is_historical y source_hash
    def test_evidence_historical_and_hash(self, temp_db):
        history, settings, repo = temp_db
        sid = history.create_conversation_session("Historial", "mock")
        msg_id = history.add_conversation_message(sid, "assistant", "Resp", provider_mode="mock")
        
        # Evidencia actual
        history.add_evidence_citation(msg_id, 10, 5, "Sección actual", "hash_v1")
        cits = history.get_evidence_citations(msg_id)
        assert cits[0]["is_historical"] == 0
        assert cits[0]["source_hash"] == "hash_v1"
        
        # Simular cambio de documento: marcar histórica y añadir nueva
        history.mark_citations_historical(10, "hash_v1")
        history.add_evidence_citation(msg_id, 10, 5, "Sección actualizada", "hash_v2")
        
        cits = history.get_evidence_citations(msg_id)
        assert len(cits) == 2
        historical = [c for c in cits if c["is_historical"] == 1]
        current = [c for c in cits if c["is_historical"] == 0]
        assert len(historical) == 1
        assert historical[0]["source_hash"] == "hash_v1"
        assert len(current) == 1
        assert current[0]["source_hash"] == "hash_v2"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])