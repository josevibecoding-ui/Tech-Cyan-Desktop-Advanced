#!/usr/bin/env python3
"""Tests unitarios para HistoryService y SettingsService (HEADLESS_MOCK).

Valida CRUD de conversaciones, búsquedas y operaciones.
"""

import sys
import json
from pathlib import Path

# Bootstrap de imports independiente del CWD (pytest puede ejecutarse desde cualquier ruta).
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
    new_id, now_iso, to_json, from_json
)
from documental.database import Repository


@pytest.mark.isolated
class TestHistoryService:
    """Tests para HistoryService."""

    @pytest.fixture
    def temp_db(self, tmp_path):
        """Crea una BD temporal aislada (tmp_path) para tests."""
        db_path = tmp_path / "test.db"
        repo = Repository(db_path=str(db_path), create_if_missing=True)
        settings = SettingsService(repo)
        history = HistoryService(settings)
        yield history, settings, repo
        repo.close()

    def test_conversation_session_crud(self, temp_db):
        """Test CRUD de sesiones de conversación."""
        history, settings, repo = temp_db

        # Crear sesión
        session_id = history.create_conversation_session(title="Test Chat", provider_mode="mock")
        assert session_id is not None
        assert len(session_id) == 32  # UUID hex

        # Obtener sesión
        session = history.get_conversation_session(session_id)
        assert session is not None
        assert session["title"] == "Test Chat"
        assert session["provider_mode"] == "mock"
        assert session["is_archived"] == 0

        # Listar sesiones
        sessions = history.get_conversation_sessions()
        assert len(sessions) == 1
        assert sessions[0]["session_id"] == session_id

        # Actualizar título
        history.update_conversation_session(session_id, title="Nuevo Título")
        updated = history.get_conversation_session(session_id)
        assert updated["title"] == "Nuevo Título"

        # Soft delete
        history.delete_conversation_session(session_id, hard=False)
        sessions = history.get_conversation_sessions(include_archived=True)
        assert any(s["session_id"] == session_id and s["is_archived"] == 1 for s in sessions)

        # Hard delete
        history.delete_conversation_session(session_id, hard=True)
        sessions = history.get_conversation_sessions(include_archived=True)
        assert not any(s["session_id"] == session_id for s in sessions)

    def test_conversation_messages(self, temp_db):
        """Test mensajes de conversación."""
        history, settings, repo = temp_db

        session_id = history.create_conversation_session(title="Chat Test", provider_mode="mock")

        # Añadir mensaje usuario
        msg_id = history.add_conversation_message(
            session_id=session_id,
            role="user",
            content="Hola mundo",
            evidence=[{"id": "E1", "text": "Evidencia 1"}],
            citations={"valid": ["E1"]},
            provider_mode="mock",
            warnings=["warning test"]
        )
        assert msg_id is not None

        # Añadir mensaje asistente
        msg_id2 = history.add_conversation_message(
            session_id=session_id,
            role="assistant",
            content="Hola! ¿En qué puedo ayudarte?",
            provider_mode="mock"
        )
        assert msg_id2 is not None

        # Obtener mensajes
        messages = history.get_conversation_messages(session_id)
        assert len(messages) == 2
        # El id devuelto por el servicio debe ser el id persistido
        assert [m["message_id"] for m in messages] == [msg_id, msg_id2]
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == "Hola mundo"
        assert messages[1]["role"] == "assistant"

        # Verificar evidence parseada
        evidence = json.loads(messages[0]["evidence_json"])
        assert len(evidence) == 1
        assert evidence[0]["id"] == "E1"

    def test_search_history(self, temp_db):
        """Test historial de búsquedas."""
        history, settings, repo = temp_db
    
        search_id = history.add_search_history(
            query="test query",
            filters={"tipo": "documento"},
            results_count=5,
            provider_mode="mock",
            clicked_doc_id="doc123"
        )
        assert search_id is not None
    
        history_list = history.get_search_history(limit=10)
        assert len(history_list) == 1
        assert history_list[0]["query"] == "test query"
        assert history_list[0]["results_count"] == 5
        assert history_list[0]["clicked_doc_id"] == "doc123"
    
        # El id devuelto por el servicio debe ser el id persistido
        assert history_list[0]["search_id"] == search_id

        # Eliminar búsqueda
        assert history.delete_search_history(search_id) is True
        history_list = history.get_search_history(limit=10)
        assert len(history_list) == 0

        # Clear all
        history.add_search_history("q1", {}, 1, "mock")
        history.add_search_history("q2", {}, 2, "mock")
        count = history.clear_search_history()
        assert count == 2
        assert len(history.get_search_history()) == 0

    def test_operation_history(self, temp_db):
        """Test historial de operaciones."""
        history, settings, repo = temp_db

        # Iniciar operación
        op_id = history.start_operation("scan", "Escanear Colección")
        assert op_id is not None

        # Finalizar con éxito
        history.finish_operation(
            operation_id=op_id,
            success=True,
            result_summary="5 documentos procesados",
            items_processed=5,
            ocr_pages=2,
            warnings=["warning 1"],
            errors=[]
        )

        # Verificar
        ops = history.get_operation_history(limit=10)
        assert len(ops) == 1
        op = ops[0]
        assert op["operation_id"] == op_id
        assert op["operation_type"] == "scan"
        assert op["status"] == "completed"
        assert op["items_processed"] == 5
        assert op["ocr_pages"] == 2
        warnings = json.loads(op["warnings_json"])
        assert "warning 1" in warnings

        # Test fallo
        op_id2 = history.start_operation("clean", "Limpiar Datos")
        history.finish_operation(
            operation_id=op_id2,
            success=False,
            result_summary="Error de disco",
            errors=["disk full"],
            error_code="DISK_FULL"
        )

        ops = history.get_operation_history(limit=10)
        assert len(ops) == 2
        failed = [o for o in ops if o["status"] == "failed"]
        assert len(failed) == 1
        errors = json.loads(failed[0]["errors_json"])
        assert "disk full" in errors

    def test_delete_operation(self, temp_db):
        """Test eliminacion de operaciones del historial (hard delete)."""
        history, settings, repo = temp_db

        op_id = history.start_operation("scan", "Escanear")
        assert len(history.get_operation_history(limit=10)) == 1

        # Eliminar operacion existente
        assert history.delete_operation(op_id) is True
        assert len(history.get_operation_history(limit=10)) == 0

        # Eliminar operacion inexistente -> False (no fallo silencioso)
        assert history.delete_operation(op_id) is False

        # Tambien se eliminan operaciones ya finalizadas
        op_id2 = history.start_operation("clean", "Limpiar")
        history.finish_operation(op_id2, success=True, items_processed=1, ocr_pages=3)
        assert history.delete_operation(op_id2) is True
        assert history.get_operation_history(limit=10) == []


