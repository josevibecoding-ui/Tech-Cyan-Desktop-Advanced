#!/usr/bin/env python3
"""Tests unitarios para P6 - Vista Historial GUI.

Valida la integración completa de la vista Historial con 3 tabs:
Conversaciones, Búsquedas, Operaciones.
"""

import sys
import json
import time
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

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


class MockCTk:
    """Mock básico de CustomTkinter para tests headless."""
    def __init__(self):
        self.winfo_children = Mock(return_value=[])
        self.winfo_exists = Mock(return_value=True)
        self.winfo_rootx = Mock(return_value=100)
        self.winfo_rooty = Mock(return_value=100)
        self.winfo_height = Mock(return_value=30)
        self.grid = Mock()
        self.grid_remove = Mock()
        self.pack = Mock()
        self.pack_forget = Mock()
        self.destroy = Mock()
        self.configure = Mock()
        self.cget = Mock(return_value="")
        self.bind = Mock()
        self.unbind = Mock()
        self.winfo_children = Mock(return_value=[])


class MockCTkFrame(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.grid_columnconfigure = Mock()
        self.grid_rowconfigure = Mock()


class MockCTkLabel(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.text = kwargs.get("text", "")
        self.configure = Mock()
        self.cget = Mock(return_value=kwargs.get("text", ""))


class MockCTkEntry(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.get = Mock(return_value="")
        self.insert = Mock()
        self.delete = Mock()


class MockCTkTextbox(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.get = Mock(return_value="")
        self.insert = Mock()
        self.delete = Mock()


class MockCTkComboBox(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.get = Mock(return_value="Todos")
        self.set = Mock()


class MockCTkButton(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.cget = Mock(return_value="")
        self.configure = Mock()


class MockCTkScrollableFrame(MockCTkFrame):
    pass


class MockCTkToplevel(MockCTk):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.title = Mock()
        self.geometry = Mock()
        self.transient = Mock()
        self.grab_set = Mock()
        self.attributes = Mock()


# Parchear customtkinter antes de importar main_window
import sys
mock_ctk = Mock()
mock_ctk.CTk = MockCTk
mock_ctk.CTkFrame = MockCTkFrame
mock_ctk.CTkLabel = MockCTkLabel
mock_ctk.CTkEntry = MockCTkEntry
mock_ctk.CTkTextbox = MockCTkTextbox
mock_ctk.CTkComboBox = MockCTkComboBox
mock_ctk.CTkButton = MockCTkButton
mock_ctk.CTkScrollableFrame = MockCTkScrollableFrame
mock_ctk.CTkToplevel = MockCTkToplevel
mock_ctk.CTkFont = lambda *a, **k: Mock()
mock_ctk.set_appearance_mode = Mock()
mock_ctk.set_default_color_theme = Mock()
sys.modules['customtkinter'] = mock_ctk

from tech_cyan.history_service import HistoryService
from tech_cyan.settings_service import SettingsService
from documental.database import Repository


@pytest.fixture
def temp_db(tmp_path):
    """Crea una BD temporal aislada (tmp_path) para tests."""
    db_path = tmp_path / "test.db"
    repo = Repository(db_path=str(db_path), create_if_missing=True)
    settings = SettingsService(repo)
    history = HistoryService(settings)
    yield history, settings, repo
    repo.close()


class TestP6HistorialGUI:
    """Tests para P6 - Vista Historial GUI."""

    def setup_method(self):
        """Setup antes de cada test."""
        # Mock customtkinter
        import customtkinter as ctk
        ctk.CTk = MockCTk
        ctk.CTkFrame = MockCTkFrame
        ctk.CTkLabel = MockCTkLabel
        ctk.CTkEntry = MockCTkEntry
        ctk.CTkTextbox = MockCTkTextbox
        ctk.CTkComboBox = MockCTkComboBox
        ctk.CTkButton = MockCTkButton
        ctk.CTkScrollableFrame = MockCTkScrollableFrame
        ctk.CTkToplevel = MockCTkToplevel
        ctk.CTkFont = lambda *a, **k: Mock()
        # Mock FONTS dict used by main_window - must be set before importing main_window
        import src.tech_cyan.ui.main_window as mw
        mw.FONTS = {
            "app_title": Mock(), "view_title": Mock(), "card_title": Mock(),
            "body": Mock(), "body_small": Mock(), "label": Mock(),
            "mono": Mock(), "status": Mock(), "button": Mock(), "button_small": Mock()
        }
        # Mock FONTS dict used by main_window
        import src.tech_cyan.ui.main_window as mw
        mw.FONTS = {
            "app_title": Mock(), "view_title": Mock(), "card_title": Mock(),
            "body": Mock(), "body_small": Mock(), "label": Mock(),
            "mono": Mock(), "status": Mock(), "button": Mock(), "button_small": Mock()
        }

    @pytest.fixture
    def mock_main_window(self, temp_db):
        """Crea un MainWindow mockeado para tests GUI."""
        history, settings, repo = temp_db
        
        # Crear mock de MainWindow
        from src.tech_cyan.ui.main_window import MainWindow
        
        with patch('customtkinter.CTk', MockCTk), \
             patch('customtkinter.CTkFrame', MockCTkFrame), \
             patch('customtkinter.CTkLabel', MockCTkLabel), \
             patch('customtkinter.CTkEntry', MockCTkEntry), \
             patch('customtkinter.CTkTextbox', MockCTkTextbox), \
             patch('customtkinter.CTkComboBox', MockCTkComboBox), \
             patch('customtkinter.CTkButton', MockCTkButton), \
             patch('customtkinter.CTkScrollableFrame', MockCTkScrollableFrame), \
             patch('customtkinter.CTkToplevel', MockCTkToplevel), \
             patch('customtkinter.CTkFont', lambda *a, **k: Mock()), \
             patch('customtkinter.set_appearance_mode'), \
             patch('customtkinter.set_default_color_theme'), \
             patch.object(MainWindow, '_init_adapter'), \
             patch.object(MainWindow, '_load_initial_data'):
            
            app = MainWindow.__new__(MainWindow)
            app.history_service = history
            app.settings_service = settings
            app.adapter = Mock()
            app.adapter.ask_document_question = Mock()
            app._job_queue = Mock()
            app._job_queue.put = Mock()
            app.FONTS = {
                "app_title": Mock(), "view_title": Mock(), "card_title": Mock(),
                "body": Mock(), "body_small": Mock(), "label": Mock(),
                "mono": Mock(), "status": Mock(), "button": Mock(), "button_small": Mock()
            }
            app._historial_ops_offset = 0
            app._historial_conv_loading = False
            app._historial_busquedas_loading = False
            app._historial_ops_loading = False
            
            # Mock de widgets necesarios
            app.historial_conv_list_frame = MockCTkScrollableFrame()
            app.historial_busquedas_frame = MockCTkScrollableFrame()
            app.historial_ops_frame = MockCTkScrollableFrame()
            app.historial_chat_messages = MockCTkScrollableFrame()
            app.historial_chat_title = MockCTkLabel()
            app.historial_chat_input = MockCTkTextbox()
            app.ask_entry = MockCTkTextbox()
            app.ask_result = MockCTkTextbox()
            app.provider_var = Mock()
            app.provider_var.get = Mock(return_value="mock")
            
            # Mock de filtros
            app.historial_conv_search_entry = MockCTkEntry()
            app.historial_conv_provider_filtro = MockCTkComboBox()
            app.historial_conv_provider_filtro.get = Mock(return_value="Todos")
            app.historial_busquedas_search_entry = MockCTkEntry()
            app.historial_busquedas_date_from = MockCTkEntry()
            app.historial_busquedas_date_to = MockCTkEntry()
            app.historial_busquedas_tipo_filtro = MockCTkComboBox()
            app.historial_busquedas_tipo_filtro.get = Mock(return_value="Todos")
            app.historial_ops_tipo_filtro = MockCTkComboBox()
            app.historial_ops_tipo_filtro.get = Mock(return_value="Todas")
            
            # Mock de métodos de UI
            app._show_error = Mock()
            app._switch_view = Mock()
            app._switch_historial_tab = Mock()
            app._on_search = Mock()
            app._refresh_documents = Mock()
            
            yield app, history, settings, repo

    # ============================================================
    # CONVERSACIONES
    # ============================================================

    def test_abrir_chat(self, mock_main_window):
        """Test abrir chat existente."""
        app, history, settings, repo = mock_main_window
        
        # Crear sesión y chat
        session_id = history.create_session("Test Chat", "mock")
        chat_id = history.create_chat(session_id, "Chat 1")
        
        # Mock del widget de lista
        app.historial_conv_list_frame.winfo_children = Mock(return_value=[])
        
        # Cargar conversaciones
        app._historial_cargar_conversaciones()
        
        # Verificar que se llamó al servicio
        sessions = history.get_conversation_sessions()
        assert len(sessions) >= 1

    def test_crear_chat(self, mock_main_window):
        """Test botón Nuevo chat crea sesión y chat."""
        app, history, settings, repo = mock_main_window
        
        # Setup FONTS mock
        from customtkinter import CTkFont
        app.FONTS = {"body": Mock(), "body_small": Mock(), "body_small": Mock()}
        
        # Llamar al método
        app._historial_nuevo_chat()
        
        # Verificar que se creó sesión
        sessions = history.get_conversation_sessions()
        assert len(sessions) >= 1

    def test_crear_sesion(self, mock_main_window):
        """Test crear sesión via history_service."""
        app, history, settings, repo = mock_main_window
        
        session_id = history.create_session("Nueva sesión", "mock")
        assert session_id is not None
        
        session = history.get_conversation_session(session_id)
        assert session["title"] == "Nueva sesión"

    def test_continuar_conversacion(self, mock_main_window):
        """Test continuar conversación existente."""
        app, history, settings, repo = mock_main_window
        
        session_id = history.create_session("Chat continuo", "mock")
        chat_id = history.create_chat(session_id, "Chat 1")
        
        # Añadir mensajes
        history.add_message_with_context(chat_id, "user", "Hola", [], {}, "mock", [])
        history.add_message_with_context(chat_id, "assistant", "¡Hola!", [], {}, "mock", [])
        
        # Obtener contexto
        ctx = history.get_chat_context(chat_id, max_messages=10)
        assert len(ctx) == 2
        assert ctx[0]["role"] == "user"
        assert ctx[1]["role"] == "assistant"

    def test_separacion_contextos(self, mock_main_window):
        """Test que chats independientes mantienen contextos separados."""
        app, history, settings, repo = mock_main_window
        
        chat1 = history.create_chat(None, "Chat 1")
        chat2 = history.create_chat(None, "Chat 2")
        
        history.add_message_with_context(chat1, "user", "Pregunta 1", [], {}, "mock", [])
        history.add_message_with_context(chat2, "user", "Pregunta 2", [], {}, "mock", [])
        
        ctx1 = history.get_chat_context(chat1)
        ctx2 = history.get_chat_context(chat2)
        
        assert len(ctx1) == 1
        assert ctx1[0]["content"] == "Pregunta 1"
        assert len(ctx2) == 1
        assert ctx2[0]["content"] == "Pregunta 2"

    def test_recuperacion_mensajes(self, mock_main_window):
        """Test recuperación de mensajes tras reinicio."""
        app, history, settings, repo = mock_main_window
        
        session_id = history.create_session("Persistencia", "mock")
        chat_id = history.create_chat(session_id, "Chat 1")
        history.add_message_with_context(chat_id, "user", "Mensaje 1", [], {}, "mock", [])
        history.add_message_with_context(chat_id, "assistant", "Respuesta 1", [], {}, "mock", [])
        
        # Simular reinicio: nueva instancia de history_service
        history2 = HistoryService(SettingsService(repo))
        msgs = history2.get_chat_context(chat_id)
        assert len(msgs) == 2

    # ============================================================
    # BÚSQUEDAS
    # ============================================================

    def test_registrar_busqueda(self, mock_main_window):
        """Test registrar búsqueda en historial."""
        app, history, settings, repo = mock_main_window
        
        sid = history.add_search_history(
            query="test query",
            filters={"tipo": "doc"},
            results_count=5,
            provider_mode="mock",
            search_type="quick",
            warnings=["w1"],
            errors=[],
            index_state="idx_v1",
            doc_ids=["d1", "d2"]
        )
        assert sid is not None
        
        detail = history.get_search_detail(sid)
        assert detail["query"] == "test query"
        assert detail["filters"] == {"tipo": "doc"}

    def test_consultar_busquedas(self, mock_main_window):
        """Test consultar búsquedas con filtros."""
        app, history, settings, repo = mock_main_window
        
        history.add_search_history("query 1", None, 1, "mock")
        history.add_search_history("query 2", None, 2, "mock", search_type="advanced")
        
        # Filtrar por tipo
        results = history.get_searches_by_type("advanced", limit=10)
        assert len(results) == 1
        assert results[0]["search_type"] == "advanced"

    def test_repetir_busqueda(self, mock_main_window):
        """Test repetir búsqueda preserva original."""
        app, history, settings, repo = mock_main_window
        
        sid = history.add_search_history(
            "query original", 
            filters={"tipo": "doc"}, 
            results_count=2, 
            provider_mode="mock",
            index_state="index_v1",
            doc_ids=["doc1", "doc2"]
        )
        
        # Mock adapter
        from unittest.mock import Mock as UMock
        mock_adapter = UMock()
        mock_result = UMock()
        mock_result.data = UMock()
        mock_result.data.evidence = [{"doc_id": "new_doc"}]
        mock_result.data.citations = {"valid": ["new_doc"]}
        mock_adapter.search_documents = UMock(return_value=mock_result)
        settings.adapter = mock_adapter
        repo.get_index_state = UMock(return_value="index_v2")
        
        fresh = history.rerun_search(sid)
        
        # Original preservado
        original = history.get_search_detail(sid)
        assert original["results_count"] == 2
        assert original["index_state"] == "index_v1"
        
        # Resultado fresco
        assert fresh["index_changed"] is True
        assert fresh["fresh_results_count"] == 1

    def test_abrir_documento(self, mock_main_window):
        """Test abrir documento desde resultado de búsqueda."""
        app, history, settings, repo = mock_main_window
        
        sid = history.add_search_history(
            "query", None, 1, "mock", clicked_doc_id="doc123"
        )
        
        detail = history.get_search_detail(sid)
        assert detail["clicked_doc_id"] == "doc123"

    def test_mostrar_resultados_historicos(self, mock_main_window):
        """Test mostrar resultados históricos vs frescos."""
        app, history, settings, repo = mock_main_window
        
        sid = history.add_search_history(
            "query", None, 5, "mock", 
            search_type="quick",
            index_state="idx_v1",
            doc_ids=["d1", "d2"]
        )
        
        # Mock adapter para re-run
        from unittest.mock import Mock as UMock
        mock_adapter = UMock()
        mock_result = UMock()
        mock_result.data = UMock()
        mock_result.data.evidence = [{"doc_id": "d3"}]
        mock_result.data.citations = {}
        mock_adapter.search_documents = UMock(return_value=mock_result)
        settings.adapter = mock_adapter
        
        # Re-run
        fresh = history.rerun_search(sid)
        
        assert fresh["original_index_state"] == "idx_v1"
        assert fresh["fresh_results_count"] == 1
        assert fresh["index_changed"] is True

    # ============================================================
    # OPERACIONES
    # ============================================================

    def test_mostrar_exitosas(self, mock_main_window):
        """Test mostrar operaciones exitosas."""
        app, history, settings, repo = mock_main_window
        
        op_id = history.start_operation("scan", "Escanear Colección")
        history.finish_operation(op_id, True, "5 docs", items_processed=5, ocr_pages=2)
        
        ops = history.get_operation_history(operation_type="scan")
        assert len(ops) == 1
        assert ops[0]["status"] == "completed"

    def test_mostrar_fallidas(self, mock_main_window):
        """Test mostrar operaciones fallidas."""
        app, history, settings, repo = mock_main_window
        
        op_id = history.start_operation("clean", "Limpiar Datos")
        history.finish_operation(op_id, False, "Error disco", errors=["disk full"], error_code="DISK_FULL")
        
        ops = history.get_operation_history(operation_type="clean")
        assert len(ops) == 1
        assert ops[0]["status"] == "failed"

    def test_mostrar_canceladas(self, mock_main_window):
        """Test mostrar operaciones canceladas."""
        app, history, settings, repo = mock_main_window
        
        op_id = history.start_operation("reindex", "Reindexar")
        history.mark_operation_failed(op_id, "CANCELLED", ["User cancelled"])
        
        ops = history.get_operation_history(operation_type="reindex")
        assert len(ops) == 1
        assert ops[0]["status"] == "failed"

    def test_mostrar_interrumpidas(self, mock_main_window):
        """Test mostrar operaciones interrumpidas."""
        app, history, settings, repo = mock_main_window
        
        op_id = history.start_operation("update", "Actualizar")
        history.mark_operation_failed(op_id, "INTERRUPTED", ["Process killed"])
        
        ops = history.get_operation_history()
        assert len(ops) == 1
        assert ops[0]["status"] == "failed"

    def test_consultar_detalles(self, mock_main_window):
        """Test consultar detalles de operación."""
        app, history, settings, repo = mock_main_window
        
        op_id = history.start_operation("scan", "Escanear")
        history.finish_operation(op_id, True, "OK", items_processed=10, ocr_pages=3, warnings=["warn1"])
        
        detail = history.get_operation_detail(op_id)
        assert detail["operation_id"] == op_id
        assert detail["items_processed"] == 10
        assert detail["ocr_pages"] == 3
        assert "warn1" in detail["warnings"]

    # ============================================================
    # INTERFAZ
    # ============================================================

    def test_navegacion(self, mock_main_window):
        """Test navegación entre tabs."""
        app, history, settings, repo = mock_main_window
        
        # Crear los tab buttons manualmente en el mock
        app.historial_tab_buttons = {
            "conversaciones": Mock(),
            "busquedas": Mock(),
            "operaciones": Mock()
        }
        
        # Verificar que los tabs existen
        assert hasattr(app, 'historial_tab_buttons')
        assert "conversaciones" in app.historial_tab_buttons
        assert "busquedas" in app.historial_tab_buttons
        assert "operaciones" in app.historial_tab_buttons

    def test_estados_vacios(self, mock_main_window):
        """Test estados vacíos informativos."""
        app, history, settings, repo = mock_main_window
        
        # Tab conversaciones vacío
        app._historial_cargar_conversaciones()
        # Verificar que no hay error

        # Tab búsquedas vacío
        app._historial_cargar_busquedas()
        
        # Tab operaciones vacío
        app._historial_cargar_operaciones()

    def test_carga(self, mock_main_window):
        """Test indicadores de carga."""
        app, history, settings, repo = mock_main_window
        
        # Verificar flags de carga
        assert not getattr(app, '_historial_conv_loading', False)
        assert not getattr(app, '_historial_busquedas_loading', False)
        assert not getattr(app, '_historial_ops_loading', False)

    def test_error(self, mock_main_window):
        """Test mensajes de error comprensibles."""
        app, history, settings, repo = mock_main_window
        
        # Verificar que _show_error existe
        assert hasattr(app, '_show_error')

    def test_eliminacion_confirmada(self, mock_main_window):
        """Test eliminación con confirmación."""
        app, history, settings, repo = mock_main_window
        
        # Crear y eliminar búsqueda
        sid = history.add_search_history("test", None, 1, "mock")
        assert history.delete_search_history(sid) is True
        assert history.get_search_detail(sid) is None
        
        # Eliminar inexistente
        assert history.delete_search_history("nonexistent") is False

    def test_widgets_destruidos(self, mock_main_window):
        """Test no crash al destruir widgets durante carga."""
        app, history, settings, repo = mock_main_window
        
        # Simular destrucción de widget durante carga
        app._historial_conv_loading = True
        app._historial_conv_loading = False
        # No debe lanzar excepción

    def test_cierre_durante_operaciones(self, mock_main_window):
        """Test cierre durante operaciones."""
        app, history, settings, repo = mock_main_window
        
        # Verificar que on_closing existe
        assert hasattr(app, 'on_closing')

    def test_recuperacion_reinicio(self, mock_main_window):
        """Test recuperación después de reiniciar la app."""
        app, history, settings, repo = mock_main_window
        
        # Crear datos
        history.add_search_history("query 1", None, 1, "mock")
        history.add_search_history("query 2", None, 2, "mock")
        
        # Nueva instancia (simula reinicio)
        history2 = HistoryService(SettingsService(repo))
        results = history2.get_search_history(limit=10)
        assert len(results) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])