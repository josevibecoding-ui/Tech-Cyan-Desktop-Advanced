"""Servicios de configuración y credenciales para Tech Cyan Desktop Advanced.

Proporciona una capa de abstracción para la gestión de configuración y credenciales,
separando la lógica de negocio de la persistencia.
"""

import json
import logging
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from tech_cyan.logging_setup import operation_log

# Usar Repository del motor documental embebido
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
            logger.info("CredentialService: keyring disponible")
            return True
        except Exception as e:
            logger.warning(f"CredentialService: keyring no disponible: {e}")
            return False

    def set_api_key(self, provider_id: str, api_key: str) -> bool:
        """Guardar API key de forma segura."""
        with operation_log(logger, "credential_service", accion="set_api_key", proveedor=provider_id):
            if not self._available:
                logger.warning("CredentialService: keyring no disponible, no se puede guardar API key")
                return False
            try:
                import keyring
                keyring.set_password(self.SERVICE_NAME, provider_id, api_key)
                logger.info(f"CredentialService: API key guardada para {provider_id}")
                return True
            except Exception as e:
                logger.error(f"CredentialService: Error guardando API key para {provider_id}: {type(e).__name__}")
                return False

    def get_api_key(self, provider_id: str) -> Optional[str]:
        """Recuperar API key."""
        with operation_log(logger, "credential_service", accion="get_api_key", proveedor=provider_id):
            if not self._available:
                logger.debug(f"CredentialService: keyring no disponible al obtener key para {provider_id}")
                return None
            try:
                import keyring
                key = keyring.get_password(self.SERVICE_NAME, provider_id)
                if key:
                    logger.info(f"CredentialService: API key recuperada para {provider_id}")
                else:
                    logger.debug(f"CredentialService: Sin API key almacenada para {provider_id}")
                return key
            except Exception as e:
                logger.warning(f"CredentialService: Error recuperando API key para {provider_id}: {type(e).__name__}")
                return None

    def delete_api_key(self, provider_id: str) -> bool:
        """Eliminar API key."""
        with operation_log(logger, "credential_service", accion="delete_api_key", proveedor=provider_id):
            if not self._available:
                logger.warning(f"CredentialService: keyring no disponible al eliminar key para {provider_id}")
                return False
            try:
                import keyring
                keyring.delete_password(self.SERVICE_NAME, provider_id)
                logger.info(f"CredentialService: API key eliminada para {provider_id}")
                return True
            except Exception as e:
                logger.warning(f"CredentialService: Error eliminando API key para {provider_id}: {type(e).__name__}")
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
        with operation_log(logger, "settings_service", accion="is_ai_provider_authorized", proveedor=provider_id):
            try:
                provider = self.repo.get_provider(provider_id)
                if provider is None:
                    logger.debug(f"SettingsService: Proveedor {provider_id} no existe, no autorizado")
                    return False
                # La columna authorized es INTEGER (0/1) en SQLite
                authorized = bool(provider.get("authorized", 0))
                logger.info(f"SettingsService: Proveedor {provider_id} autorizado={authorized}")
                return authorized
            except Exception as e:
                logger.warning(f"SettingsService: Error verificando autorización para {provider_id}: {type(e).__name__}")
                return False

    def set_ai_provider_authorized(self, provider_id: str = "api", authorized: bool = True) -> bool:
        """Establecer autorización explícita para un proveedor.
        
        Args:
            provider_id: ID del proveedor (por defecto "api")
            authorized: True para autorizar, False para revocar
            
        Returns:
            True si se actualizó correctamente
        """
        with operation_log(logger, "settings_service", accion="set_ai_provider_authorized", proveedor=provider_id, autorizado=authorized):
            try:
                # Verificar que el proveedor existe
                provider = self.repo.get_provider(provider_id)
                if provider is None:
                    logger.warning(f"SettingsService: Proveedor {provider_id} no existe, no se puede autorizar")
                    return False
                
                # Actualizar columna authorized
                with self.repo._lock:
                    self.repo.conn.execute(
                        "UPDATE provider_profiles SET authorized = ?, updated_at = datetime('now') WHERE id = ?",
                        (1 if authorized else 0, provider_id)
                    )
                    self.repo.conn.commit()
                logger.info(f"SettingsService: Autorización para {provider_id} establecida a {authorized}")
                return True
            except Exception as e:
                logger.error(f"SettingsService: Error estableciendo autorización para {provider_id}: {type(e).__name__}")
                return False

    def revoke_ai_provider_authorization(self, provider_id: str = "api") -> bool:
        """Revocar autorización explícita de un proveedor.
        
        Args:
            provider_id: ID del proveedor (por defecto "api")
            
        Returns:
            True si se revocó correctamente
        """
        with operation_log(logger, "settings_service", accion="revoke_ai_provider_authorization", proveedor=provider_id):
            return self.set_ai_provider_authorized(provider_id, authorized=False)

    # --- Conversation History ---
    def create_conversation_session(self, title: str = "Nueva conversación", provider_mode: str = "mock", *, session_id: Optional[str] = None) -> str:
        """Crear nueva sesión de conversación, retorna session_id."""
        import uuid
        if session_id is None:
            session_id = uuid.uuid4().hex
        self.repo.create_conversation_session(session_id, title, provider_mode)
        return session_id

    def get_conversation_sessions(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        """Listar sesiones ordenadas por updated_at DESC."""
        return self.repo.get_conversation_sessions(include_archived=include_archived)

    def get_conversation_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_conversation_session(session_id)

    def update_conversation_session(self, session_id: str, title: Optional[str] = None, is_archived: Optional[bool] = None) -> bool:
        fields = {}
        if title is not None:
            fields["title"] = title
        if is_archived is not None:
            fields["is_archived"] = 1 if is_archived else 0
        if not fields:
            return True
        return self.repo.update_conversation_session(session_id, **fields)

    def delete_conversation_session(self, session_id: str, hard: bool = False) -> bool:
        """Soft delete por defecto (is_archived=1)."""
        return self.repo.delete_conversation_session(session_id, hard=hard)

    def add_conversation_message(self, session_id: str, role: str, content: str,
                                  evidence_json: Optional[str] = None,
                                  citations_json: Optional[str] = None,
                                  provider_mode: str = "mock",
                                  warnings_json: Optional[str] = None,
                                  tokens_used: Optional[int] = None,
                                  *, message_id: Optional[str] = None) -> str:
        """Añadir mensaje a sesión, retorna message_id. Actualiza updated_at y message_count."""
        if message_id is None:
            message_id = uuid.uuid4().hex
        self.repo.add_conversation_message(
            message_id, session_id, role, content,
            evidence_json, citations_json, provider_mode, warnings_json, tokens_used
        )
        return message_id

    def get_conversation_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """Mensajes ordenados por created_at ASC."""
        return self.repo.get_conversation_messages(session_id)

    # --- Search History ---
    def add_search_history(self, query: str, filters_json: Optional[str], results_count: int,
                            provider_mode: str, clicked_doc_id: Optional[str] = None,
                            search_type: Optional[str] = None, warnings_json: Optional[str] = None,
                            errors_json: Optional[str] = None, index_state: Optional[str] = None,
                            doc_ids_json: Optional[str] = None, *, search_id: Optional[str] = None) -> str:
        """Registrar búsqueda, retorna search_id."""
        if search_id is None:
            search_id = uuid.uuid4().hex
        self.repo.add_search_history(
            search_id, query, filters_json, results_count, provider_mode, clicked_doc_id,
            search_type, warnings_json, errors_json, index_state, doc_ids_json
        )
        return search_id

    def get_search_history(self, limit: int = 50, offset: int = 0,
                            search_type: Optional[str] = None,
                            date_from: Optional[str] = None,
                            date_to: Optional[str] = None,
                            query_contains: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.repo.get_search_history(
            limit=limit, offset=offset, search_type=search_type,
            date_from=date_from, date_to=date_to, query_contains=query_contains
        )

    def delete_search_history(self, search_id: str) -> bool:
        return self.repo.delete_search_history(search_id)

    def clear_search_history(self) -> int:
        return self.repo.clear_search_history()

    def get_index_state(self) -> Optional[str]:
        """Obtiene el estado/versión actual del índice."""
        return self.repo.get_index_state()

    # --- Evidence Citations ---
    def add_evidence_citation(self, message_id: str, doc_index: int, page_number: int,
                               section_text: str, source_hash: str, is_historical: int = 0) -> bool:
        """Añadir evidencia/cita a un mensaje."""
        import uuid
        evidence_id = uuid.uuid4().hex
        return self.repo.add_evidence_citation(evidence_id, message_id, doc_index, page_number, section_text, source_hash, is_historical)

    def get_evidence_citations_by_message(self, message_id: str) -> List[Dict[str, Any]]:
        return self.repo.get_evidence_citations_by_message(message_id)

    def get_evidence_citations_by_doc(self, doc_index: int, source_hash: str) -> List[Dict[str, Any]]:
        return self.repo.get_evidence_citations_by_doc(doc_index, source_hash)

    def mark_citations_historical(self, doc_index: int, old_source_hash: str) -> int:
        """Marcar citas como históricas cuando el documento cambia."""
        return self.repo.mark_citations_historical(doc_index, old_source_hash)

    # --- Conversation Chats ---
    def create_chat(self, session_id: Optional[str], title: str = "Nuevo chat", provider_mode: str = "mock", *, chat_id: Optional[str] = None) -> str:
        """Crear nuevo chat, retorna chat_id."""
        import uuid
        if chat_id is None:
            chat_id = uuid.uuid4().hex
        self.repo.create_chat(chat_id, session_id, title, provider_mode)
        return chat_id

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_chat(chat_id)

    def rename_chat(self, chat_id: str, title: str) -> bool:
        return self.repo.update_chat(chat_id, title=title)

    def delete_chat(self, chat_id: str, hard: bool = False) -> bool:
        return self.repo.delete_chat(chat_id, hard=hard)

    def list_chats(self, session_id: Optional[str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
        return self.repo.list_chats(session_id=session_id, include_archived=include_archived)

    def get_chat_messages(self, chat_id: str) -> List[Dict[str, Any]]:
        """Mensajes ordenados por created_at ASC."""
        return self.repo.get_conversation_messages_by_chat(chat_id)

    def add_chat_message(self, chat_id: str, role: str, content: str,
                          evidence_json: Optional[str] = None,
                          citations_json: Optional[str] = None,
                          provider_mode: str = "mock",
                          warnings_json: Optional[str] = None,
                          tokens_used: Optional[int] = None,
                          *, message_id: Optional[str] = None) -> str:
        """Añadir mensaje a chat, retorna message_id. Actualiza updated_at del chat."""
        import uuid
        if message_id is None:
            message_id = uuid.uuid4().hex
        self.repo.add_conversation_message_by_chat(
            message_id, chat_id, role, content,
            evidence_json, citations_json, provider_mode, warnings_json, tokens_used
        )
        return message_id

    # --- Operation History ---
    def add_operation_history(self, operation_type: str, display_name: str, triggered_by: str = "user", *, operation_id: Optional[str] = None) -> str:
        """Iniciar registro de operación, retorna operation_id. status='running'."""
        import uuid
        if operation_id is None:
            operation_id = uuid.uuid4().hex
        from datetime import datetime
        started_at = datetime.now().isoformat()
        self.repo.add_operation_history(operation_id, operation_type, display_name, started_at, "running")
        return operation_id

    def finish_operation_history(self, operation_id: str, success: bool,
                                  result_summary: str = "", items_processed: int = 0,
                                  ocr_pages: int = 0, warnings: Optional[List[str]] = None,
                                  errors: Optional[List[str]] = None, error_code: Optional[str] = None) -> bool:
        import json
        from datetime import datetime
        finished_at = datetime.now().isoformat()
        status = "completed" if success else "failed"
        warnings_json = json.dumps(warnings or [], ensure_ascii=False)
        errors_json = json.dumps(errors or [], ensure_ascii=False)
        result_summary = result_summary or ("Completado" if success else "Falló")
        return self.repo.finish_operation_history(
            operation_id, finished_at, None, status, result_summary,
            items_processed, ocr_pages, warnings_json, errors_json, error_code
        )

    def delete_operation_history(self, operation_id: str) -> bool:
        """Eliminar un registro de operación del historial (hard delete).

        Returns:
            True si el registro existía y se eliminó.
        """
        return self.repo.delete_operation_history(operation_id)

    def clear_operation_history(self) -> int:
        """Eliminar todo el historial de operaciones.

        Returns:
            Número de registros eliminados.
        """
        return self.repo.clear_operation_history()

    # --- Operation Status Markers ---
    def mark_operation_running(self, operation_id: str) -> bool:
        """Marcar operación como RUNNING."""
        return self.repo.set_operation_status(operation_id, "running")

    def mark_operation_completed(self, operation_id: str, result_summary: str = "", items_processed: int = 0, ocr_pages: int = 0) -> bool:
        """Marcar operación como COMPLETED."""
        from datetime import datetime
        finished_at = datetime.now().isoformat()
        return self.repo.set_operation_status(operation_id, "completed") and \
            self.repo.finish_operation_history(
                operation_id=operation_id,
                finished_at=finished_at,
                duration_seconds=None,
                status="completed",
                result_summary=result_summary,
                items_processed=items_processed,
                ocr_pages=ocr_pages,
                warnings_json=None,
                errors_json=None,
                error_code=None
            )

    def mark_operation_failed(self, operation_id: str, error_code: str, errors: Optional[List[str]] = None) -> bool:
        """Marcar operación como FAILED."""
        import json
        from datetime import datetime
        finished_at = datetime.now().isoformat()
        warnings_json = json.dumps([], ensure_ascii=False)
        errors_json = json.dumps(errors or [], ensure_ascii=False)
        return self.repo.set_operation_status(operation_id, "failed") and \
            self.repo.finish_operation_history(
                operation_id=operation_id,
                finished_at=finished_at,
                duration_seconds=None,
                status="failed",
                result_summary="Falló",
                items_processed=0,
                ocr_pages=0,
                warnings_json=warnings_json,
                errors_json=errors_json,
                error_code=error_code
            )

    def get_operation_history(self, operation_type: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        return self.repo.get_operation_history(operation_type=operation_type, limit=limit, offset=offset)

    def get_operation_detail(self, operation_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_operation_detail(operation_id)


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