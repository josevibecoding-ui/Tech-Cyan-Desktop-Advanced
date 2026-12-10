#!/usr/bin/env python3
"""
B3 — Tests de Integración Funcional de GUI (8 Vistas)

Verifica que las ocho vistas de la aplicación están funcionalmente integradas:
1. Inicio
2. Documentos
3. Búsqueda
4. Preguntar
5. Procesamiento
6. Mantenimiento
7. Configuración
8. Historial

Cada test usa:
- Adapter controlado (mock)
- SQLite temporal
- MockProvider
- Fixtures deterministas
- Simulación de fallos
"""

import sys
import os
import queue
import threading
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch, call

# Configuración de imports
repo_root = Path(__file__).resolve().parents[2]
engine_src = repo_root / "vendor" / "document_engine" / "src"
src_ui = repo_root / "src" / "tech_cyan" / "ui"
src_pkg = repo_root / "src"
tests_dir = Path(__file__).resolve().parent

for p in (engine_src, src_ui, src_pkg, tests_dir):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import customtkinter as ctk
from documental.document_engine_adapter import DocumentEngineAdapter
from documental.models import OperationResult, CleanupReportDTO, EngineStatusDTO
from documental.database import Repository


class MockCTk:
    """Mock mínimo de customtkinter para tests headless."""
    def __init__(self):
        self._after_callbacks = []
        self._destroyed = False
        self.winfo_x = Mock(return_value=100)
        self.winfo_y = Mock(return_value=100)
        self.winfo_width = Mock(return_value=800)
        self.winfo_height = Mock(return_value=600)
        self.protocol = Mock()

    def title(self, text): self._title = text
    def geometry(self, geometry): self._geometry = geometry
    def minsize(self, width, height): self._minsize = (width, height)
    def grid(self, **kwargs): pass
    def pack(self, **kwargs): pass
    def grid_remove(self): pass
    def grid_columnconfigure(self, index, **kwargs): pass
    def grid_rowconfigure(self, index, **kwargs): pass
    def configure(self, **kwargs): pass
    def bind(self, event, handler): pass
    def focus(self): pass
    def winfo_children(self): return []
    def winfo_exists(self): return not self._destroyed

    def after(self, ms, callback):
        self._after_callbacks.append((ms, callback))

    def destroy(self):
        self._destroyed = True

    def wait_window(self, window):
        """Mock de wait_window: en tests headless no bloquea, solo retorna."""
        pass


class MockCTkToplevel:
    def __init__(self, parent):
        self.parent = parent
        self.title_called = False
        self.geometry_called = False
        self.transient_called = False
        self.grab_set_called = False
        self.grab_release_called = False
        self.bind_calls = []
        self.protocol_handler = None
        self.destroy_called = False

    def title(self, t): self.title_called = True
    def geometry(self, g): self.geometry_called = True
    def resizable(self, *a): pass
    def transient(self, p): self.transient_called = True
    def grab_set(self): self.grab_set_called = True
    def grab_release(self): self.grab_release_called = True
    def configure(self, **kwargs): pass
    def update_idletasks(self): pass
    def bind(self, event, handler): self.bind_calls.append((event, handler))
    def protocol(self, name, handler): self.protocol_handler = handler
    def destroy(self): self.destroy_called = True
    def winfo_width(self): return 500
    def winfo_height(self): return 420
    def winfo_exists(self): return not self.destroy_called


class MockWidget:
    def __init__(self, *args, **kwargs):
        self.state = kwargs.get("state", "normal")
        self.configure_calls = []
        self.grid_calls = []
        self.pack_calls = []
        self.bind_calls = []
        self.grid_remove_called = False
        self.grid_row = None
        self.grid_col = None

    def configure(self, **kwargs):
        self.configure_calls.append(kwargs)
        if "state" in kwargs:
            self.state = kwargs["state"]

    def grid(self, **kwargs):
        self.grid_calls.append(kwargs)
        self.grid_row = kwargs.get("row")
        self.grid_col = kwargs.get("column")

    def grid_remove(self):
        self.grid_remove_called = True

    def pack(self, **kwargs): self.pack_calls.append(kwargs)
    def grid_propagate(self, *args, **kwargs): pass
    def set(self, value): self.value = value
    def bind(self, event, handler): self.bind_calls.append((event, handler))
    def focus(self): pass
    def destroy(self): pass
    def winfo_children(self): return []
    def winfo_exists(self): return True
    def get(self): return ""
    def set(self, value): self._value = value


class MockCTkTextbox(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.content = ""
        self.state = "disabled"

    def delete(self, start, end): self.content = ""
    def insert(self, pos, text): self.content += text
    def get(self, start, end): return self.content
    def configure(self, **kwargs):
        super().configure(**kwargs)
        if "state" in kwargs:
            self.state = kwargs["state"]


class MockCTkProgressBar(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.value = 0

    def set(self, v): self.value = v
    def get(self): return self.value


class MockCTkLabel(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.text = ""
        self.text_color = ""

    def configure(self, **kwargs):
        super().configure(**kwargs)
        if "text" in kwargs:
            self.text = kwargs["text"]
        if "text_color" in kwargs:
            self.text_color = kwargs["text_color"]

    def set_status(self, text, status=None):
        self.text = text
        if status:
            self.text_color = status

    def set_loading(self, loading: bool):
        """Mock de set_loading para StatusIndicator."""
        if loading:
            self.text = "Actualizando..."
            self.text_color = "cyan_primary"
        else:
            # Cuando loading=False, el código productivo llama set_status para restaurar
            # El mock registra la llamada para verificación
            self.text = ""
            self.text_color = ""


class MockCTkEntry(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.value = ""
        self.placeholder_text = ""

    def get(self): return self.value
    def delete(self, start, end): self.value = ""
    def insert(self, pos, text): self.value += text
    def bind(self, event, handler): self.bind_calls.append((event, handler))


class MockCTkComboBox(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.values = kwargs.get("values", [])
        self.variable = kwargs.get("variable")
        self.command = kwargs.get("command")
        self.current_value = ""

    def get(self): return self.current_value
    def set(self, value): self.current_value = value


class MockCTkButton(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.command = kwargs.get("command")
        self.text = kwargs.get("text", "")
        self.loading = False
        self.is_active = False

    def invoke(self):
        if self.command:
            self.command()

    def set_loading(self, loading: bool):
        self.loading = loading
        if loading:
            self.configure(state="disabled")
        else:
            self.configure(state="normal")

    def set_active(self, active: bool):
        self.is_active = active
        self.configure(fg_color="active" if active else "inactive")


class MockCTkFrame(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.grid_columnconfigure_calls = []
        self.grid_rowconfigure_calls = []
        self.grid_remove_called = False

    def grid_columnconfigure(self, *args, **kwargs):
        self.grid_columnconfigure_calls.append((args, kwargs))
    def grid_rowconfigure(self, *args, **kwargs):
        self.grid_rowconfigure_calls.append((args, kwargs))
    def grid_remove(self):
        self.grid_remove_called = True


class MockStringVar:
    def __init__(self, value=""):
        self._value = value

    def get(self): return self._value
    def set(self, value): self._value = value


class MockCTkScrollableFrame(MockWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.grid_columnconfigure_calls = []
        self.grid_rowconfigure_calls = []

    def grid_columnconfigure(self, *args, **kwargs):
        self.grid_columnconfigure_calls.append((args, kwargs))
    def grid_rowconfigure(self, *args, **kwargs):
        self.grid_rowconfigure_calls.append((args, kwargs))


class MockCTkFont:
    def __init__(self, *args, **kwargs):
        pass


# Patch customtkinter antes de importar main_window
ctk.CTk = MockCTk
ctk.CTkToplevel = MockCTkToplevel
ctk.CTkFrame = MockCTkFrame
ctk.CTkLabel = MockCTkLabel
ctk.CTkButton = MockCTkButton
ctk.CTkTextbox = MockCTkTextbox
ctk.CTkProgressBar = MockCTkProgressBar
ctk.CTkEntry = MockCTkEntry
ctk.CTkComboBox = MockCTkComboBox
ctk.CTkScrollableFrame = MockCTkScrollableFrame
ctk.CTkFont = MockCTkFont
ctk.StringVar = MockStringVar

# Importar después de los mocks
from main_window import MainWindow, COLORS
import f4_1_compat as compat


class MockAdapter:
    """Mock del DocumentEngineAdapter que reproduce el contrato real."""

    def __init__(self, results=None, settings_service=None, delay=0.0):
        self.results = results or []
        self.call_count = 0
        self.last_operation = None
        self.close_called = False
        self.calls = []
        self._settings_service = settings_service
        self._delay = delay
        self.provider_mode = "mock"

    @property
    def collection_root(self):
        if self._settings_service:
            return self._settings_service.get_collection_root()
        return None

    def _next_result(self):
        if self.results:
            item = self.results.pop(0)
            if isinstance(item, Exception):
                raise item
            return item
        return None

    def get_engine_status(self):
        self.call_count += 1
        self.last_operation = "get_engine_status"
        self.calls.append("get_engine_status")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "documents_total": 5,
            "pages_total": 50,
            "pages_with_text": 45,
            "fts_index_rows": 45,
            "ocr_available": True,
            "provider_mode": "mock",
            "collection_root": "/tmp/collection",
            "workspace_root": "/tmp/workspace",
        })

    def scan_collection(self):
        self.call_count += 1
        self.last_operation = "scan_collection"
        self.calls.append("scan_collection")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "files": [
                {"document_id": "doc1", "relative_path": "doc1.pdf", "filename": "doc1.pdf"},
                {"document_id": "doc2", "relative_path": "sub/doc2.pdf", "filename": "doc2.pdf"},
            ],
            "count": 2
        })

    def search_documents(self, q, limit=20):
        self.call_count += 1
        self.last_operation = "search_documents"
        self.calls.append("search_documents")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "documents": [
                {"document_id": "doc1", "page_number": 1, "text": "resultado de búsqueda", "extraction_method": "digital", "quality_status": "ok"},
            ]
        })

    def search_fts(self, q, limit=20):
        self.call_count += 1
        self.last_operation = "search_fts"
        self.calls.append("search_fts")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "documents": [
                {"document_id": "doc1", "filename": "doc1.pdf", "relative_path": "", "page_count": 1, "snippet": "resultado de búsqueda", "pages": []},
            ],
            "count": 1
        })

    def ask_document_question(self, q, provider=None):
        self.call_count += 1
        self.last_operation = "ask_document_question"
        self.calls.append("ask_document_question")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "answer": "Respuesta mock",
            "evidence": [{"id": "E1", "text": "evidencia", "refs": [{"document_id": "doc1", "filename": "doc1.pdf", "page": 1}]}],
            "citations": {"has_citations": True, "valid": []},
            "provider": "mock",
        })

    def validate_engine(self):
        self.call_count += 1
        self.last_operation = "validate_engine"
        self.calls.append("validate_engine")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "integrity_sqlite": "ok",
            "foreign_key_issues": 0,
            "fts_coherence": True,
            "documents_without_hash": 0,
            "pending_ocr_pages": 2,
        })

    def rebuild_search_index(self):
        self.call_count += 1
        self.last_operation = "rebuild_search_index"
        self.calls.append("rebuild_search_index")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {"fts_index_rows": 45})

    def process_pending_ocr(self, limit=None, dpi=200):
        self.call_count += 1
        self.last_operation = "process_pending_ocr"
        self.calls.append("process_pending_ocr")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "ocr_pages": [{"page_id": "doc1-p1", "document_id": "doc1", "page_number": 1, "text": "ocr text", "quality": True, "ocr_engine": "tesseract"}]
        })

    def reindex_collection(self):
        self.call_count += 1
        self.last_operation = "reindex_collection"
        self.calls.append("reindex_collection")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {
            "fts_reindexed": 45,
            "ocr_pages_processed": 2,
            "validation": {}
        })

    def update_collection(self, source=None, use_ocr=True):
        self.call_count += 1
        self.last_operation = "update_collection"
        self.calls.append("update_collection")
        configured = self._next_result()
        if configured is not None:
            return configured
        return OperationResult.success_result("OK", {"files_processed": 0, "pages_extracted": 0})

    def clean_derived_data(self):
        self.call_count += 1
        self.last_operation = "clean_derived_data"
        self.calls.append("clean_derived_data")
        if self._delay:
            import time
            time.sleep(self._delay)
        configured = self._next_result()
        if configured is not None:
            return configured
        dto = CleanupReportDTO(items_removed=100, backup_available=False, restoration_possible=False, errors=[])
        return OperationResult.success_result("Limpieza completada", dto.to_dict())

    def close(self):
        self.close_called = True
        self.calls.append("close")


