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

    # --- Operation History (delegated to Repository) ---
    def get_operation_history(self, operation_type: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """Obtener historial de operaciones con paginación."""
        return self.repo.get_operation_history(operation_type=operation_type, limit=limit, offset=offset)

    def get_operation_detail(self, operation_id: str) -> Optional[Dict[str, Any]]:
        """Obtener detalle de una operación."""
        return self.repo.get_operation_detail(operation_id)

    def add_operation_history(self, operation_id: str, operation_type: str, display_name: str, **kwargs) -> bool:
        """Añadir entrada al historial de operaciones."""
        from datetime import datetime
        started_at = datetime.now().isoformat(timespec="seconds")
        status = kwargs.pop("status", "running")
        return self.repo.add_operation_history(operation_id, operation_type, display_name, started_at, status)

    def mark_operation_running(self, operation_id: str) -> bool:
        """Marcar operación como en ejecución."""
        return self.repo.set_operation_status(operation_id, "running")

    def mark_operation_completed(self, operation_id: str, success: bool = True, result_summary: str = "Completado", items_processed: int = 0, ocr_pages: int = 0) -> bool:
        """Marcar operación como completada."""
        from datetime import datetime
        finished_at = datetime.now().isoformat(timespec="seconds")
        status = "completed" if success else "failed"
        return self.repo.finish_operation_history(operation_id, finished_at, 0.0, status, result_summary, items_processed, ocr_pages, None, None, None)

    def mark_operation_failed(self, operation_id: str, error_code: str, result_summary: str = "Falló", items_processed: int = 0, ocr_pages: int = 0, warnings: Optional[List[str]] = None, errors: Optional[List[str]] = None) -> bool:
        """Marcar operación como fallida."""
        import json
        from datetime import datetime
        finished_at = datetime.now().isoformat(timespec="seconds")
        warnings_json = json.dumps(warnings) if warnings else None
        errors_json = json.dumps(errors) if errors else None
        return self.repo.finish_operation_history(operation_id, finished_at, 0.0, "failed", result_summary, items_processed, ocr_pages, warnings_json, errors_json, error_code)

    def clear_operation_history(self) -> int:
        """Limpiar historial de operaciones."""
        return self.repo.clean_operation_history()

    def delete_operation_history(self, operation_id: str) -> bool:
        """Eliminar una operación del historial."""
        return self.repo.delete_operation_history(operation_id)

    # --- Conversation Sessions (delegated to Repository) ---
    def create_conversation_session(self, title: str = "Nueva conversación", provider_mode: str = "mock", *, session_id: Optional[str] = None) -> str:
        """Crear una nueva sesión de conversación y retornar su session_id."""
        import uuid
        if session_id is None:
            session_id = uuid.uuid4().hex
        self.repo.create_conversation_session(session_id=session_id, title=title, provider_mode=provider_mode)
        return session_id

    def get_conversation_sessions(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        """Obtener lista de sesiones de conversación."""
        return self.repo.get_conversation_sessions(include_archived=include_archived)

    def get_conversation_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Obtener una sesión de conversación por ID."""
        return self.repo.get_conversation_session(session_id)

    def update_conversation_session(self, session_id: str, **fields) -> bool:
        """Actualizar una sesión de conversación."""
        return self.repo.update_conversation_session(session_id, **fields)

    def delete_conversation_session(self, session_id: str, hard: bool = False) -> bool:
        """Eliminar una sesión de conversación (soft delete por defecto)."""
        return self.repo.delete_conversation_session(session_id, hard=hard)

    # --- Conversation Messages (delegated to Repository) ---
    def add_conversation_message(self, session_id: str, role: str, content: str,
                                  evidence_json: Optional[str] = None,
                                  citations_json: Optional[str] = None,
                                  provider_mode: str = "mock",
                                  warnings_json: Optional[str] = None,
                                  tokens_used: Optional[int] = None,
                                  *, message_id: Optional[str] = None) -> str:
        """Añadir mensaje a sesión, retorna message_id. Actualiza updated_at y message_count."""
        import uuid
        if message_id is None:
            message_id = uuid.uuid4().hex
        self.repo.add_conversation_message(
            message_id=message_id,
            session_id=session_id,
            role=role,
            content=content,
            evidence_json=evidence_json,
            citations_json=citations_json,
            provider_mode=provider_mode,
            warnings_json=warnings_json,
            tokens_used=tokens_used,
        )
        return message_id

    def get_conversation_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """Mensajes ordenados por created_at ASC con evidence/citations parseados."""
        import json
        messages = self.repo.get_conversation_messages(session_id)
        for msg in messages:
            msg["evidence"] = json.loads(msg["evidence_json"]) if msg.get("evidence_json") else []
            msg["citations"] = json.loads(msg["citations_json"]) if msg.get("citations_json") else {}
            msg["warnings"] = json.loads(msg["warnings_json"]) if msg.get("warnings_json") else []
        return messages

    # --- Chats (delegated to Repository) ---
    def create_chat(self, session_id: Optional[str], title: str = "Nuevo chat", provider_mode: str = "mock", *, chat_id: Optional[str] = None) -> str:
        """Crear un nuevo chat y retornar su chat_id."""
        import uuid
        if chat_id is None:
            chat_id = uuid.uuid4().hex
        self.repo.create_chat(chat_id=chat_id, session_id=session_id, title=title, provider_mode=provider_mode)
        return chat_id

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        """Obtener un chat por ID."""
        return self.repo.get_chat(chat_id)

    def rename_chat(self, chat_id: str, title: str) -> bool:
        """Renombrar un chat."""
        return self.repo.rename_chat(chat_id, title)

    def delete_chat(self, chat_id: str, hard: bool = False) -> bool:
        """Eliminar un chat."""
        return self.repo.delete_chat(chat_id, hard=hard)

    def list_chats(self, session_id: Optional[str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
        """Listar chats, opcionalmente filtrados por session_id."""
        return self.repo.list_chats(session_id=session_id, include_archived=include_archived)

    def get_chat_messages(self, chat_id: str) -> List[Dict[str, Any]]:
        """Obtener mensajes de un chat con evidence/citations parseados."""
        import json
        messages = self.repo.get_chat_messages(chat_id)
        for msg in messages:
            msg["evidence"] = json.loads(msg["evidence_json"]) if msg.get("evidence_json") else []
            msg["citations"] = json.loads(msg["citations_json"]) if msg.get("citations_json") else {}
            msg["warnings"] = json.loads(msg["warnings_json"]) if msg.get("warnings_json") else []
        return messages

    def add_chat_message(self, chat_id: str, role: str, content: str,
                          evidence_json: Optional[str] = None,
                          citations_json: Optional[str] = None,
                          provider_mode: str = "mock",
                          warnings_json: Optional[str] = None,
                          tokens_used: Optional[int] = None,
                          *, message_id: Optional[str] = None) -> str:
        """Añadir mensaje a chat, retorna message_id."""
        import uuid
        if message_id is None:
            message_id = uuid.uuid4().hex
        self.repo.add_chat_message(
            message_id=message_id,
            chat_id=chat_id,
            role=role,
            content=content,
            evidence_json=evidence_json,
            citations_json=citations_json,
            provider_mode=provider_mode,
            warnings_json=warnings_json,
            tokens_used=tokens_used,
        )
        return message_id

    def get_chat_context(self, chat_id: str, max_messages: int = 10) -> List[Dict[str, Any]]:
        """Obtiene mensajes del chat con evidence/citations parseados, límite max_messages."""
        messages = self.get_chat_messages(chat_id)
        return messages[-max_messages:] if len(messages) > max_messages else messages

    # --- Search History (delegated to Repository) ---
    def get_search_history(self, limit: int = 50, offset: int = 0,
                           search_type: Optional[str] = None,
                           date_from: Optional[str] = None,
                           date_to: Optional[str] = None,
                           query_contains: Optional[str] = None) -> List[Dict[str, Any]]:
        """Obtener historial de búsquedas con filtros."""
        return self.repo.get_search_history(
            limit=limit, offset=offset, search_type=search_type,
            date_from=date_from, date_to=date_to, query_contains=query_contains
        )

    def delete_search_history(self, search_id: str) -> bool:
        """Eliminar una búsqueda del historial."""
        return self.repo.delete_search_history(search_id)

    def clear_search_history(self) -> int:
        """Limpiar todo el historial de búsquedas."""
        return self.repo.clear_search_history()

    def clear_conversation_sessions(self) -> int:
        """Limpiar todo el historial de sesiones de conversación con cascada."""
        return self.repo.clear_conversation_sessions()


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