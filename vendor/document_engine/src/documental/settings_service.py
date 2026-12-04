"""Servicios de configuración y credenciales para Tech Cyan Desktop Advanced.

Proporciona una capa de abstracción para la gestión de configuración y credenciales,
separando la lógica de negocio de la persistencia.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .database import Repository
from .models import OperationResult

logger = logging.getLogger(__name__)


class CredentialService:
    """Servicio para gestión segura de credenciales usando keyring."""

    SERVICE_NAME = "TechCyanDesktop"

    def __init__(self):
        self._available = self._check_keyring()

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

    # --- Authorization Management (A9) ---
    def is_ai_provider_authorized(self, provider_id: str = "api") -> bool:
        """Verificar si un proveedor tiene autorización explícita del usuario.
        
        La autorización es un estado separado de la disponibilidad de credenciales.
        Requiere consentimiento explícito del usuario vía UI.
        """
        try:
            provider = self.repo.get_provider(provider_id)
            if provider is None:
                return False
            # La columna authorized es INTEGER (0/1) en SQLite
            return bool(provider.get("authorized", 0))
        except Exception:
            return False

    def set_ai_provider_authorized(self, provider_id: str = "api", authorized: bool = True) -> bool:
        """Establecer autorización explícita para un proveedor.
        
        Args:
            provider_id: ID del proveedor (por defecto "api")
            authorized: True para autorizar, False para revocar
            
        Returns:
            True si se actualizó correctamente
        """
        try:
            # Verificar que el proveedor existe
            provider = self.repo.get_provider(provider_id)
            if provider is None:
                logger.warning(f"Proveedor {provider_id} no existe, no se puede autorizar")
                return False
            
            # Actualizar columna authorized
            with self.repo._lock:
                self.repo.conn.execute(
                    "UPDATE provider_profiles SET authorized = ?, updated_at = datetime('now') WHERE id = ?",
                    (1 if authorized else 0, provider_id)
                )
                self.repo.conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error estableciendo autorización para {provider_id}: {e}")
            return False

    def revoke_ai_provider_authorization(self, provider_id: str = "api") -> bool:
        """Revocar autorización explícita de un proveedor.
        
        Args:
            provider_id: ID del proveedor (por defecto "api")
            
        Returns:
            True si se revocó correctamente
        """
        return self.set_ai_provider_authorized(provider_id, authorized=False)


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


def get_app_data_dir() -> Path:
    """Obtener el directorio de datos de la aplicación en %APPDATA%/TechCyanDesktop.
    
    Este directorio se usa para almacenar las bases de datos y otros datos persistentes
    cuando no hay una configuración explícita de WORKSPACE_ROOT.
    """
    if getattr(sys, 'frozen', False):
        # En modo frozen (PyInstaller), usar directorio junto al ejecutable
        base = Path(sys.executable).parent
    else:
        # En desarrollo, usar APPDATA
        appdata = os.getenv('APPDATA')
        if appdata:
            base = Path(appdata) / "TechCyanDesktop"
        else:
            # Fallback a directorio home
            base = Path.home() / "AppData" / "Roaming" / "TechCyanDesktop"
    return base


def init_settings_service(repo: Repository) -> 'SettingsService':
    """Inicializar el servicio de configuración (para tests)."""
    global _settings_service
    _settings_service = SettingsService(repo)
    return _settings_service