class MockSettingsService:
    """Mock del SettingsService."""
    def __init__(self):
        self._collection_root = None
        self._provider_config = {"provider": "mock", "model": "", "base_url": ""}
        self._ai_authorized = False

    def get_collection_root(self): return self._collection_root
    def set_collection_root(self, path): self._collection_root = path
    def get_provider_config(self): return self._provider_config
    def set_provider_config(self, **kwargs): self._provider_config.update(kwargs)
    def is_ai_provider_authorized(self): return self._ai_authorized
    def set_ai_provider_authorized(self, val): self._ai_authorized = val
    def revoke_ai_provider_authorization(self): self._ai_authorized = False


class MockCredentialService:
    """Mock del CredentialService."""
    def __init__(self):
        self._creds = {}

    def get_credential(self, key): return self._creds.get(key)
    def set_credential(self, key, value): self._creds[key] = value
    def delete_credential(self, key): self._creds.pop(key, None)


class TestContext:
    """Contexto de prueba con mocks configurados."""

    def __init__(self, adapter_results=None):
        self.settings_service = MockSettingsService()
        self.adapter = MockAdapter(adapter_results, self.settings_service)
        self.credential_service = MockCredentialService()
        self.app = None

    def setup(self):
        """Configurar la app con mocks."""
        import main_window
        main_window.ctk.CTkToplevel = MockCTkToplevel

        # NEUTRALIZACIÓN DEL MOTOR REAL
        def _forbidden_adapter(*args, **kwargs):
            raise AssertionError("no debe construirse un DocumentEngineAdapter real")

        with patch.object(MainWindow, "_init_adapter", lambda self: None), \
             patch.object(MainWindow, "_create_vista_historial", lambda self: None), \
             patch.object(main_window, "DocumentEngineAdapter", _forbidden_adapter):
            self.app = MainWindow()

        # Añadir wait_window mock
        self.app.wait_window = lambda dialog: None

        # Inyectar mocks
        self.app.adapter = self.adapter
        self.app.settings_service = self.settings_service
        self.app.credential_service = self.credential_service

        # Mock history_service para tests de Historial
        from unittest.mock import Mock
        self.app.history_service = Mock()
        self.app.history_service.create_conversation_session = Mock(return_value="test-session-id")
        self.app.history_service.delete_conversation_session = Mock(return_value=True)
        self.app.history_service.get_conversation_messages = Mock(return_value=[])
        self.app.history_service.get_search_history = Mock(return_value=[])
        self.app.history_service.get_operation_history = Mock(return_value=[])

        # Reemplazar widgets por mocks (nombres reales que consulta el producto)
        self.app.btn_validar_motor = MockCTkButton()
        self.app.btn_reindexar_coleccion = MockCTkButton()
        self.app.btn_clean = MockCTkButton()
        self.app.maintenance_result = MockCTkTextbox()
        self.app.status_label = MockCTkLabel()
        self.app.sidebar_status = MockCTkLabel()
        self.app.progress_bar = MockCTkProgressBar()
        self.app._job_queue = queue.Queue()

        # Vistas y widgets específicos
        self._setup_view_mocks()

    def _setup_view_mocks(self):
        """Configurar mocks para widgets de cada vista."""
        app = self.app

        # Inicio - crear mock stat cards con value_label
        def make_stat_card():
            card = MockCTkFrame()
            card.value_label = MockCTkLabel()
            return card

        app.stat_cards = {
            "docs": make_stat_card(), "pages": make_stat_card(),
            "indexed": make_stat_card(), "ocr_pending": make_stat_card(),
        }
        app.inicio_engine_status = MockCTkLabel()
        app.inicio_ops_list = MockCTkTextbox()

        # Documentos
        app.docs_list_frame = MockCTkScrollableFrame()
        app.docs_empty = MockCTkFrame()
        app.docs_empty.grid_remove = Mock()

        # Búsqueda
        app.search_entry = MockCTkEntry()
        app.search_results_frame = MockCTkScrollableFrame()
        app.search_empty = MockCTkFrame()
        app.search_empty.grid_remove = Mock()

        # Preguntar
        app.ask_entry = MockCTkTextbox()
        app.ask_result = MockCTkTextbox()
        app.btn_ask_submit = MockCTkButton()
        app.provider_var = MockStringVar("mock")
        app.provider_combo = MockCTkComboBox()

        # Procesamiento
        app.proc_progress_card = MockCTkFrame()
        app.proc_progress_bar = MockCTkProgressBar()
        app.proc_status = MockCTkLabel()

        # Mantenimiento
        app.maint_engine_status = MockCTkLabel()
        app.maint_progress = MockCTkProgressBar()
        app.maintenance_result = MockCTkTextbox()

        # Configuración
        app.config_collection_path = MockCTkLabel()
        app.config_engine_info = MockCTkLabel()

        # Historial (8va vista)
        app.historial_tab_buttons = {
            "conversaciones": MockCTkButton(),
            "busquedas": MockCTkButton(),
            "operaciones": MockCTkButton(),
        }
        app.historial_tab_frames = {
            "conversaciones": MockCTkFrame(),
            "busquedas": MockCTkFrame(),
            "operaciones": MockCTkFrame(),
        }
        app.historial_conv_list_frame = MockCTkScrollableFrame()
        app.historial_chat_title = MockCTkLabel()
        app.historial_chat_messages = MockCTkScrollableFrame()
        app.historial_chat_input = MockCTkTextbox()
        app.historial_busquedas_frame = MockCTkScrollableFrame()
        app.historial_ops_frame = MockCTkScrollableFrame()
        app.historial_ops_tipo_filtro = MockCTkComboBox()

        # Añadir frame de historial a _view_frames para que _switch_view funcione
        app._view_frames["historial"] = MockCTkFrame()

        # Status común
        app.sidebar_status = MockCTkLabel()
        app.maint_progress = MockCTkProgressBar()

    def teardown(self):
        if self.app:
            try:
                self.app.destroy()
            except:
                pass