@pytest.mark.isolated
class TestSettingsService:
    """Tests para SettingsService con historial."""

    @pytest.fixture
    def temp_db(self, tmp_path):
        db_path = tmp_path / "test.db"
        repo = Repository(db_path=str(db_path), create_if_missing=True)
        settings = SettingsService(repo)
        yield settings, repo
        repo.close()

    def test_conversation_methods(self, temp_db):
        settings, repo = temp_db
        history = HistoryService(settings)

        # create_conversation_session
        sid = history.create_conversation_session("Test", "mock")
        assert sid is not None

        # get_conversation_sessions
        sessions = history.get_conversation_sessions()
        assert len(sessions) == 1
        assert sessions[0]["title"] == "Test"

        # get_conversation_session
        session = history.get_conversation_session(sid)
        assert session["session_id"] == sid

        # update_conversation_session
        history.update_conversation_session(sid, title="Nuevo")
        updated = history.get_conversation_session(sid)
        assert updated["title"] == "Nuevo"

        # delete_conversation_session (soft)
        history.delete_conversation_session(sid, hard=False)
        sessions = history.get_conversation_sessions(include_archived=True)
        assert any(s["session_id"] == sid and s["is_archived"] == 1 for s in sessions)

        # hard delete
        history.delete_conversation_session(sid, hard=True)
        sessions = history.get_conversation_sessions(include_archived=True)
        assert not any(s["session_id"] == sid for s in sessions)

    def test_message_methods(self, temp_db):
        settings, repo = temp_db
        history = HistoryService(settings)

        sid = history.create_conversation_session("Test", "mock")
        mid = history.add_conversation_message(
            session_id=sid, role="user", content="Hola",
            evidence=[{"id": "E1"}], citations={"valid": ["E1"]},
            provider_mode="mock", warnings=["warn"], tokens_used=10
        )
        assert mid is not None

        messages = history.get_conversation_messages(sid)
        assert len(messages) == 1
        assert messages[0]["message_id"] == mid
        assert messages[0]["role"] == "user"
        evidence = messages[0]["evidence"]
        assert evidence[0]["id"] == "E1"

    def test_search_history_methods(self, temp_db):
        settings, repo = temp_db
        history = HistoryService(settings)

        sid = history.add_search_history("query test", '{"tipo":"doc"}', 10, "mock", "doc1")
        assert sid is not None

        searches = history.get_search_history(limit=10)
        assert len(searches) == 1
        assert searches[0]["query"] == "query test"
        assert searches[0]["results_count"] == 10
        # El id devuelto debe ser el id persistido (base de delete_search_history)
        assert searches[0]["search_id"] == sid

        history.delete_search_history(sid)
        assert len(history.get_search_history()) == 0

        history.add_search_history("q1", "{}", 1, "mock")
        history.add_search_history("q2", "{}", 2, "mock")
        count = history.clear_search_history()
        assert count == 2

    def test_operation_history_methods(self, temp_db):
        settings, repo = temp_db

        import uuid
        oid = uuid.uuid4().hex
        result = settings.add_operation_history(oid, "scan", "Escanear", triggered_by="user")
        assert result is True

        settings.finish_operation_history(
            operation_id=oid, success=True,
            result_summary="OK", items_processed=10, ocr_pages=2,
            warnings=["warn1"], errors=[], error_code=None
        )

        ops = settings.get_operation_history(limit=10)
        assert len(ops) == 1
        op = ops[0]
        assert op["operation_id"] == oid
        assert op["status"] == "completed"
        assert op["items_processed"] == 10

        # Test filtro por tipo
        oid2 = uuid.uuid4().hex
        settings.add_operation_history(oid2, "update", "Actualizar", triggered_by="user")
        ops_all = settings.get_operation_history(limit=10)
        assert len(ops_all) == 2
        ops_scan = settings.get_operation_history(operation_type="scan", limit=10)
        assert len(ops_scan) == 1
        assert ops_scan[0]["operation_type"] == "scan"


