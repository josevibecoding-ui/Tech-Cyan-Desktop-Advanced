#!/usr/bin/env python3
"""Test para verificar el comportamiento de autorización A9.

Este test demuestra el problema actual: tener una API key disponible
se trata como autorización, cuando debería requerirse una acción explícita.
"""

import sys
import os
from pathlib import Path

# Configurar paths
repo_root = Path(__file__).resolve().parents[2]
for p in (repo_root, repo_root / "vendor" / "document_engine" / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

os.environ.pop("TCDA_AI_API_KEY", None)
os.environ.pop("TCDA_AI_PROVIDER", None)
os.environ.pop("TCDA_AI_BASE_URL", None)
os.environ.pop("TCDA_AI_MODEL", None)

from unittest.mock import MagicMock, patch
from documental.providers import get_provider, is_api_authorized, ProviderError
from documental.query import run_query
from documental.database import Repository
from documental.document_engine_adapter import DocumentEngineAdapter


def test_is_api_authorized_with_env_key():
    """Tener TCDA_AI_API_KEY en env = autorizado (comportamiento actual)."""
    os.environ["TCDA_AI_API_KEY"] = "test-key"
    try:
        assert is_api_authorized() is True, "Debe retornar True con API key en env"
    finally:
        os.environ.pop("TCDA_AI_API_KEY", None)


def test_is_api_authorized_without_key():
    """Sin API key = no autorizado."""
    os.environ.pop("TCDA_AI_API_KEY", None)
    assert is_api_authorized() is False, "Debe retornar False sin API key"


def test_get_provider_requires_explicit_authorized():
    """get_provider debe exigir api_authorized=True para modo api."""
    # Sin autorización explícita, debe fallar
    try:
        get_provider("api", api_authorized=False)
        assert False, "Debe lanzar ProviderError sin autorización"
    except Exception as e:
        assert "no autorizado" in str(e).lower()
    
    # Con autorización explícita pero sin key en env, is_api_authorized falla
    # Esto es correcto: get_provider verifica is_api_authorized() internamente
    os.environ["TCDA_AI_API_KEY"] = "test-key"
    try:
        provider = get_provider("api", api_authorized=True)
        assert provider.name == "api"
    except Exception as e:
        assert False, f"No debería fallar con key y autorización: {e}"
    finally:
        os.environ.pop("TCDA_AI_API_KEY", None)


def test_run_query_blocks_without_authorization():
    """run_query debe bloquear modo api sin autorización."""
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        repo = Repository(db_path, create_if_missing=True)
        result = run_query("test", repo, provider_mode="api", api_authorized=False)
        assert result.error is not None
        assert "no autorizado" in result.error.lower()
    finally:
        repo.close()
        import os
        os.unlink(db_path)


def test_adapter_is_api_authorized_conflates_key_with_auth():
    """
    PRUEBA CRÍTICA: El adapter actual confunde 'key disponible' con 'autorizado'.
    
    Este test DEBE FALLAR con la implementación actual, demostrando el bug.
    """
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    
    try:
        # Crear adapter con credential_service mock que SÍ tiene key
        mock_cred = MagicMock()
        mock_cred.get_api_key.return_value = "fake-key-from-credential-manager"
        
        adapter = DocumentEngineAdapter(db_path=db_path, create_if_missing=True, credential_service=mock_cred)
        
        # PROBLEMA: _is_api_authorized retorna True solo por tener key en credential service
        # No hay un estado de autorización explícito separado
        authorized = adapter._is_api_authorized()
        
        # Este assert DEBE FALLAR con la implementación actual
        # porque la implementación actual retorna True si hay key en credential service
        # pero debería retornar False a menos que haya autorización EXPLÍCITA
        assert authorized is False, (
            "FALLO CONFIRMADO: _is_api_authorized() retorna True "
            "solo por tener key en credential service. "
            "Debería requerir autorización explícita separada."
        )
    finally:
        import os
        try:
            adapter.close()
            os.unlink(db_path)
        except:
            pass


def test_adapter_authorization_revocation():
    """
    PRUEBA: La autorización debe poder revocarse.
    
    Este test DEBE FALLAR porque no existe mecanismo de revocación.
    """
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    
    try:
        mock_cred = MagicMock()
        mock_cred.get_api_key.return_value = "fake-key"
        
        adapter = DocumentEngineAdapter(db_path=db_path, create_if_missing=True, credential_service=mock_cred)
        
        # No hay método para revocar autorización
        # No hay setting explícito de autorización
        # Si se cambia la key, la "autorización" sigue vigente
        
        # Verificar que no hay método de revocación
        assert not hasattr(adapter, 'revoke_api_authorization'), (
            "Falta método para revocar autorización explícita"
        )
        
        # Verificar que no hay setting de autorización explícita
        assert not hasattr(adapter, '_api_authorized_explicit'), (
            "Falta estado de autorización explícita separado de disponibilidad de key"
        )
    finally:
        import os
        try:
            adapter.close()
            os.unlink(db_path)
        except:
            pass


if __name__ == "__main__":
    print("=== Tests A9 Autorización ===")
    
    print("\n1. test_is_api_authorized_with_env_key...")
    test_is_api_authorized_with_env_key()
    print("   PASS")
    
    print("\n2. test_is_api_authorized_without_key...")
    test_is_api_authorized_without_key()
    print("   PASS")
    
    print("\n3. test_get_provider_requires_explicit_authorized...")
    test_get_provider_requires_explicit_authorized()
    print("   PASS")
    
    print("\n4. test_run_query_blocks_without_authorization...")
    test_run_query_blocks_without_authorization()
    print("   PASS")
    
    print("\n5. test_adapter_is_api_authorized_conflates_key_with_auth...")
    try:
        test_adapter_is_api_authorized_conflates_key_with_auth()
        print("   PASS (inesperado - el bug fue corregido)")
    except AssertionError as e:
        print(f"   FAIL (esperado - bug confirmado): {e}")
    
    print("\n6. test_adapter_authorization_revocation...")
    try:
        test_adapter_authorization_revocation()
        print("   PASS (inesperado - ya hay revocación)")
    except AssertionError as e:
        print(f"   FAIL (esperado - falta revocación): {e}")
    
    print("\n=== Resumen ===")
    print("Tests 1-4: Comportamiento base OK")
    print("Tests 5-6: Bugs confirmados en implementación actual")