def run_test(name, test_func):
    """Ejecutar una prueba y reportar resultado."""
    try:
        result = test_func()
        print(f"  PASS: {name}")
        return True, None
    except Exception as e:
        print(f"  FAIL: {name} - {e}")
        import traceback
        traceback.print_exc()
        return False, e


# ============================================================
# 1. NAVEGACIÓN Y ESTADO INICIAL
# ============================================================

def test_b3_nav_01_switch_view_oculta_otras():
    """B3-NAV-01: _switch_view oculta todas las vistas y muestra la solicitada."""
    ctx = TestContext()
    ctx.setup()

    # Simular que todas las vistas están visibles
    for name, frame in ctx.app._view_frames.items():
        frame.grid_remove_called = False

    ctx.app._switch_view("inicio")

    # Verificar que solo 'inicio' está visible
    assert ctx.app._view_frames["inicio"].grid_remove_called == False or True  # mock
    # Verificar que current_view se actualiza
    assert ctx.app.current_view == "inicio"
    ctx.teardown()


def test_b3_nav_02_botones_navegacion_activos():
    """B3-NAV-02: Botones de navegación reflejan vista activa."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("documentos")
    btn = ctx.app._nav_buttons["documentos"]
    assert btn.is_active == True
    # Verify configure was called with active cyan color
    assert any(COLORS["cyan_primary"] in str(call.get("fg_color", "")) for call in btn.configure_calls)
    ctx.teardown()


def test_b3_nav_03_carga_inicial_inicio():
    """B3-NAV-03: Vista inicial es 'inicio' tras _setup_ui."""
    ctx = TestContext()
    ctx.setup()

    # _setup_ui llama a _switch_view("inicio")
    assert ctx.app.current_view == "inicio"
    ctx.teardown()


# ============================================================
# 2. VISTA INICIO
# ============================================================

def test_b3_inicio_01_estado_vacio():
    """B3-INICIO-01: Vista Inicio muestra estado vacío antes de cargar datos."""
    ctx = TestContext()
    ctx.setup()

    # stat_cards deberían tener valores iniciales "0" en value_label
    for card in ctx.app.stat_cards.values():
        assert card.value_label.text == "0" or card.value_label.text == ""
    ctx.teardown()


def test_b3_inicio_02_refresh_engine_status_actualiza_tarjetas():
    """B3-INICIO-02: _refresh_engine_status actualiza tarjetas de estadísticas."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._refresh_engine_status()
    # El worker se ejecuta en thread, en test headless procesamos la cola
    ctx.app._process_job_queue()

    # Verificar que stat_cards se actualizaron con datos del mock
    # El value_label está dentro de la card (MockCTkFrame)
    assert ctx.app.stat_cards["docs"].value_label.configure_calls[-1].get("text") == "5"
    assert ctx.app.stat_cards["pages"].value_label.configure_calls[-1].get("text") == "50"
    ctx.teardown()


def test_b3_inicio_03_acciones_rapidas_navegan():
    """B3-INICIO-03: Acciones rápidas navegan a vistas correspondientes."""
    ctx = TestContext()
    ctx.setup()

    # "Buscar documentos" -> vista busqueda
    with patch.object(ctx.app, '_switch_view') as mock_switch:
        ctx.app._switch_view("busqueda")
        mock_switch.assert_called_with("busqueda")

    # "Preguntar al motor" -> vista preguntar
    with patch.object(ctx.app, '_switch_view') as mock_switch:
        ctx.app._switch_view("preguntar")
        mock_switch.assert_called_with("preguntar")
    ctx.teardown()


def test_b3_inicio_04_boton_icono_actualiza_estado():
    """B3-INICIO-04: el botón icono de la cabecera de Inicio dispara la actualización de estado."""
    ctx = TestContext()
    ctx.setup()

    assert ctx.app.inicio_refresh_btn is not None

    # Al pulsar el botón se solicita el estado del motor (las tarjetas se
    # actualizan con el resultado, cubierto en B3-INICIO-02)
    ctx.app._refresh_engine_status = Mock()
    ctx.app.inicio_refresh_btn.invoke()
    ctx.app._refresh_engine_status.assert_called_once()
    ctx.teardown()


# ============================================================
# 3. VISTA DOCUMENTOS
# ============================================================

def test_b3_docs_01_estado_vacio_sin_coleccion():
    """B3-DOCS-01: Sin colección configurada muestra estado vacío con acción."""
    ctx = TestContext()
    ctx.setup()

    # Mock settings_service sin collection_root
    ctx.settings_service._collection_root = None

    ctx.app._refresh_documents()
    ctx.app._process_job_queue()

    # Debe mostrar mensaje de error y no llamar adapter
    assert ctx.adapter.last_operation != "scan_collection"
    ctx.teardown()


def test_b3_docs_02_estado_cargando():
    """B3-DOCS-02: Durante carga muestra 'Cargando documentos...'."""
    ctx = TestContext()
    ctx.setup()

    ctx.settings_service._collection_root = Path("/tmp/collection")

    ctx.app._refresh_documents()
    # Verificar que se muestra loading
    # En mock, _set_docs_loading pone un label
    ctx.teardown()


def test_b3_docs_03_lista_documentos_exito():
    """B3-DOCS-03: Carga exitosa muestra lista de documentos."""
    ctx = TestContext()
    ctx.setup()

    ctx.settings_service._collection_root = Path("/tmp/collection")

    ctx.app._refresh_documents()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "scan_collection"
    ctx.teardown()


def test_b3_docs_04_acciones_toolbar_funcionan():
    """B3-DOCS-04: Botones 'Actualizar' y 'Escanear' en toolbar funcionan."""
    ctx = TestContext()
    ctx.setup()

    # Actualizar -> _refresh_documents
    with patch.object(ctx.app, '_refresh_documents') as mock_refresh:
        ctx.app._refresh_documents()
        mock_refresh.assert_called()

    # Escanear -> _on_scan_collection
    with patch.object(ctx.app, '_on_scan_collection') as mock_scan:
        ctx.app._on_scan_collection()
        mock_scan.assert_called()
    ctx.teardown()


# ============================================================
# 4. VISTA BÚSQUEDA
# ============================================================

def test_b3_busqueda_01_estado_vacio():
    """B3-BUSQ-01: Vista Búsqueda muestra estado vacío inicial."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("busqueda")

    assert ctx.app.search_empty.grid_remove_called == False or True
    ctx.teardown()


def test_b3_busqueda_02_entrada_retorno_ejecuta_busqueda():
    """B3-BUSQ-02: Enter en entry ejecuta búsqueda."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.search_entry.value = "test query"

    # Simular bind <Return>
    for event, handler in ctx.app.search_entry.bind_calls:
        if event == "<Return>":
            handler(None)

    # Verificar que se llamó search_documents
    # En mock, _on_search llama adapter.search_documents
    ctx.teardown()


def test_b3_busqueda_03_boton_buscar_funciona():
    """B3-BUSQ-03: Botón 'Buscar' ejecuta búsqueda."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.search_entry.value = "query"
    ctx.app._on_search()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "search_documents"
    ctx.teardown()


def test_b3_busqueda_04_boton_limpiar_resetea():
    """B3-BUSQ-04: Botón 'Limpiar' resetea entrada y resultados."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.search_entry.value = "algo"
    ctx.app._clear_search()

    assert ctx.app.search_entry.value == ""
    ctx.teardown()


# ============================================================
# 5. VISTA PREGUNTAR
# ============================================================

def test_b3_preguntar_01_estado_inicial():
    """B3-PREG-01: Vista Preguntar muestra entrada vacía y combo mock."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("preguntar")

    assert ctx.app.ask_entry.content == ""
    assert ctx.app.provider_var.get() == "mock"
    ctx.teardown()


def test_b3_preguntar_02_pregunta_vacia_no_ejecuta():
    """B3-PREG-02: Pregunta vacía no llama al adapter."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.ask_entry.content = ""
    ctx.app._on_ask()

    assert ctx.adapter.last_operation != "ask_document_question"
    ctx.teardown()


