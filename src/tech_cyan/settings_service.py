"""Servicios de configuración y credenciales para Tech Cyan Desktop Advanced.

Proporciona una capa de abstracción para la gestión de configuración y credenciales,
separando la lógica de negocio de la persistencia.
"""

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

# Usar Repository del motor documental embebido
import sys
from pathlib import Path
VENDOR_PATH = Path(__file__).parent.parent.parent / "vendor" / "document_engine" / "src"
if str(VENDOR_PATH) not in sys.path:
    sys.path.insert(0, str(VENDOR_PATH))

from documental.database import Repository
from documental.models import OperationResult

logger = logging.getLogger(__name__)


class CredentialService:
    """Servicio para gestión segura de credenciales usando keyring."""

    SERVICE_NAME = "TechCyanDesktop"

    def __init__(self, settings_service=None):
        self._available = self._check_keyring()
        self._settings_service = settings_service

    def set_settings_service(self, settings_service):
        """Inyectar SettingsService para acceso a configuración sin repo directo."""
        self._settings_service = settings_service

    def _check_keyring(self) -> bool:
        """Verificar si keyring está disponible."""
        try:
            import keyring
            # Test basic functionality
            keyring.get_keyring()
            return True
        except Exception as e:
            logger.warning(f"Keyring no disponible: {e}")
            return False

    def set_api_key(self, provider_id: str, api_key: str) -> bool:
        """Guardar API key de forma segura."""
        if not self._available:
            logger.warning("Keyring no disponible, no se puede guardar API key")
            return False
        try:
            import keyring
            keyring.set_password(self.SERVICE_NAME, provider_id, api_key)
            return True
        except Exception as e:
            logger.error(f"Error guardando API key para {provider_id}: {e}")
            return False

    def get_api_key(self, provider_id: str) -> Optional[str]:
        """Recuperar API key."""
        if not self._available:
            return None
        try:
            import keyring
            return keyring.get_password(self.SERVICE_NAME, provider_id)
        except Exception as e:
            logger.warning(f"Error recuperando API key para {provider_id}: {e}")
            return None

    def delete_api_key(self, provider_id: str) -> bool:
        """Eliminar API key."""
        if not self._available:
            return False
        try:
            import keyring
            keyring.delete_password(self.SERVICE_NAME, provider_id)
            return True
        except Exception as e:
            logger.warning(f"Error eliminando API key para {provider_id}: {e}")
            return False


class SettingsService:
    """Servicio de configuración y proveedores de IA."""

    def __init__(self, repository: Repository):
        self.repo = repository

    # --- Settings Management ---
    def get_setting(self, key: str) -> Optional[str]:
        """Obtener un valor de configuración."""
        return self.repo.get_setting(key)

    def set_setting(self, key: str, value: str) -> bool:
        """Establecer un valor de configuración."""
        return self.repo.set_setting(key, value)

    def get_collection_root(self) -> Optional[Path]:
        """Obtener la raíz de la colección configurada."""
        path_str = self.get_setting("collection_root")
        return Path(path_str) if path_str else None

    def set_collection_root(self, path: Path) -> bool:
        """Establecer la raíz de la colección."""
        return self.set_setting("collection_root", str(path))

    # --- AI Provider Authorization (A9) ---
    def is_ai_provider_authorized(self) -> bool:
        """Verificar si el proveedor API tiene autorización explícita."""
        return self.get_setting("ai_provider_authorized") == "true"

    def set_ai_provider_authorized(self, authorized: bool) -> bool:
        """Establecer autorización explícita del proveedor API."""
        return self.set_setting("ai_provider_authorized", "true" if authorized else "false")

    def revoke_ai_provider_authorization(self) -> bool:
        """Revocar autorización del proveedor API."""
        return self.set_setting("ai_provider_authorized", "false")

    # --- Provider Management ---
    def get_all_providers(self) -> List[Dict[str, Any]]:
        """Obtener todos los proveedores configurados."""
        return self.repo.get_all_providers()

    def get_provider(self, provider_id: str) -> Optional[Dict[str, Any]]:
        """Obtener un proveedor por ID."""
        return self.repo.get_provider(provider_id)

    def save_provider(self, provider_id: str, name: str, base_url: str, model: str) -> bool:
        """Guardar o actualizar un proveedor."""
        # Validaciones básicas
        if not provider_id or not name or not base_url:
            return False
        # Guardar en SQLite (sin API key)
        return self.repo.save_provider(provider_id, name, base_url, model)

    def delete_provider(self, provider_id: str) -> bool:
        """Eliminar un proveedor y su API key."""
        # Eliminar API key del keyring
        try:
            import keyring
            keyring.delete_password("TechCyanDesktop", provider_id)
        except Exception:
            pass  # Ignorar si no existe

        # Eliminar de SQLite
        return self.repo.delete_provider(provider_id)

    def get_provider_api_key(self, provider_id: str) -> Optional[str]:
        """Obtener API key de un proveedor (desde keyring)."""
        try:
            import keyring
            return keyring.get_password("TechCyanDesktop", provider_id)
        except Exception:
            return None

    def set_provider_api_key(self, provider_id: str, api_key: str) -> bool:
        """Guardar API key en keyring."""
        try:
            import keyring
            keyring.set_password("TechCyanDesktop", provider_id, api_key)
            return True
        except Exception:
            return False


# Instancia global para compatibilidad
_settings_service: Optional['SettingsService'] = None


def get_settings_service(repo: Optional[Repository] = None) -> 'SettingsService':
    """Obtener instancia singleton de SettingsService."""
    global _settings_service
    if _settings_service is None:
        if repo is None:
            from .database import Repository
            repo = Repository()
        _settings_service = SettingsService(repo)
    return _settings_service


def init_settings_service(repo: Repository) -> 'SettingsService':
    """Inicializar el servicio de configuración (para tests)."""
    global _settings_service
    _settings_service = SettingsService(repo)
    return _settings_service