@pytest.mark.isolated
class TestDTOs:
    """Tests para DTOs de historial."""

    def test_conversation_session_dto(self):
        dto = ConversationSessionDTO(
            session_id="s1", title="Test", created_at="2024-01-01",
            updated_at="2024-01-01", message_count=5, provider_mode="mock",
            is_archived=False, deleted_at=None
        )
        d = dto.to_dict()
        assert d["session_id"] == "s1"
        assert d["is_archived"] is False
        dto2 = ConversationSessionDTO.from_dict(d)
        assert dto2.session_id == "s1"

    def test_message_dto(self):
        dto = ConversationMessageDTO(
            message_id="m1", session_id="s1", role="user", content="Hola",
            created_at="2024-01-01", provider_mode="mock",
            evidence_json='[{"id":"E1"}]', citations_json='{}',
            warnings_json='[]', tokens_used=5
        )
        d = dto.to_dict()
        assert d["role"] == "user"
        assert d["evidence_json"] == '[{"id":"E1"}]'

    def test_search_history_dto(self):
        dto = SearchHistoryDTO(
            search_id="sh1", query="test", results_count=5,
            provider_mode="mock", created_at="2024-01-01",
            filters_json='{"tipo":"doc"}', clicked_doc_id="doc1"
        )
        d = dto.to_dict()
        assert d["query"] == "test"
        assert d["filters_json"] == '{"tipo":"doc"}'

    def test_operation_history_dto(self):
        dto = OperationHistoryDTO(
            operation_id="op1", operation_type="scan", display_name="Escanear",
            started_at="2024-01-01", status="completed", result_summary="OK",
            created_at="2024-01-01", triggered_by="user",
            items_processed=10, ocr_pages=2
        )
        d = dto.to_dict()
        assert d["operation_type"] == "scan"
        assert d["items_processed"] == 10


@pytest.mark.isolated
class TestUtilities:
    """Tests para utilidades."""

    def test_new_id(self):
        id1 = new_id()
        id2 = new_id()
        assert len(id1) == 32
        assert id1 != id2

    def test_now_iso(self):
        ts = now_iso()
        assert "T" in ts
        assert len(ts) >= 19

    def test_to_json(self):
        assert to_json({"a": 1}) == '{"a": 1}'
        assert to_json({"list": [1,2,3]}) == '{"list": [1, 2, 3]}'

    def test_from_json(self):
        assert from_json('{"a": 1}') == {"a": 1}
        assert from_json(None, "default") == "default"
        assert from_json("invalid", "fallback") == "fallback"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])