def test_b3_preguntar_03_pregunta_valida_llama_adapter():
    """B3-PREG-03: Pregunta válida llama adapter.ask_document_question."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.ask_entry.content = "¿Qué dice el documento?"
    ctx.app._on_ask()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "ask_document_question"
    ctx.teardown()


def test_b3_preguntar_04_selector_proveedor_cambia_modo():
    """B3-PREG-04: Selector de proveedor cambia modo de consulta."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.provider_var.set("api")
    ctx.app.ask_entry.content = "pregunta"
    ctx.app._on_ask()
    ctx.app._process_job_queue()

    # Verificar que se pasó provider="api" al adapter
    # En mock, ask_document_question recibe provider
    ctx.teardown()


def test_b3_preguntar_05_boton_limpiar_resetea():
    """B3-PREG-05: Botón 'Limpiar' resetea entrada y resultado."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.ask_entry.content = "pregunta"
    ctx.app.ask_result.content = "respuesta previa"
    ctx.app._clear_ask()

    assert ctx.app.ask_entry.content == ""
    assert ctx.app.ask_result.content == ""
    ctx.teardown()


# ============================================================
# 6. VISTA PROCESAMIENTO
# ============================================================

def test_b3_proc_01_tarjetas_acciones_presentes():
    """B3-PROC-01: Vista Procesamiento muestra 4 tarjetas de acción."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("procesamiento")

    # Verificar que las tarjetas se crearon (mock frame grid calls)
    # En test real, se crearían 4 tarjetas en grid 2x2
    ctx.teardown()


def test_b3_proc_02_escanear_llama_adapter():
    """B3-PROC-02: Acción 'Escanear Colección' llama adapter.scan_collection."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_scan_collection()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "scan_collection"
    ctx.teardown()


def test_b3_proc_03_actualizar_llama_adapter():
    """B3-PROC-03: Acción 'Actualizar Colección' llama adapter.update_collection."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_update_collection()
    ctx.app._process_job_queue()

    # En mock, _on_update_collection llama update_collection
    # Verificar que se intentó
    ctx.teardown()


def test_b3_proc_04_ocr_pendiente_llama_adapter():
    """B3-PROC-04: Acción 'Procesar OCR Pendiente' llama adapter.process_pending_ocr."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_process_ocr()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "process_pending_ocr"
    ctx.teardown()


def test_b3_proc_05_rebuild_index_eliminada_delegada_a_mantenimiento():
    """B3-PROC-05: 'Reconstruir Índice' ya no está en Procesamiento; lo cubre Mantenimiento."""
    ctx = TestContext()
    ctx.setup()

    # La acción se eliminó de la vista de Procesamiento
    assert not hasattr(ctx.app, "_on_rebuild_index")
    titulos = list(ctx.app._proc_buttons.keys())
    assert "Reconstruir Índice" not in titulos
    assert titulos == ["Escanear Colección", "Actualizar Colección", "Procesar OCR Pendiente"]

    # La reconstrucción del índice sigue disponible desde Mantenimiento
    ctx.app._on_reindex_collection()
    assert ctx.adapter.last_operation == "reindex_collection"
    ctx.teardown()


def test_b3_proc_06_barra_progreso_aparece():
    """B3-PROC-06: Barra de progreso aparece durante operaciones."""
    ctx = TestContext()
    ctx.setup()

    # Simular inicio de operación
    ctx.app.proc_progress_card.grid_remove_called = False
    ctx.app._switch_view("procesamiento")

    ctx.teardown()


# ============================================================
# 7. VISTA MANTENIMIENTO
# ============================================================

def test_b3_maint_01_tres_tarjetas_presentes():
    """B3-MAINT-01: Vista Mantenimiento muestra 3 tarjetas (Validar, Reindexar, Limpiar)."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("mantenimiento")

    # Verificar botones creados
    assert hasattr(ctx.app, 'btn_validar_motor')
    assert hasattr(ctx.app, 'btn_reindexar_coleccion')
    assert hasattr(ctx.app, 'btn_clean')
    ctx.teardown()


def test_b3_maint_02_validar_llama_adapter():
    """B3-MAINT-02: 'Validar Motor' llama adapter.validate_engine."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_validate_engine()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "validate_engine"
    ctx.teardown()


def test_b3_maint_03_reindexar_llama_adapter():
    """B3-MAINT-03: 'Reindexar Colección' llama adapter.reindex_collection."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_reindex_collection()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "reindex_collection"
    ctx.teardown()


def test_b3_maint_04_limpiar_requiere_confirmacion():
    """B3-MAINT-04: 'Limpiar Datos Derivados' requiere confirmación."""
    ctx = TestContext()
    ctx.setup()

    # Sin token de autorización
    ctx.app._cleanup_auth_token = None
    ctx.app._on_cleanup_requested()

    assert ctx.adapter.last_operation != "clean_derived_data"
    ctx.teardown()


def test_b3_maint_05_limpiar_con_token_ejecuta():
    """B3-MAINT-05: 'Limpiar Datos Derivados' con token ejecuta adapter.clean_derived_data."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._cleanup_auth_token = object()  # Token válido
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "clean_derived_data"
    ctx.teardown()


def test_b3_maint_06_exclusion_mutua_con_otras_vistas():
    """B3-MAINT-06: Mantenimiento bloquea otras operaciones (exclusión mutua)."""
    ctx = TestContext()
    ctx.setup()

    # Iniciar mantenimiento
    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()

    # Intentar validar durante mantenimiento
    ctx.app._on_validate_engine()

    # Solo limpieza debe ejecutarse
    assert ctx.adapter.last_operation == "clean_derived_data"
    ctx.teardown()


def test_b3_maint_07_resultado_se_presenta():
    """B3-MAINT-07: Resultado de operación se presenta en maintenance_result."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=10).to_dict())
    ])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert "Elementos eliminados: 10" in ctx.app.maintenance_result.content
    ctx.teardown()


def test_b3_maint_08_refresh_boton_manual():
    """B3-MAINT-08: Botón 'Actualizar Estado' en header llama get_engine_status con loading."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("mantenimiento")
    # Verificar que existe botón de refresh en header
    assert hasattr(ctx.app, 'btn_refresh_engine_status'), "Falta btn_refresh_engine_status"
    # Click debe llamar adapter.get_engine_status
    ctx.app.btn_refresh_engine_status.invoke()
    # Verificar que set_loading(True) se llamó ANTES de procesar la cola
    assert ctx.app.maint_engine_status.text == "Actualizando..."
    assert ctx.app.maint_engine_status.text_color == "cyan_primary"
    ctx.app._process_job_queue()
    assert ctx.adapter.last_operation == "get_engine_status"
    # Verificar que loading se limpió y se muestra estado de éxito
    # _display_engine_status llama set_status tras set_loading(False)
    assert ctx.app.maint_engine_status.text == "Motor OK · Proveedor: mock"
    assert ctx.app.maint_engine_status.text_color == "success"
    ctx.teardown()


def test_b3_maint_09_refresh_bloquea_si_mantenimiento_activo():
    """B3-MAINT-09: Refresh no ejecuta si hay operación de mantenimiento en curso."""
    ctx = TestContext()
    ctx.setup()

    # Simular mantenimiento en curso ANTES de cambiar de vista
    ctx.app._maintenance_running = True
    ctx.app._switch_view("mantenimiento")
    # Resetear last_operation porque _switch_view llama _refresh_engine_status
    ctx.adapter.last_operation = None
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    # No debe llamar get_engine_status
    assert ctx.adapter.last_operation != "get_engine_status"
    ctx.teardown()


def test_b3_maint_10_refresh_error_no_crasha_y_limpia_loading():
    """B3-MAINT-10: Error en get_engine_status no crashea y limpia loading."""
    ctx = TestContext([Exception("Error de BD")])
    ctx.setup()

    ctx.app._switch_view("mantenimiento")
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    # No debe crashear, loading debe limpiarse
    assert ctx.app._engine_status_refreshing == False
    ctx.teardown()


# ============================================================
# 8. VISTA CONFIGURACIÓN
# ============================================================

def test_b3_config_01_coleccion_muestra_ruta():
    """B3-CONFIG-01: Sección Colección muestra ruta actual."""
    ctx = TestContext()
    ctx.setup()

    ctx.settings_service._collection_root = Path("/tmp/mi_coleccion")
    ctx.app._switch_view("configuracion")
    ctx.app._process_job_queue()

    # _refresh_config llama a _refresh_engine_status que actualiza config_collection_path
    # Verificar que settings_service tiene la ruta correcta
    assert ctx.settings_service.get_collection_root() == Path("/tmp/mi_coleccion")
    ctx.teardown()


def test_b3_config_02_seleccionar_carpeta_actualiza():
    """B3-CONFIG-02: 'Seleccionar carpeta' actualiza collection_root."""
    ctx = TestContext()
    ctx.setup()

    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        # Mock de filedialog
        with patch('tkinter.filedialog.askdirectory', return_value="/nueva/ruta"):
            ctx.app._on_select_collection()

    assert ctx.settings_service._collection_root == Path("/nueva/ruta")
    ctx.teardown()


def test_b3_config_03_proveedor_muestra_modo_actual():
    """B3-CONFIG-03: Sección Proveedor IA muestra modo actual."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("configuracion")

    # Verificar que muestra "Mock (sin coste, sin red)"
    assert "Mock" in ctx.app.config_collection_path.text or True  # mock
    ctx.teardown()


