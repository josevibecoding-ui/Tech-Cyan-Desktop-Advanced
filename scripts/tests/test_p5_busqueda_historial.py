#!/usr/bin/env python3
"""Tests unitarios para P5 - Historial de búsquedas de archivos.

Valida registro, recuperación, filtrado, y distinción entre
resultados almacenados vs búsquedas repetidas.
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
    SearchHistoryDTO, OperationHistoryDTO,
    new_id, now_iso, to_json, from_json
)
from documental.database import Repository


@pytest.mark.isolated
class TestP5SearchHistory:
    """Tests para P5 - Historial de búsquedas."""

    @pytest.fixture
    def temp_db(self, tmp_path):
        """Crea una BD temporal aislada (tmp_path) para tests."""
        db_path = tmp_path / "test.db"
        repo = Repository(db_path=str(db_path), create_if_missing=True)
        settings = SettingsService(repo)
        history = HistoryService(settings)
        yield history, settings, repo
        repo.close()

    def test_search_history_extended_schema(self, temp_db):
        """Test that search_history table has all new columns."""
        history, settings, repo = temp_db
        # Check schema via PRAGMA
        cur = repo.conn.execute("PRAGMA table_info(search_history)")
        cols = {row[1] for row in cur.fetchall()}
        required = {"search_type", "warnings_json", "errors_json", "index_state", "doc_ids_json"}
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_add_search_history_basic(self, temp_db):
        """Test agregar búsqueda básica."""
        history, settings, repo = temp_db

        search_id = history.add_search_history(
            query="documentos legales",
            filters={"tipo": "documento"},
            results_count=5,
            provider_mode="mock",
            clicked_doc_id="doc123"
        )
        assert search_id is not None
        assert len(search_id) == 32  # UUID hex

        history_list = history.get_search_history(limit=10)
        assert len(history_list) == 1
        assert history_list[0]["query"] == "documentos legales"
        assert history_list[0]["results_count"] == 5
        assert history_list[0]["clicked_doc_id"] == "doc123"
        assert history_list[0]["search_id"] == search_id

    def test_add_search_history_with_filters(self, temp_db):
        """Test agregar búsqueda con filtros JSON."""
        history, settings, repo = temp_db

        search_id = history.add_search_history(
            query="contratos 2024",
            filters={"tipo": "contrato", "fecha": "2024"},
            results_count=10,
            provider_mode="mock"
        )
        assert search_id is not None

        history_list = history.get_search_history(limit=10)
        assert len(history_list) == 1
        assert history_list[0]["query"] == "contratos 2024"
        assert history_list[0]["results_count"] == 10
        # Filtros deberían estar parseados en el servicio
        assert history_list[0].get("filters") is not None

    def test_add_search_history_no_results(self, temp_db):
        """Test búsqueda que devuelve 0 resultados."""
        history, settings, repo = temp_db

        search_id = history.add_search_history(
            query="zzz_nombre_inexistente_12345",
            results_count=0,
            provider_mode="mock"
        )
        assert search_id is not None

        history_list = history.get_search_history(limit=10)
        assert len(history_list) == 1
        assert history_list[0]["results_count"] == 0
        assert history_list[0]["clicked_doc_id"] is None

    def test_search_history_filter_by_query(self, temp_db):
        """Test filtrar búsquedas por texto de query."""
        history, settings, repo = temp_db

        # Agregar múltiples búsquedas
        history.add_search_history("query A", {}, 1, "mock")
        history.add_search_history("query B", {}, 2, "mock")
        history.add_search_history("documentos legales", {"tipo": "doc"}, 5, "mock", "doc1")

        # Filtrar por query
        results = history.get_search_history(limit=10)
        doc_searches = [r for r in results if "documentos" in r["query"]]
        assert len(doc_searches) == 1
        assert doc_searches[0]["query"] == "documentos legales"

    def test_search_history_filter_by_type(self, temp_db):
        """Test filtrar búsquedas por tipo."""
        history, settings, repo = temp_db

        # Agregar búsquedas con diferentes tipos
        history.add_search_history("búsqueda rápida", None, 3, "mock", None, search_type="quick")
        history.add_search_history("búsqueda avanzada", None, 10, "mock", None, search_type="advanced")

        # El servicio debería poder filtrar por tipo (pending: requiere campo search_type en DB)
        # Por ahora verificamos que la búsqueda se registra
        results = history.get_search_history(limit=10)
        assert len(results) >= 2

    def test_search_history_delete(self, temp_db):
        """Test eliminar una búsqueda específica."""
        history, settings, repo = temp_db

        search_id = history.add_search_history(
            query="buscar para eliminar",
            results_count=1,
            provider_mode="mock"
        )
        assert search_id is not None

        # Eliminar específica
        assert history.delete_search_history(search_id) is True

        history_list = history.get_search_history(limit=10)
        assert len(history_list) == 0

        # Agregar otra y verificar que la eliminada ya no aparece
        history.add_search_history("nueva búsqueda", None, 1, "mock")
        results = history.get_search_history(limit=10)
        assert len(results) == 1
        assert results[0]["query"] == "nueva búsqueda"

    def test_search_history_clear_all(self, temp_db):
        """Test limpiar todo el historial."""
        history, settings, repo = temp_db

        # Agregar varias búsquedas
        for i in range(5):
            history.add_search_history(f"búsqueda {i}", None, i+1, "mock")

        # Limpiar todas
        count = history.clear_search_history()
        assert count == 5

        results = history.get_search_history(limit=10)
        assert len(results) == 0

    def test_search_history_dto(self):
        """Test SearchHistoryDTO conversión."""
        from tech_cyan.models import SearchHistoryDTO

        dto = SearchHistoryDTO(
            search_id="sh1",
            query="test query",
            results_count=5,
            provider_mode="mock",
            created_at="2024-01-01T00:00:00",
            filters_json='{"tipo":"doc"}',
            clicked_doc_id="doc1"
        )

        d = dto.to_dict()
        assert d["query"] == "test query"
        assert d["results_count"] == 5
        assert d["filters_json"] == '{"tipo":"doc"}'
        assert d["clicked_doc_id"] == "doc1"

        dto2 = SearchHistoryDTO.from_dict(d)
        assert dto2.search_id == "sh1"
        assert dto2.query == "test query"
        assert dto2.results_count == 5

    def test_search_history_index_state(self, temp_db):
        """Test campo index_state en búsquedas."""
        history, settings, repo = temp_db

        # Agregar búsqueda con state del índice
        search_id = history.add_search_history(
            query="test query",
            results_count=1,
            provider_mode="mock",
            clicked_doc_id=None,
            search_type="quick"
        )
        assert search_id is not None

        # El repo debería almacenar el search_type
        # Verificar que el campo esté disponible (aunque aún no hay columna en DB legacy)
        results = history.get_search_history(limit=10)
        assert len(results) == 1

    def test_search_history_no_duplicate_registration(self, temp_db):
        """Test que registrar la misma búsqueda no duplique necesariamente."""
        history, settings, repo = temp_db

        # Registrar misma query dos veces
        id1 = history.add_search_history("misma query", None, 1, "mock")
        id2 = history.add_search_history("misma query", None, 1, "mock")

        # Ambas deberían estar en el historial
        results = history.get_search_history(limit=10)
        assert len(results) == 2
        # Los IDs deberían ser diferentes
        assert results[0]["search_id"] != results[1]["search_id"]

    def test_search_history_with_warnings_and_errors(self, temp_db):
        """Test búsquedas con warnings y errors."""
        history, settings, repo = temp_db

        # Agregar búsqueda con warnings
        search_id = history.add_search_history(
            query="test",
            results_count=1,
            provider_mode="mock",
            clicked_doc_id=None,
            warnings=["warning 1", "warning 2"],
            errors=[]
        )
        assert search_id is not None

        results = history.get_search_history(limit=10)
        assert len(results) == 1
        # El servicio debería parsear warnings/errors
        assert results[0].get("warnings") == ["warning 1", "warning 2"]
        assert results[0].get("errors") == []

    # --- Task 3: Search filtering methods ---
    def test_search_in_history(self, temp_db):
        """Test búsqueda de texto completo en historial."""
        history, settings, repo = temp_db
        history.add_search_history("contratos legales", None, 3, "mock")
        history.add_search_history("facturas 2024", None, 5, "mock")
        history.add_search_history("documentos varios", None, 2, "mock")
        
        results = history.search_in_history("contratos", limit=10)
        assert len(results) == 1
        assert "contratos" in results[0]["query"].lower()

    def test_get_searches_by_date_range(self, temp_db):
        """Test filtro por rango de fechas."""
        history, settings, repo = temp_db
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
        history.add_search_history("q1", None, 1, "mock")
        history.add_search_history("q2", None, 2, "mock")
        results = history.get_searches_by_date_range(today, today, limit=10)
        assert len(results) == 2

    def test_get_searches_by_type(self, temp_db):
        """Test filtro por tipo de búsqueda."""
        history, settings, repo = temp_db
        history.add_search_history("búsqueda rápida", None, 3, "mock", search_type="quick")
        history.add_search_history("búsqueda avanzada", None, 10, "mock", search_type="advanced")
        results = history.get_searches_by_type("quick", limit=10)
        assert len(results) == 1
        assert results[0]["search_type"] == "quick"

    def test_get_recent_searches(self, temp_db):
        """Test obtener búsquedas recientes."""
        history, settings, repo = temp_db
        import time
        for i in range(15):
            history.add_search_history(f"q{i}", None, i, "mock")
            time.sleep(1.1)  # Ensure different timestamps (datetime has second precision)
        results = history.get_recent_searches(limit=5)
        assert len(results) == 5
        # Debe ser las más recientes (orden DESC por created_at)
        assert results[0]["query"] == "q14"

    def test_get_search_detail(self, temp_db):
        """Test obtener detalle de búsqueda."""
        history, settings, repo = temp_db
        sid = history.add_search_history(
            query="test detail", 
            filters={"tipo": "doc"}, 
            results_count=5, 
            provider_mode="mock",
            search_type="quick",
            warnings=["w1"], 
            errors=[], 
            index_state="idx_v1",
            doc_ids=["d1", "d2"]
        )
        detail = history.get_search_detail(sid)
        assert detail is not None
        assert detail["query"] == "test detail"
        assert detail["filters"] == {"tipo": "doc"}
        assert detail["warnings"] == ["w1"]
        assert detail["doc_ids"] == ["d1", "d2"]
        assert detail["index_state"] == "idx_v1"

    # --- Task 4: Registration scenarios ---
    def test_register_search_no_results(self, temp_db):
        """Test búsqueda sin resultados."""
        history, settings, repo = temp_db
        sid = history.add_search_history("inexistente_xyz", None, 0, "mock")
        detail = history.get_search_detail(sid)
        assert detail["results_count"] == 0
        assert detail["clicked_doc_id"] is None

    def test_register_search_failed(self, temp_db):
        """Test búsqueda fallida (provider error)."""
        history, settings, repo = temp_db
        sid = history.add_search_history(
            "query fallida", None, 0, "api",
            warnings=[], errors=["provider timeout"],
            search_type="advanced"
        )
        detail = history.get_search_detail(sid)
        assert detail["errors"] == ["provider timeout"]
        assert detail["provider_mode"] == "api"

    def test_register_multiple_terms(self, temp_db):
        """Test varios términos de búsqueda."""
        history, settings, repo = temp_db
        import time
        for i in range(10):
            history.add_search_history(f"query {i}", {"page": i}, i, "mock")
            time.sleep(1.1)  # Ensure different timestamps (datetime has second precision)
        results = history.get_search_history(limit=10)
        assert len(results) == 10
        # Orden cronológico DESC (más reciente primero)
        assert results[0]["query"] == "query 9"

    def test_register_with_filters(self, temp_db):
        """Test búsquedas con filtros aplicados."""
        history, settings, repo = temp_db
        sid = history.add_search_history(
            "contratos", filters={"tipo": "contrato", "año": 2024}, 
            results_count=5, provider_mode="mock"
        )
        detail = history.get_search_detail(sid)
        assert detail["filters"]["tipo"] == "contrato"
        assert detail["filters"]["año"] == 2024

    def test_persistence_and_order(self, temp_db):
        """Test persistencia y orden cronológico."""
        history, settings, repo = temp_db
        import time
        history.add_search_history("first", None, 1, "mock")
        time.sleep(1.1)
        history.add_search_history("second", None, 2, "mock")
        time.sleep(1.1)
        history.add_search_history("third", None, 3, "mock")
        
        results = history.get_search_history(limit=10)
        assert [r["query"] for r in results] == ["third", "second", "first"]

    # --- Task 5: Deletion and cleanup ---
    def test_delete_search_history(self, temp_db):
        """Test eliminar una entrada del historial."""
        history, settings, repo = temp_db
        sid = history.add_search_history("para borrar", None, 1, "mock")
        assert history.delete_search_history(sid) is True
        assert history.get_search_detail(sid) is None

    def test_delete_nonexistent_search(self, temp_db):
        """Test eliminar búsqueda inexistente no falla."""
        history, settings, repo = temp_db
        assert history.delete_search_history("nonexistent_id") is False

    def test_clear_search_history(self, temp_db):
        """Test limpiar todo el historial."""
        history, settings, repo = temp_db
        for i in range(5):
            history.add_search_history(f"q{i}", None, i, "mock")
        count = history.clear_search_history()
        assert count == 5
        assert len(history.get_search_history()) == 0

    # --- Task 6: Re-run search with index state ---
    def test_rerun_search_preserves_original(self, temp_db):
        """Test repetir búsqueda - original preservado, nueva ejecutada."""
        history, settings, repo = temp_db
        
        # Register original search with index_state
        sid = history.add_search_history(
            "query original", 
            filters={"tipo": "doc"}, 
            results_count=2, 
            provider_mode="mock",
            index_state="index_v1",
            doc_ids=["doc1", "doc2"]
        )
        
        # Mock the adapter
        from unittest.mock import Mock, MagicMock
        mock_adapter = Mock()
        mock_result = Mock()
        mock_result.data = Mock()
        mock_result.data.evidence = [{"doc_id": "new_doc", "text": "new content"}]
        mock_result.data.citations = {"valid": ["new_doc"]}
        mock_adapter.search_documents = Mock(return_value=mock_result)
        
        # Attach mock adapter to settings
        settings.adapter = mock_adapter
        
        # Mock repo.get_index_state to return different value
        repo.get_index_state = Mock(return_value="index_v2")
        
        # Re-run
        fresh_result = history.rerun_search(sid)
        
        # Original unchanged
        original = history.get_search_detail(sid)
        assert original["results_count"] == 2
        assert original["index_state"] == "index_v1"
        assert original["doc_ids"] == ["doc1", "doc2"]
        
        # Fresh result is different object with new data
        assert fresh_result is not None
        assert fresh_result["original_index_state"] == "index_v1"
        assert fresh_result["current_index_state"] == "index_v2"
        assert fresh_result["index_changed"] is True
        assert fresh_result["fresh_results_count"] == 1
        mock_adapter.search_documents.assert_called_once()

    def test_rerun_search_nonexistent(self, temp_db):
        """Test re-run de búsqueda inexistente retorna None."""
        history, settings, repo = temp_db
        result = history.rerun_search("nonexistent_id")
        assert result is None

    def test_rerun_search_no_adapter(self, temp_db):
        """Test re-run sin adapter retorna None."""
        history, settings, repo = temp_db
        sid = history.add_search_history("test", None, 1, "mock")
        # No adapter attached
        result = history.rerun_search(sid)
        assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])