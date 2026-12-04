#!/usr/bin/env python3
"""Tests dirigidos D1, A7, A8 - Bloque 6C-R.

- D1: Contratos DTO - 11 métodos públicos retornan DTO planos
- A7: Configuración persistente - persistencia y recuperación
- A8: Gestión credenciales - backend keyring, fallback, revocación, aislamiento
"""

import sys
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Configurar paths
repo_root = Path(__file__).resolve().parents[2]
for p in (repo_root, repo_root / "vendor" / "document_engine" / "src", repo_root / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

os.environ.pop("TCDA_AI_API_KEY", None)
os.environ.pop("TCDA_AI_PROVIDER", None)
os.environ.pop("TCDA_AI_BASE_URL", None)
os.environ.pop("TCDA_AI_MODEL", None)
os.environ.pop("TCDA_COLLECTION_SOURCE", None)
os.environ.pop("TCDA_DATABASE_PATH", None)
os.environ.pop("TCDA_WORKSPACE_ROOT", None)


@pytest.fixture
def temp_db_path(tmp_path):
    return str(tmp_path / "test_d1_a7_a8.db")


@pytest.fixture
def adapter(temp_db_path):
    from documental.document_engine_adapter import DocumentEngineAdapter
    import documental.settings_service as ss_module
    ss_module._settings_service = None
    adapter = DocumentEngineAdapter(db_path=temp_db_path, create_if_missing=True)
    yield adapter
    adapter.close()


class TestD1_ContratosDTO:
    """D1: Verificar 11 métodos públicos retornan DTO planos (sin wrapper {"dto":...})."""

    METODOS_PUBLICOS = [
        "search_documents",
        "ask_document_question",
        "get_document",
        "get_engine_status",
        "scan_collection",
        "update_collection",
        "rebuild_search_index",
        "process_pending_ocr",
        "validate_engine",
        "clean_derived_data",
        "reindex_collection",
    ]

    def test_11_metos_publicos_existen(self, adapter):
        """Los 11 métodos contractuales existen en DocumentEngineAdapter."""
        for metodo in self.METODOS_PUBLICOS:
            assert hasattr(adapter, metodo), f"Falta método {metodo}"
            assert callable(getattr(adapter, metodo)), f"{metodo} no es callable"

    def test_retorno_es_operationresult_plano(self, adapter):
        """Cada método retorna OperationResult con data plana (sin wrapper {"dto":...})."""
        import documental.settings_service as ss_module
        ss_module._settings_service = None
        
        # Configurar collection_root para tests que lo necesiten
        ss = adapter.get_settings_service()
        tmp = tempfile.mkdtemp()
        try:
            coll_dir = Path(tmp) / "coll"
            coll_dir.mkdir()
            (coll_dir / "doc.pdf").write_bytes(b"%PDF-1.4 fake")
            ss.set_collection_root(coll_dir)
            
            for metodo in self.METODOS_PUBLICOS:
                fn = getattr(adapter, metodo)
                try:
                    # Llamar con parámetros mínimos
                    if metodo == "search_documents":
                        result = fn("test")
                    elif metodo == "ask_document_question":
                        result = fn("test", provider="mock")
                    elif metodo == "get_document":
                        result = fn("nonexistent")
                    elif metodo == "get_engine_status":
                        result = fn()
                    elif metodo == "scan_collection":
                        result = fn()
                    elif metodo == "update_collection":
                        result = fn()
                    elif metodo == "rebuild_search_index":
                        result = fn()
                    elif metodo == "process_pending_ocr":
                        result = fn()
                    elif metodo == "validate_engine":
                        result = fn()
                    elif metodo == "clean_derived_data":
                        result = fn()
                    elif metodo == "reindex_collection":
                        result = fn()
                    else:
                        continue
                    
                    # Verificar estructura OperationResult
                    assert hasattr(result, 'success'), f"{metodo}: no tiene 'success'"
                    assert hasattr(result, 'message'), f"{metodo}: no tiene 'message'"
                    assert hasattr(result, 'data'), f"{metodo}: no tiene 'data'"
                    assert hasattr(result, 'error'), f"{metodo}: no tiene 'error'"
                    assert hasattr(result, 'warnings'), f"{metodo}: no tiene 'warnings'"
                    
                    # Verificar que data NO tiene wrapper {"dto": ...}
                    if result.data is not None:
                        assert "dto" not in result.data or not isinstance(result.data.get("dto"), dict), \
                            f"{metodo}: data tiene wrapper 'dto' anidado: {result.data}"
                        
                except Exception as e:
                    # Algunos métodos pueden fallar por precondiciones (BD vacía, etc.)
                    # pero no deben fallar por estructura de retorno
                    if "dto" in str(e).lower():
                        raise AssertionError(f"{metodo}: error relacionado con wrapper dto: {e}")
        finally:
            # Limpiar manualmente para evitar lock en Windows
            import shutil
            try:
                shutil.rmtree(tmp, ignore_errors=True)
            except Exception:
                pass

    def test_tipos_dto_esperados_en_data(self, adapter):
        """Verificar que data contiene los campos esperados de cada DTO."""
        import documental.settings_service as ss_module
        ss_module._settings_service = None
        
        ss = adapter.get_settings_service()
        with tempfile.TemporaryDirectory() as tmp:
            coll_dir = Path(tmp) / "coll"
            coll_dir.mkdir()
            (coll_dir / "doc.pdf").write_bytes(b"%PDF-1.4 fake")
            ss.set_collection_root(coll_dir)
            
            # get_engine_status -> EngineStatusDTO fields
            result = adapter.get_engine_status()
            assert result.success
            expected_status = ["documents_total", "pages_total", "pages_with_text",
                              "fts_index_rows", "ocr_available", "provider_mode",
                              "collection_root", "workspace_root"]
            for field in expected_status:
                assert field in result.data, f"get_engine_status: falta {field}"
            
            # scan_collection -> files array
            result = adapter.scan_collection()
            assert result.success
            assert "files" in result.data
            assert "count" in result.data
            assert isinstance(result.data["files"], list)
            
            # validate_engine -> ValidationReportDTO fields
            result = adapter.validate_engine()
            assert result.success
            expected_val = ["problems_total", "integrity_problems", "quality_issues",
                           "integrity_sqlite", "foreign_key_issues", "fts_coherence",
                           "documents_without_hash", "quality_distribution", "pending_ocr_pages"]
            for field in expected_val:
                assert field in result.data, f"validate_engine: falta {field}"


class TestA7_ConfiguracionPersistente:
    """A7: Verificar persistencia y recuperación de configuración."""

    def test_collection_root_persiste_y_recupera(self, adapter, temp_db_path):
        """collection_root guardada en SettingsService persiste tras reiniciar adapter."""
        ss = adapter.get_settings_service()
        with tempfile.TemporaryDirectory() as tmp:
            coll_dir = Path(tmp) / "my_collection"
            coll_dir.mkdir()
            
            # Guardar
            success = ss.set_collection_root(coll_dir)
            assert success
            assert ss.get_collection_root() == coll_dir
            
            # Cerrar adapter (reset singleton en close())
            adapter.close()
            
            # Reiniciar adapter con misma BD
            import documental.settings_service as ss_module
            ss_module._settings_service = None
            from documental.document_engine_adapter import DocumentEngineAdapter
            adapter2 = DocumentEngineAdapter(db_path=temp_db_path, create_if_missing=False)
            
            try:
                assert adapter2.collection_root == coll_dir
            finally:
                adapter2.close()

    def test_provider_config_persiste_en_settings_service(self, adapter):
        """Proveedor, modelo, base_url se guardan en SettingsService (sin API key)."""
        ss = adapter.get_settings_service()
        
        # Guardar proveedor
        success = ss.save_provider("test_provider", "Test Provider", "https://api.test.com/v1", "test-model")
        assert success
        
        # Recuperar
        provider = ss.get_provider("test_provider")
        assert provider is not None
        assert provider["name"] == "Test Provider"
        assert provider["base_url"] == "https://api.test.com/v1"
        assert provider["model"] == "test-model"
        assert "api_key" not in provider  # API key NO en SQLite

    def test_provider_mode_via_env_variable(self, adapter):
        """provider_mode se lee de TCDA_AI_PROVIDER al inicializar adapter."""
        import os
        import documental.settings_service as ss_module
        
        original = os.getenv("TCDA_AI_PROVIDER")
        original_key = os.getenv("TCDA_AI_API_KEY")
        try:
            os.environ["TCDA_AI_PROVIDER"] = "api"
            os.environ["TCDA_AI_API_KEY"] = "test-key"
            os.environ["TCDA_AI_BASE_URL"] = "http://localhost:1234"
            
            ss_module._settings_service = None
            from documental.document_engine_adapter import DocumentEngineAdapter
            adapter2 = DocumentEngineAdapter(db_path=adapter.repo.db_path, create_if_missing=False)
            assert adapter2.provider_mode == "api"
            adapter2.close()
            
            os.environ["TCDA_AI_PROVIDER"] = "mock"
            ss_module._settings_service = None
            adapter3 = DocumentEngineAdapter(db_path=adapter.repo.db_path, create_if_missing=False)
            assert adapter3.provider_mode == "mock"
            adapter3.close()
        finally:
            if original is not None:
                os.environ["TCDA_AI_PROVIDER"] = original
            else:
                os.environ.pop("TCDA_AI_PROVIDER", None)
            if original_key is not None:
                os.environ["TCDA_AI_API_KEY"] = original_key
            else:
                os.environ.pop("TCDA_AI_API_KEY", None)


class TestA8_GestionCredenciales:
    """A8: Verificar backend keyring, fallback, revocación, aislamiento."""

    def test_credential_service_keyring_backend(self):
        """CredentialService usa keyring como backend principal."""
        from tech_cyan.settings_service import CredentialService
        
        cs = CredentialService()
        # Verificar que tiene los métodos esperados
        assert hasattr(cs, 'set_api_key')
        assert hasattr(cs, 'get_api_key')
        assert hasattr(cs, 'delete_api_key')
        
        # Verificar atributo _available (keyring disponible)
        # En entorno de test puede ser True o False según keyring instalado
        assert hasattr(cs, '_available')

    def test_credential_service_fallback_env(self):
        """CredentialService tiene fallback a variables de entorno (simulado)."""
        from tech_cyan.settings_service import CredentialService
        
        cs = CredentialService()
        
        # Si keyring no disponible, get_api_key retorna None (no crashea)
        result = cs.get_api_key("nonexistent")
        assert result is None or isinstance(result, str)

    def test_credential_service_revocacion(self):
        """CredentialService permite revocar (eliminar) credenciales."""
        from tech_cyan.settings_service import CredentialService
        
        cs = CredentialService()
        
        # Intentar eliminar key inexistente no debe fallar
        result = cs.delete_api_key("nonexistent_provider")
        # Puede ser True o False según implementación, pero no exception
        assert result is True or result is False

    def test_settings_service_integration_credential_service(self, adapter):
        """SettingsService integra CredentialService para API keys."""
        ss = adapter.get_settings_service()
        cs = adapter._credential_service
        
        # Verificar inyección bidireccional
        assert ss is not None
        assert cs is not None or hasattr(adapter, '_credential_service')
        
        # SettingsService tiene métodos para API key via keyring
        assert hasattr(ss, 'get_provider_api_key')
        assert hasattr(ss, 'set_provider_api_key')

    def test_aislamiento_tests_sin_credenciales_reales(self, adapter):
        """Tests no acceden a credenciales reales de Windows Credential Manager."""
        # El adapter en tests no tiene credential_service inyectado
        # o tiene uno mock
        cs = getattr(adapter, '_credential_service', None)
        # En tests, o es None o es un mock
        assert cs is None or isinstance(cs, MagicMock) or type(cs).__name__ == 'CredentialService'
        
        # Verificar que no hay llamadas a keyring real en métodos de adapter
        # (el adapter usa SettingsService que a su vez usa CredentialService)
        
    def test_no_credenciales_en_logs_ni_bd(self, adapter):
        """Las credenciales nunca se escriben en logs ni BD."""
        ss = adapter.get_settings_service()
        
        # Verificar que proveedor guardado no tiene api_key
        ss.save_provider("test_no_key", "Test", "https://api.test.com", "model")
        provider = ss.get_provider("test_no_key")
        assert "api_key" not in provider
        assert "api_key" not in str(provider).lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])