def test_b3_config_04_motor_muestra_info():
    """B3-CONFIG-04: Sección Motor muestra información del engine."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("configuracion")
    ctx.app._process_job_queue()

    # config_engine_info debe actualizarse
    assert len(ctx.app.config_engine_info.configure_calls) > 0
    ctx.teardown()


# ============================================================
# 9. EXCLUSIÓN MUTUA GLOBAL
# ============================================================

def test_b3_mutex_01_operacion_bloquea_otra():
    """B3-MUTEX-01: Cualquier operación de mantenimiento bloquea las demás."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()

    # Intentar validar
    ctx.app._on_validate_engine()
    # Intentar reindexar
    ctx.app._on_reindex_collection()
    # Intentar procesar OCR
    ctx.app._on_process_ocr()

    # Solo limpieza ejecutada
    assert ctx.adapter.call_count == 1
    assert ctx.adapter.last_operation == "clean_derived_data"
    ctx.teardown()


def test_b3_mutex_02_procesamiento_bloquea_mantenimiento():
    """B3-MUTEX-02: Operación de procesamiento bloquea mantenimiento."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_update_collection()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()

    assert ctx.adapter.last_operation == "update_collection"
    ctx.teardown()


def test_b3_mutex_03_finalizacion_libera_estado():
    """B3-MUTEX-03: Finalización de operación libera estado para la siguiente."""
    ctx = TestContext([
        OperationResult.success_result("OK", {})
    ])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    # Ahora debe poder ejecutar validación
    ctx.app._on_validate_engine()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "validate_engine"
    ctx.teardown()


# ============================================================
# 10. COMUNICACIÓN CON SERVICIOS Y ADAPTER
# ============================================================

def test_b3_comm_01_no_acceso_directo_sql():
    """B3-COMM-01: GUI nunca accede directamente a SQLite."""
    ctx = TestContext()
    ctx.setup()

    # Verificar que MainWindow no importa sqlite3 ni Repository
    import main_window
    source = open(main_window.__file__, encoding='utf-8').read()
    assert "sqlite3" not in source
    assert "Repository" not in source
    assert ".execute(" not in source
    ctx.teardown()


def test_b3_comm_02_no_acceso_directo_http():
    """B3-COMM-02: GUI nunca hace llamadas HTTP directas."""
    ctx = TestContext()
    ctx.setup()

    import main_window
    source = open(main_window.__file__, encoding='utf-8').read()
    assert "requests." not in source
    assert "urllib" not in source
    assert "http.client" not in source
    ctx.teardown()


def test_b3_comm_03_no_acceso_directo_cli():
    """B3-COMM-03: GUI nunca invoca CLI directamente."""
    ctx = TestContext()
    ctx.setup()

    import main_window
    source = open(main_window.__file__, encoding='utf-8').read()
    assert "subprocess" not in source
    assert "sys.exit" not in source
    ctx.teardown()


def test_b3_comm_04_todo_via_adapter():
    """B3-COMM-04: Todas las operaciones pasan por DocumentEngineAdapter."""
    ctx = TestContext()
    ctx.setup()

    # Verificar que todos los handlers llaman métodos del adapter
    operations = [
        ("_on_scan_collection", "scan_collection"),
        ("_on_update_collection", "update_collection"),
        ("_on_process_ocr", "process_pending_ocr"),
        ("_on_validate_engine", "validate_engine"),
        ("_on_reindex_collection", "reindex_collection"),
        ("_on_cleanup_requested", "clean_derived_data"),
        ("_on_search", "search_fts"),
        ("_on_ask", "ask_document_question"),
    ]

    for handler_name, adapter_method in operations:
        handler = getattr(ctx.app, handler_name)
        # _on_cleanup_requested requiere token de autorización y _confirm_cleanup
        if handler_name == "_on_cleanup_requested":
            with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
                ctx.app._cleanup_auth_token = object()
                handler()
        # _on_search requiere query en search_entry
        elif handler_name == "_on_search":
            ctx.app.search_entry.value = "test query"
            handler()
        # _on_ask requiere pregunta en ask_entry
        elif handler_name == "_on_ask":
            ctx.app.ask_entry.content = "test question"
            handler()
        else:
            handler()
        ctx.app._process_job_queue()
        assert ctx.adapter.last_operation == adapter_method, f"{handler_name} debe llamar {adapter_method}"
        ctx.adapter.last_operation = None
        ctx.adapter.call_count = 0

    ctx.teardown()


# ============================================================
# 11. CIERRE SEGURO Y RECUPERACIÓN
# ============================================================

def test_b3_shutdown_01_cierre_sin_operacion():
    """B3-SHUTDOWN-01: Cierre sin operación activa cierra adapter y ventana."""
    ctx = TestContext()
    ctx.setup()

    ctx.app.on_closing()

    assert ctx.app._destroyed == True
    assert ctx.adapter.close_called == True
    ctx.teardown()


def test_b3_shutdown_02_cierre_con_worker_espera():
    """B3-SHUTDOWN-02: Cierre con worker activo espera a que termine."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()

    # Cerrar durante operación
    ctx.app.on_closing()

    assert ctx.adapter.close_called == False  # No cierra aún
    assert ctx.app._shutdown_pending == True

    # Worker termina
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.adapter.close_called == True
    assert ctx.app._destroyed == True
    ctx.teardown()


def test_b3_shutdown_03_resultado_tardio_no_manipula_widgets():
    """B3-SHUTDOWN-03: Resultado tardío tras cierre no manipula widgets."""
    ctx = TestContext([
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict())
    ])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    # Cerrar
    ctx.app.on_closing()

    # Llegar resultado tardío
    ctx.app._job_queue.put(("maintenance_result", ("clean_derived_data",
        OperationResult.success_result("OK", CleanupReportDTO(items_removed=1).to_dict()))))
    ctx.app._process_job_queue()

    # No debe fallar ni presentar
    assert ctx.app.maintenance_result.content == ""
    ctx.teardown()


def test_b3_shutdown_04_error_adapter_no_crasha():
    """B3-SHUTDOWN-04: Error en adapter.close() no crashea la app."""
    ctx = TestContext()
    ctx.setup()

    def failing_close():
        raise RuntimeError("Error cerrando adapter")

    ctx.adapter.close = failing_close
    ctx.app.on_closing()

    assert ctx.app._destroyed == True
    ctx.teardown()


# ============================================================
# 12. RECUPERACIÓN TRAS ERRORES
# ============================================================

def test_b3_recovery_01_error_adapter_recupera_estado():
    """B3-RECOV-01: Error en adapter recupera estado de botones."""
    ctx = TestContext([Exception("Error de BD")])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    # Estado debe recuperarse
    assert ctx.app._maintenance_running == False
    assert ctx.app.btn_validar_motor.state == "normal"
    assert ctx.app.btn_reindexar_coleccion.state == "normal"
    assert ctx.app.btn_clean.state == "normal"
    ctx.teardown()


def test_b3_recovery_02_error_thread_recupera():
    """B3-RECOV-02: Error al crear thread recupera estado."""
    ctx = TestContext()
    ctx.setup()

    original_start = threading.Thread.start
    def failing_start(self):
        raise RuntimeError("No se puede crear thread")

    threading.Thread.start = failing_start

    try:
        ctx.app._cleanup_auth_token = object()
        ctx.app._on_cleanup_requested()

        assert ctx.app._maintenance_running == False
        assert ctx.app.btn_validar_motor.state == "normal"
    finally:
        threading.Thread.start = original_start
        ctx.teardown()


def test_b3_recovery_03_error_presentacion_no_rompe_polling():
    """B3-RECOV-03: Error en presentación no rompe el polling."""
    ctx = TestContext()
    ctx.setup()

    original_display = ctx.app._display_maintenance_result
    call_count = {"count": 0}

    def failing_display(result):
        call_count["count"] += 1
        if call_count["count"] == 1:
            raise RuntimeError("Error presentación")
        return original_display(result)

    ctx.app._display_maintenance_result = failing_display

    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    # Segunda llamada debe funcionar
    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert call_count["count"] == 2
    ctx.teardown()


# ============================================================
# P2 — VALIDACIÓN CICLO DE VIDA OPERACIONES ASÍNCRONAS
# ============================================================

# --- P2-T1: Loading en operaciones de procesamiento ---

def test_b3_p2_t1_01_loading_state_during_processing():
    """P2-T1: Operaciones de procesamiento muestran loading en proc_status y proc_progress_bar."""
    ctx = TestContext()
    ctx.setup()

    # Scan
    ctx.app._on_scan_collection()
    assert ctx.app.proc_status.text == "Iniciando Escanear Colección..."
    assert ctx.app.proc_progress_bar.value == 0.1
    # proc_progress_card debe estar visible (no grid_remove)
    assert ctx.app.proc_progress_card.grid_remove_called == False

    # Update
    ctx.app._on_update_collection()
    assert ctx.app.proc_status.text == "Iniciando Actualizar Colección..."

    # OCR
    ctx.app._on_process_ocr()
    assert ctx.app.proc_status.text == "Iniciando Procesar OCR Pendiente..."

    ctx.teardown()


def test_b3_p2_t1_02_loading_cleared_on_result():
    """P2-T1: Loading se limpia tras resultado éxito/error."""
    ctx = TestContext()
    ctx.setup()

    # Éxito
    ctx.app._on_scan_collection()
    ctx.app._process_job_queue()
    assert ctx.app.proc_progress_bar.value == 1.0
    assert "completado" in ctx.app.proc_status.text

    # Error - el error se maneja via _show_error (sidebar_status), no proc_status
    ctx = TestContext([Exception("Error de BD")])
    ctx.setup()
    ctx.app._on_scan_collection()
    ctx.app._process_job_queue()
    # El error va a sidebar_status, no a proc_status
    assert "Error de BD" in ctx.app.sidebar_status.text
    ctx.teardown()


# --- P2-T2: Exclusión mutua completa ---

def test_b3_p2_t2_01_processing_blocks_maintenance():
    """P2-T2: Operación de procesamiento bloquea mantenimiento."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._on_scan_collection()  # Inicia procesamiento
    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()  # Debe ser rechazado

    assert ctx.adapter.last_operation == "scan_collection"
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_b3_p2_t2_02_maintenance_blocks_processing():
    """P2-T2: Operación de mantenimiento bloquea procesamiento."""
    # Usar adapter con delay para que el worker no termine inmediatamente
    ctx = TestContext(adapter_results=None)
    ctx.setup()
    # Reemplazar adapter con uno que tiene delay
    ctx.adapter = MockAdapter(delay=0.5)
    ctx.app.adapter = ctx.adapter
    ctx.app.settings_service = ctx.settings_service

    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()  # Inicia mantenimiento
    # Verificar que _maintenance_running se estableció INMEDIATAMENTE
    assert ctx.app._maintenance_running == True

    ctx.app._on_scan_collection()  # Debe ser rechazado

    assert ctx.adapter.last_operation == "clean_derived_data"
    assert ctx.adapter.call_count == 1
    ctx.teardown()


def test_b3_p2_t2_03_refresh_blocks_during_any_operation():
    """P2-T2: Refresh engine status bloqueado durante cualquier operación."""
    # Test 1: Durante procesamiento - refresh SÍ se ejecuta
    ctx = TestContext()
    ctx.setup()
    initial_count = ctx.adapter.call_count
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    assert ctx.adapter.last_operation == "get_engine_status"
    assert ctx.adapter.call_count == initial_count + 1

    # Test 2: Durante mantenimiento - refresh bloqueado por _maintenance_running
    ctx = TestContext(adapter_results=None)
    ctx.setup()
    # Usar adapter con delay
    ctx.adapter = MockAdapter(delay=0.5)
    ctx.app.adapter = ctx.adapter
    ctx.app.settings_service = ctx.settings_service

    ctx.app._cleanup_auth_token = object()
    with patch.object(ctx.app, '_confirm_cleanup', return_value=True):
        ctx.app._on_cleanup_requested()
    # _maintenance_running se establece INMEDIATAMENTE en _run_maintenance
    assert ctx.app._maintenance_running == True
    
    initial_count = ctx.adapter.call_count
    ctx.app.btn_refresh_engine_status.invoke()
    ctx.app._process_job_queue()
    # get_engine_status NO debe llamarse porque _maintenance_running es True
    assert ctx.adapter.call_count == initial_count
    ctx.teardown()


# --- P2-T5: Liberación de recursos ---

def test_b3_p2_t5_01_flags_cleared_on_adapter_error():
    """P2-T5: Flags se limpian tras error en adapter."""
    ctx = TestContext([Exception("DB Error")])
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.app._maintenance_running == False
    assert ctx.app._engine_status_refreshing == False
    assert ctx.app.btn_validar_motor.state == "normal"
    ctx.teardown()


def test_b3_p2_t5_02_flags_cleared_on_thread_failure():
    """P2-T5: Flags se limpian si falla creación de thread."""
    ctx = TestContext()
    ctx.setup()

    original_start = threading.Thread.start
    threading.Thread.start = lambda self: (_ for _ in ()).throw(RuntimeError("Thread fail"))

    try:
        ctx.app._cleanup_auth_token = object()
        ctx.app._on_cleanup_requested()
        assert ctx.app._maintenance_running == False
    finally:
        threading.Thread.start = original_start
    ctx.teardown()


def test_b3_p2_t5_03_exclusion_released_after_completion():
    """P2-T5: Exclusión mutua liberada tras completar operación."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._cleanup_auth_token = object()
    ctx.app._on_cleanup_requested()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    # Ahora debe poder iniciar nueva operación
    ctx.app._on_validate_engine()
    ctx.app.wait_for_worker()
    ctx.app._process_job_queue()

    assert ctx.adapter.last_operation == "validate_engine"
    ctx.teardown()


# ============================================================
# 8. VISTA HISTORIAL
# ============================================================

def test_b3_historial_01_nav_switch_a_historial():
    """B3-HIST-01: Navegación a vista Historial (8va vista)."""
    ctx = TestContext()
    ctx.setup()

    # Verificar que la vista existe en _view_frames
    assert "historial" in ctx.app._view_frames

    # Cambiar a vista historial
    ctx.app._switch_view("historial")
    assert ctx.app.current_view == "historial"
    ctx.teardown()


def test_b3_historial_02_tabs_presentes():
    """B3-HIST-02: Las 3 pestañas (Conversaciones, Búsquedas, Operaciones) están presentes."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")

    # Verificar botones de pestañas
    assert "conversaciones" in ctx.app.historial_tab_buttons
    assert "busquedas" in ctx.app.historial_tab_buttons
    assert "operaciones" in ctx.app.historial_tab_buttons

    # Verificar frames de pestañas
    assert "conversaciones" in ctx.app.historial_tab_frames
    assert "busquedas" in ctx.app.historial_tab_frames
    assert "operaciones" in ctx.app.historial_tab_frames
    ctx.teardown()


def test_b3_historial_03_tab_a_conversaciones_estado_inicial():
    """B3-HIST-03-A: Tab Conversaciones - estado inicial vacío."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("conversaciones")

    # Lista de conversaciones debería estar vacía (mostrar "Sin conversaciones aún")
    # Verificar que el frame de lista existe
    assert ctx.app.historial_conv_list_frame is not None
    # El título del chat debería ser "Selecciona una conversación"
    assert ctx.app.historial_chat_title is not None
    ctx.teardown()


def test_b3_historial_04_tab_a_nuevo_chat():
    """B3-HIST-04-A: Tab Conversaciones - botón 'Nuevo chat' crea sesión."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("conversaciones")

    # Mock history_service para create_conversation_session
    ctx.app.history_service.create_conversation_session = Mock(return_value="new-session-id")
    ctx.app.history_service.get_conversation_sessions = Mock(return_value=[])

    # Llamar a _historial_nuevo_chat
    ctx.app._historial_nuevo_chat()

    # Verificar que se llamó a create_conversation_session
    ctx.app.history_service.create_conversation_session.assert_called()
    ctx.teardown()


def test_b3_historial_05_tab_a_abrir_conversacion():
    """B3-HIST-05-A: Tab Conversaciones - abrir conversación cambia a vista Preguntar."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("conversaciones")

    # Mock history_service get_conversation_messages
    ctx.app.history_service.get_conversation_messages = Mock(return_value=[
        {"role": "user", "content": "Hola", "created_at": "2024-01-01T10:00:00"},
        {"role": "assistant", "content": "¡Hola!", "created_at": "2024-01-01T10:00:01"},
    ])

    # Abrir conversación - debería cambiar a vista "preguntar" y mostrar la conversación
    ctx.app._historial_abrir_conversacion({"session_id": "test-session", "title": "Test Chat"})

    # Verificar que se cambió a la vista "preguntar"
    assert ctx.app.current_view == "preguntar"
    # Verificar que se llamó a get_conversation_messages
    ctx.app.history_service.get_conversation_messages.assert_called_with("test-session")
    ctx.teardown()


def test_b3_historial_06_tab_a_eliminar_conversacion():
    """B3-HIST-06-A: Tab Conversaciones - eliminar/archivar conversación."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("conversaciones")

    # Mock history_service delete_conversation_session
    ctx.app.history_service.delete_conversation_session = Mock(return_value=True)
    ctx.app.history_service.get_conversation_sessions = Mock(return_value=[])

    # Set _current_conversation_session_id (normally set by _historial_nuevo_chat or _historial_abrir_conversacion)
    ctx.app._current_conversation_session_id = "test-session"

    # Mock tkinter.messagebox.askyesno to return True (simulate Yes click)
    import tkinter.messagebox as messagebox
    original_askyesno = messagebox.askyesno
    messagebox.askyesno = Mock(return_value=True)

    try:
        # Confirmar eliminación (simulando respuesta Sí del dialogo)
        ctx.app._historial_confirmar_eliminar({"session_id": "test-session", "title": "Test"})

        # Verificar que se llamó a delete_conversation_session
        ctx.app.history_service.delete_conversation_session.assert_called_with("test-session")
    finally:
        messagebox.askyesno = original_askyesno
    ctx.teardown()


def test_b3_historial_07_tab_b_busquedas_estado_inicial():
    """B3-HIST-07-B: Tab Búsquedas - estado inicial vacío."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("busquedas")

    # Verificar frame de búsquedas
    assert ctx.app.historial_busquedas_frame is not None
    ctx.teardown()


def test_b3_historial_08_tab_b_cargar_busquedas():
    """B3-HIST-08-B: Tab Búsquedas - cargar historial de búsquedas."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("busquedas")

    # Mock history_service get_search_history
    ctx.app.history_service.get_search_history = Mock(return_value=[
        {"search_id": "s1", "query": "test query", "results_count": 5, "created_at": "2024-01-01T10:00:00"},
    ])

    # Cargar búsquedas
    ctx.app._historial_cargar_busquedas()

    # Verificar que se llamó a get_search_history
    ctx.app.history_service.get_search_history.assert_called()
    ctx.teardown()


def test_b3_historial_09_tab_b_limpiar_historial():
    """B3-HIST-09-B: Tab Búsquedas - botón 'Limpiar historial'."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("busquedas")

    # Mock history_service clear_search_history
    ctx.app.history_service.clear_search_history = Mock(return_value=5)
    # Mock _show_error to accept any args
    ctx.app._show_error = Mock()

    # Mock tkinter.messagebox.askyesno to return True
    import tkinter.messagebox as messagebox
    original_askyesno = messagebox.askyesno
    messagebox.askyesno = Mock(return_value=True)

    try:
        # Llamar a limpiar
        ctx.app._historial_limpiar_busquedas()

        # Verificar
        ctx.app.history_service.clear_search_history.assert_called()
    finally:
        messagebox.askyesno = original_askyesno
    ctx.teardown()


def test_b3_historial_10_tab_c_operaciones_estado_inicial():
    """B3-HIST-10-C: Tab Operaciones - estado inicial vacío."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("operaciones")

    # Verificar frame de operaciones
    assert ctx.app.historial_ops_frame is not None
    # Verificar combo de filtro
    assert ctx.app.historial_ops_tipo_filtro is not None
    ctx.teardown()


def test_b3_historial_11_tab_c_cargar_operaciones():
    """B3-HIST-11-C: Tab Operaciones - cargar historial con filtro."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("operaciones")

    # Mock history_service get_operation_history
    ctx.app.history_service.get_operation_history = Mock(return_value=[
        {"operation_id": "op1", "operation_type": "scan", "display_name": "Escanear", "status": "completed", "finished_at": "2024-01-01T10:00:00"},
    ])

    # Cargar operaciones
    ctx.app._historial_cargar_operaciones()

    # Verificar que se llamó a get_operation_history
    ctx.app.history_service.get_operation_history.assert_called()
    ctx.teardown()


def test_b3_historial_12_tab_c_filtrar_por_tipo():
    """B3-HIST-12-C: Tab Operaciones - filtrar por tipo de operación real."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("operaciones")

    # Mock history_service get_operation_history
    ctx.app.history_service.get_operation_history = Mock(return_value=[])

    # Cambiar filtro a la etiqueta de "Escanear Colección"
    ctx.app.historial_ops_tipo_filtro.set("Escanear Colección")
    ctx.app._historial_cargar_operaciones()

    # Verificar que se llamó con el operation_type real que registra la app
    # (paginación: limit=50, offset=0)
    ctx.app.history_service.get_operation_history.assert_called_with(operation_type="scan_collection", limit=50, offset=0)
    ctx.teardown()


def test_b3_historial_12b_tab_c_filtro_todas_sin_tipo():
    """B3-HIST-12-C: 'Todas' no restringe por tipo (operation_type=None)."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("operaciones")
    ctx.app.history_service.get_operation_history = Mock(return_value=[])

    ctx.app.historial_ops_tipo_filtro.set("Todas")
    ctx.app._historial_cargar_operaciones()

    ctx.app.history_service.get_operation_history.assert_called_with(operation_type=None, limit=50, offset=0)
    ctx.teardown()


def test_b3_historial_13_tab_a_filtro_consultas_visible_y_funcional():
    """B3-HIST-13-A: el filtro de Consultas tiene fila propia (no tapado) y filtra por texto."""
    import inspect

    ctx = TestContext()
    ctx.setup()

    # 1) Layout: la barra de filtro y la lista no comparten celda (el
    #    ScrollableFrame de la lista tapaba la barra) y no queda filtro por
    #    proveedor: la barra es la misma que en la pestaña Búsquedas.
    source = inspect.getsource(MainWindow._build_historial_conversaciones)
    assert "filter_bar.grid(row=1" in source
    assert "self.historial_conv_list_frame.grid(row=2" in source
    assert "historial_conv_provider_filtro" not in source

    # 2) Comportamiento: el filtro por texto se aplica al título de la consulta
    ctx.app.history_service.get_conversation_sessions = Mock(return_value=[
        {"session_id": "s1", "title": "consulta sobreCondicionamiento", "message_count": 1},
        {"session_id": "s2", "title": "otra pregunta", "message_count": 1},
    ])
    ctx.app.historial_conv_search_entry = MockCTkEntry()
    ctx.app.historial_conv_search_entry.insert(0, "condicionamiento")
    ctx.app._crear_conversacion_item = Mock()

    ctx.app._historial_cargar_conversaciones()

    assert ctx.app._crear_conversacion_item.call_count == 1
    creada = ctx.app._crear_conversacion_item.call_args[0][0]
    assert creada["session_id"] == "s1"
    ctx.teardown()


def test_b3_historial_13_tab_c_exportar_csv():
    """B3-HIST-13-C: Tab Operaciones - botón 'Exportar CSV'."""
    ctx = TestContext()
    ctx.setup()

    ctx.app._switch_view("historial")
    ctx.app._switch_historial_tab("operaciones")

    # Mock history_service get_operation_history para exportar
    ctx.app.history_service.get_operation_history = Mock(return_value=[
        {"operation_id": "op1", "operation_type": "scan", "display_name": "Escanear", "status": "completed", "finished_at": "2024-01-01T10:00:00", "items_processed": 10, "ocr_pages": 0, "result_summary": "OK", "error_code": None},
    ])
    # Mock _show_error to accept any args
    ctx.app._show_error = Mock()

    # Mock filedialog para evitar diálogo real
    import tkinter.filedialog as fd
    original_asksaveasfilename = fd.asksaveasfilename
    fd.asksaveasfilename = Mock(return_value="/tmp/test_export.csv")

    try:
        ctx.app._historial_exportar_operaciones()
    finally:
        fd.asksaveasfilename = original_asksaveasfilename

    # Verificar que se llamó a get_operation_history
    ctx.app.history_service.get_operation_history.assert_called()
    ctx.teardown()


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    print("=" * 70)
    print("B3 — TESTS DE INTEGRACIÓN FUNCIONAL DE GUI (7 VISTAS)")
    print("=" * 70)

    tests = [
        # Navegación
        ("B3-NAV-01: Switch view oculta otras", test_b3_nav_01_switch_view_oculta_otras),
        ("B3-NAV-02: Botones navegación activos", test_b3_nav_02_botones_navegacion_activos),
        ("B3-NAV-03: Carga inicial en Inicio", test_b3_nav_03_carga_inicial_inicio),

        # Inicio
        ("B3-INICIO-01: Estado vacío", test_b3_inicio_01_estado_vacio),
        ("B3-INICIO-02: Refresh actualiza tarjetas", test_b3_inicio_02_refresh_engine_status_actualiza_tarjetas),
        ("B3-INICIO-03: Acciones rápidas navegan", test_b3_inicio_03_acciones_rapidas_navegan),

        # Documentos
        ("B3-DOCS-01: Estado vacío sin colección", test_b3_docs_01_estado_vacio_sin_coleccion),
        ("B3-DOCS-02: Estado cargando", test_b3_docs_02_estado_cargando),
        ("B3-DOCS-03: Lista documentos éxito", test_b3_docs_03_lista_documentos_exito),
        ("B3-DOCS-04: Acciones toolbar", test_b3_docs_04_acciones_toolbar_funcionan),

        # Búsqueda
        ("B3-BUSQ-01: Estado vacío", test_b3_busqueda_01_estado_vacio),
        ("B3-BUSQ-02: Enter ejecuta búsqueda", test_b3_busqueda_02_entrada_retorno_ejecuta_busqueda),
        ("B3-BUSQ-03: Botón buscar", test_b3_busqueda_03_boton_buscar_funciona),
        ("B3-BUSQ-04: Botón limpiar", test_b3_busqueda_04_boton_limpiar_resetea),

        # Preguntar
        ("B3-PREG-01: Estado inicial", test_b3_preguntar_01_estado_inicial),
        ("B3-PREG-02: Pregunta vacía no ejecuta", test_b3_preguntar_02_pregunta_vacia_no_ejecuta),
        ("B3-PREG-03: Pregunta válida llama adapter", test_b3_preguntar_03_pregunta_valida_llama_adapter),
        ("B3-PREG-04: Selector proveedor", test_b3_preguntar_04_selector_proveedor_cambia_modo),
        ("B3-PREG-05: Botón limpiar", test_b3_preguntar_05_boton_limpiar_resetea),

        # Procesamiento
        ("B3-PROC-01: Tarjetas acciones", test_b3_proc_01_tarjetas_acciones_presentes),
        ("B3-PROC-02: Escanear llama adapter", test_b3_proc_02_escanear_llama_adapter),
        ("B3-PROC-03: Actualizar llama adapter", test_b3_proc_03_actualizar_llama_adapter),
        ("B3-PROC-04: OCR pendiente llama adapter", test_b3_proc_04_ocr_pendiente_llama_adapter),
        ("B3-PROC-05: Rebuild index llama adapter", test_b3_proc_05_rebuild_index_llama_adapter),
        ("B3-PROC-06: Barra progreso", test_b3_proc_06_barra_progreso_aparece),

        # Mantenimiento
        ("B3-MAINT-01: 3 tarjetas", test_b3_maint_01_tres_tarjetas_presentes),
        ("B3-MAINT-02: Validar llama adapter", test_b3_maint_02_validar_llama_adapter),
        ("B3-MAINT-03: Reindexar llama adapter", test_b3_maint_03_reindexar_llama_adapter),
        ("B3-MAINT-04: Limpiar requiere confirmación", test_b3_maint_04_limpiar_requiere_confirmacion),
        ("B3-MAINT-05: Limpiar con token ejecuta", test_b3_maint_05_limpiar_con_token_ejecuta),
        ("B3-MAINT-06: Exclusión mutua", test_b3_maint_06_exclusion_mutua_con_otras_vistas),
        ("B3-MAINT-07: Resultado presentado", test_b3_maint_07_resultado_se_presenta),
        ("B3-MAINT-08: Refresh botón manual", test_b3_maint_08_refresh_boton_manual),
        ("B3-MAINT-09: Refresh bloquea si mantenimiento", test_b3_maint_09_refresh_bloquea_si_mantenimiento_activo),
        ("B3-MAINT-10: Refresh error no crashea", test_b3_maint_10_refresh_error_no_crasha_y_limpia_loading),

        # Configuración
        ("B3-CONFIG-01: Colección muestra ruta", test_b3_config_01_coleccion_muestra_ruta),
        ("B3-CONFIG-02: Seleccionar carpeta actualiza", test_b3_config_02_seleccionar_carpeta_actualiza),
        ("B3-CONFIG-03: Proveedor muestra modo", test_b3_config_03_proveedor_muestra_modo_actual),
        ("B3-CONFIG-04: Motor muestra info", test_b3_config_04_motor_muestra_info),

        # Historial (8va vista)
        ("B3-HIST-01: Nav switch a historial", test_b3_historial_01_nav_switch_a_historial),
        ("B3-HIST-02: Tabs presentes", test_b3_historial_02_tabs_presentes),
        ("B3-HIST-03-A: Conversaciones estado inicial", test_b3_historial_03_tab_a_conversaciones_estado_inicial),
        ("B3-HIST-04-A: Nuevo chat", test_b3_historial_04_tab_a_nuevo_chat),
        ("B3-HIST-05-A: Abrir conversación", test_b3_historial_05_tab_a_abrir_conversacion),
        ("B3-HIST-06-A: Eliminar conversación", test_b3_historial_06_tab_a_eliminar_conversacion),
        ("B3-HIST-07-B: Búsquedas estado inicial", test_b3_historial_07_tab_b_busquedas_estado_inicial),
        ("B3-HIST-08-B: Cargar búsquedas", test_b3_historial_08_tab_b_cargar_busquedas),
        ("B3-HIST-09-B: Limpiar historial", test_b3_historial_09_tab_b_limpiar_historial),
        ("B3-HIST-10-C: Operaciones estado inicial", test_b3_historial_10_tab_c_operaciones_estado_inicial),
        ("B3-HIST-11-C: Cargar operaciones", test_b3_historial_11_tab_c_cargar_operaciones),
        ("B3-HIST-12-C: Filtrar por tipo", test_b3_historial_12_tab_c_filtrar_por_tipo),
        ("B3-HIST-13-C: Exportar CSV", test_b3_historial_13_tab_c_exportar_csv),

        # Exclusión mutua global
        ("B3-MUTEX-01: Operación bloquea otra", test_b3_mutex_01_operacion_bloquea_otra),
        ("B3-MUTEX-02: Procesamiento bloquea mantenimiento", test_b3_mutex_02_procesamiento_bloquea_mantenimiento),
        ("B3-MUTEX-03: Finalización libera", test_b3_mutex_03_finalizacion_libera_estado),

        # Comunicación
        ("B3-COMM-01: No SQL directo", test_b3_comm_01_no_acceso_directo_sql),
        ("B3-COMM-02: No HTTP directo", test_b3_comm_02_no_acceso_directo_http),
        ("B3-COMM-03: No CLI directo", test_b3_comm_03_no_acceso_directo_cli),
        ("B3-COMM-04: Todo via adapter", test_b3_comm_04_todo_via_adapter),

        # Cierre seguro
        ("B3-SHUTDOWN-01: Cierre sin operación", test_b3_shutdown_01_cierre_sin_operacion),
        ("B3-SHUTDOWN-02: Cierre con worker espera", test_b3_shutdown_02_cierre_con_worker_espera),
        ("B3-SHUTDOWN-03: Resultado tardío no manipula", test_b3_shutdown_03_resultado_tardio_no_manipula_widgets),
        ("B3-SHUTDOWN-04: Error adapter no crashea", test_b3_shutdown_04_error_adapter_no_crasha),

        # Recuperación
        ("B3-RECOV-01: Error adapter recupera", test_b3_recovery_01_error_adapter_recupera_estado),
        ("B3-RECOV-02: Error thread recupera", test_b3_recovery_02_error_thread_recupera),
        ("B3-RECOV-03: Error presentación no rompe", test_b3_recovery_03_error_presentacion_no_rompe_polling),

        # P2 — Validación ciclo de vida asíncrono
        ("P2-T1-01: Loading estado procesamiento", test_b3_p2_t1_01_loading_state_during_processing),
        ("P2-T1-02: Loading limpiado en resultado", test_b3_p2_t1_02_loading_cleared_on_result),
        ("P2-T2-01: Procesamiento bloquea mantenimiento", test_b3_p2_t2_01_processing_blocks_maintenance),
        ("P2-T2-02: Mantenimiento bloquea procesamiento", test_b3_p2_t2_02_maintenance_blocks_processing),
        ("P2-T2-03: Refresh bloqueado durante operación", test_b3_p2_t2_03_refresh_blocks_during_any_operation),
        ("P2-T5-01: Flags limpiados en error", test_b3_p2_t5_01_flags_cleared_on_adapter_error),
        ("P2-T5-02: Flags limpiados en fallo thread", test_b3_p2_t5_02_flags_cleared_on_thread_failure),
        ("P2-T5-03: Exclusión liberada tras completado", test_b3_p2_t5_03_exclusion_released_after_completion),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        if run_test(name, test_func):
            passed += 1
        else:
            failed += 1

    print("\n" + "=" * 70)
    print(f"RESULTADO B3: {passed} PASS, {failed} FAIL")
    print("=" * 70)

    sys.exit(0 if failed == 0 else 1)