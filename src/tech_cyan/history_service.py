"""Servicio de historial para Tech Cyan Desktop Advanced.

Orquesta SettingsService y Repository para proporcionar una API unificada
de historial de conversaciones, búsquedas y operaciones.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional, Union

from .settings_service import SettingsService
from .models import (
    ConversationSessionDTO,
    ConversationMessageDTO,
    SearchHistoryDTO,
    OperationHistoryDTO,
    new_id,
    now_iso,
    to_json,
    from_json,
)

logger = logging.getLogger(__name__)


class HistoryService:
    """Servicio unificado de historial que orquesta SettingsService y Repository."""

    def __init__(self, settings_service: SettingsService):
        self.settings = settings_service
        self.repo = settings_service.repo

    # ============================================================
    # CONVERSACIONES (implementación directa usando repo)
    # ============================================================

    def create_conversation_session(
        self, title: str = "Nueva conversación", provider_mode: str = "mock"
    ) -> str:
        """Crea una nueva sesión de conversación y retorna su session_id."""
        session_id = uuid.uuid4().hex
        self.repo.create_conversation_session(session_id, title, provider_mode)
        return session_id

    def get_conversation_sessions(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        """Lista sesiones ordenadas por updated_at DESC."""
        return self.repo.get_conversation_sessions(include_archived=include_archived)

    def get_conversation_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_conversation_session(session_id)

    def update_conversation_session(
        self, session_id: str, title: Optional[str] = None, is_archived: Optional[bool] = None
    ) -> bool:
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

    # Alias para compatibilidad con tests
    create_session = create_conversation_session
    rename_session = update_conversation_session
    delete_session = delete_conversation_session
    list_sessions = get_conversation_sessions

    def add_conversation_message(
        self,
        session_id: str,
        role: str,
        content: str,
        evidence: Optional[List[Dict]] = None,
        citations: Optional[Dict] = None,
        provider_mode: str = "mock",
        warnings: Optional[List[str]] = None,
        tokens_used: Optional[int] = None,
    ) -> str:
        """Añade mensaje a sesión y actualiza contador/updated_at. Retorna message_id."""
        message_id = uuid.uuid4().hex
        evidence_json = json.dumps(evidence, ensure_ascii=False) if evidence else None
        citations_json = json.dumps(citations, ensure_ascii=False) if citations else None
        warnings_json = json.dumps(warnings or [], ensure_ascii=False)
        self.repo.add_conversation_message(
            session_id=session_id,
            role=role,
            content=content,
            evidence_json=evidence_json,
            citations_json=citations_json,
            provider_mode=provider_mode,
            warnings_json=warnings_json,
            tokens_used=tokens_used,
            message_id=message_id,
        )
        return message_id

    def get_conversation_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """Mensajes ordenados por created_at ASC con evidence/citations parseados."""
        messages = self.repo.get_conversation_messages(session_id)
        for msg in messages:
            msg["evidence"] = json.loads(msg["evidence_json"]) if msg.get("evidence_json") else []
            msg["citations"] = json.loads(msg["citations_json"]) if msg.get("citations_json") else {}
            msg["warnings"] = json.loads(msg["warnings_json"]) if msg.get("warnings_json") else []
        return messages

    # ============================================================
    # CHATS
    # ============================================================

    def create_chat(
        self, session_id: Optional[str], title: str = "Nuevo chat", provider_mode: str = "mock"
    ) -> str:
        """Crea un nuevo chat y retorna su chat_id."""
        return self.settings.create_chat(session_id=session_id, title=title, provider_mode=provider_mode)

    def get_chat(self, chat_id: str) -> Optional[Dict[str, Any]]:
        return self.settings.get_chat(chat_id)

    def rename_chat(self, chat_id: str, title: str) -> bool:
        return self.settings.rename_chat(chat_id, title)

    def delete_chat(self, chat_id: str, hard: bool = False) -> bool:
        return self.settings.delete_chat(chat_id, hard=hard)

    def list_chats(self, session_id: Optional[str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
        return self.settings.list_chats(session_id=session_id, include_archived=include_archived)

    def get_chat_context(self, chat_id: str, max_messages: int = 10) -> List[Dict[str, Any]]:
        """Obtiene mensajes del chat con evidence/citations parseados, límite max_messages."""
        messages = self.settings.get_chat_messages(chat_id)
        for msg in messages:
            msg["evidence"] = json.loads(msg["evidence_json"]) if msg.get("evidence_json") else []
            msg["citations"] = json.loads(msg["citations_json"]) if msg.get("citations_json") else {}
            msg["warnings"] = json.loads(msg["warnings_json"]) if msg.get("warnings_json") else []
        return messages[-max_messages:] if len(messages) > max_messages else messages

    def add_message_with_context(
        self,
        chat_id: str,
        role: str,
        content: str,
        evidence: Optional[List[Dict]] = None,
        citations: Optional[Dict] = None,
        provider_mode: str = "mock",
        warnings: Optional[List[str]] = None,
    ) -> str:
        """Añade mensaje a chat y retorna message_id."""
        import uuid
        message_id = uuid.uuid4().hex
        evidence_json = json.dumps(evidence, ensure_ascii=False) if evidence else None
        citations_json = json.dumps(citations, ensure_ascii=False) if citations else None
        warnings_json = json.dumps(warnings or [], ensure_ascii=False)
        self.settings.add_chat_message(
            chat_id=chat_id,
            role=role,
            content=content,
            evidence_json=evidence_json,
            citations_json=citations_json,
            provider_mode=provider_mode,
            warnings_json=warnings_json,
            tokens_used=None,
            message_id=message_id,
        )
        return message_id

    # ============================================================
    # BÚSQUEDAS
    # ============================================================

    def add_search_history(
        self,
        query: str,
        filters: Optional[Dict] = None,
        results_count: int = 0,
        provider_mode: str = "mock",
        clicked_doc_id: Optional[str] = None,
        search_type: Optional[str] = None,
        warnings: Optional[List[str]] = None,
        errors: Optional[List[str]] = None,
        index_state: Optional[str] = None,
        doc_ids: Optional[List[str]] = None,
    ) -> str:
        """Registra búsqueda y retorna search_id."""
        search_id = uuid.uuid4().hex
        filters_json = json.dumps(filters, ensure_ascii=False) if filters else None
        warnings_json = json.dumps(warnings, ensure_ascii=False) if warnings else None
        errors_json = json.dumps(errors, ensure_ascii=False) if errors else None
        doc_ids_json = json.dumps(doc_ids, ensure_ascii=False) if doc_ids else None
        self.repo.add_search_history(
            search_id=search_id,
            query=query,
            filters_json=filters_json,
            results_count=results_count,
            provider_mode=provider_mode,
            clicked_doc_id=clicked_doc_id,
            search_type=search_type,
            warnings_json=warnings_json,
            errors_json=errors_json,
            index_state=index_state,
            doc_ids_json=doc_ids_json,
        )
        return search_id

    def get_search_history(self, limit: int = 50, offset: int = 0,
                            search_type: Optional[str] = None,
                            date_from: Optional[str] = None,
                            date_to: Optional[str] = None,
                            query_contains: Optional[str] = None) -> List[Dict[str, Any]]:
        history = self.repo.get_search_history(
            limit=limit, offset=offset, search_type=search_type,
            date_from=date_from, date_to=date_to, query_contains=query_contains
        )
        for item in history:
            item["filters"] = json.loads(item["filters_json"]) if item.get("filters_json") else None
            item["warnings"] = json.loads(item["warnings_json"]) if item.get("warnings_json") else []
            item["errors"] = json.loads(item["errors_json"]) if item.get("errors_json") else []
            item["doc_ids"] = json.loads(item["doc_ids_json"]) if item.get("doc_ids_json") else []
        return history

    def delete_search_history(self, search_id: str) -> bool:
        return self.repo.delete_search_history(search_id)

    def clear_search_history(self) -> int:
        return self.repo.clear_search_history()

    def clear_conversation_sessions(self) -> int:
        """Limpiar todo el historial de sesiones de conversación con cascada."""
        return self.repo.clear_conversation_sessions()

    # --- Search filtering methods ---
    def search_in_history(self, query_text: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Búsqueda de texto completo en el historial de queries."""
        return self.get_search_history(limit=limit, query_contains=query_text)

    def get_searches_by_date_range(self, date_from: str, date_to: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Filtra búsquedas por rango de fechas."""
        return self.get_search_history(limit=limit, date_from=date_from, date_to=date_to)

    def get_searches_by_type(self, search_type: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Filtra búsquedas por tipo."""
        return self.get_search_history(limit=limit, search_type=search_type)

    def get_recent_searches(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Obtiene las búsquedas más recientes."""
        return self.get_search_history(limit=limit)

    def get_search_detail(self, search_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene el detalle completo de una búsqueda con JSON parseado."""
        # Get all history and find the one with matching search_id
        all_history = self.get_search_history(limit=1000)
        for item in all_history:
            if item.get("search_id") == search_id:
                return item
        return None

    def rerun_search(self, search_id: str) -> Optional[Dict[str, Any]]:
        """
        Re-ejecuta una búsqueda histórica y retorna resultado fresco.
        
        No modifica la entrada original del historial.
        Compara el index_state original con el actual para detectar cambios.
        """
        original = self.get_search_detail(search_id)
        if not original:
            return None
        
        # Get current index state
        current_index_state = self.settings.repo.get_index_state()
        
        # Extract original search parameters
        query = original.get("query", "")
        filters = original.get("filters")
        search_type = original.get("search_type", "quick")
        limit = 12  # Default limit
        
        # Get adapter from settings
        adapter = getattr(self.settings, 'adapter', None)
        if not adapter:
            # Can't re-run without adapter
            return None
        
        # Execute fresh search
        try:
            result = adapter.search_documents(query, limit=limit)
            if hasattr(result, 'data'):
                data = result.data
            else:
                data = result
            
            return {
                "original_search_id": search_id,
                "original_index_state": original.get("index_state"),
                "current_index_state": current_index_state,
                "index_changed": original.get("index_state") != current_index_state,
                "fresh_results": data.evidence if hasattr(data, 'evidence') else [],
                "fresh_citations": data.citations if hasattr(data, 'citations') else {},
                "fresh_results_count": len(data.evidence) if hasattr(data, 'evidence') and data.evidence else 0,
            }
        except Exception as e:
            return {
                "original_search_id": search_id,
                "error": str(e),
            }

    # ============================================================
    # EVIDENCIAS / CITAS
    # ============================================================

    def add_evidence_citation(
        self,
        message_id: str,
        doc_index: int,
        page_number: int,
        section_text: str,
        source_hash: str,
        is_historical: bool = False,
    ) -> bool:
        """Añade evidencia/cita a un mensaje."""
        return self.settings.add_evidence_citation(
            message_id=message_id,
            doc_index=doc_index,
            page_number=page_number,
            section_text=section_text,
            source_hash=source_hash,
            is_historical=1 if is_historical else 0,
        )

    def get_evidence_citations(self, message_id: str) -> List[Dict[str, Any]]:
        """Obtiene evidencias/citas de un mensaje."""
        return self.settings.get_evidence_citations_by_message(message_id)

    def mark_citations_historical(self, doc_index: int, old_source_hash: str) -> int:
        """Marca citas como históricas cuando el documento cambia."""
        return self.settings.mark_citations_historical(doc_index, old_source_hash)

    # ============================================================
    # SEGURIDAD - PROVEEDORES
    # ============================================================

    def get_active_provider(self, provider_mode: str = "mock") -> Optional[Dict]:
        """Obtiene proveedor activo por modo."""
        return self.settings.get_provider(provider_mode)

    def check_provider_auth(self, provider_mode: str) -> bool:
        """Verifica si proveedor tiene autorización."""
        if provider_mode == "mock":
            return True
        return self.settings.is_ai_provider_authorized(provider_mode)

    # ============================================================
    # OPERACIONES
    # ============================================================

    def start_operation(
        self, operation_type: str, display_name: str, triggered_by: str = "user"
    ) -> str:
        """Inicia registro de operación, retorna operation_id. status='running'."""
        operation_id = uuid.uuid4().hex
        self.settings.add_operation_history(
            operation_type=operation_type,
            display_name=display_name,
            triggered_by=triggered_by,
            operation_id=operation_id,
        )
        return operation_id

    def finish_operation(
        self,
        operation_id: str,
        success: bool,
        result_summary: str = "",
        items_processed: int = 0,
        ocr_pages: int = 0,
        warnings: Optional[List[str]] = None,
        errors: Optional[List[str]] = None,
        error_code: Optional[str] = None,
    ) -> bool:
        return self.settings.finish_operation_history(
            operation_id=operation_id,
            success=success,
            result_summary=result_summary,
            items_processed=items_processed,
            ocr_pages=ocr_pages,
            warnings=warnings,
            errors=errors,
            error_code=error_code,
        )

    def delete_operation(self, operation_id: str) -> bool:
        """Elimina un registro de operación del historial (hard delete).

        Returns:
            True si el registro existía y se eliminó.
        """
        return self.settings.delete_operation_history(operation_id)

    def clear_operation_history(self) -> int:
        """Elimina todo el historial de operaciones.

        Returns:
            Número de registros eliminados.
        """
        return self.settings.clear_operation_history()

    def add_operation_history(self, operation_id: str, operation_type: str, display_name: str, **kwargs) -> bool:
        """Añade entrada al historial de operaciones."""
        return self.settings.add_operation_history(operation_id, operation_type, display_name, **kwargs)

    # --- Operation Status Markers ---
    def mark_operation_running(self, operation_id: str) -> bool:
        """Marca operación como RUNNING."""
        return self.settings.mark_operation_running(operation_id)

    def mark_operation_completed(
        self, operation_id: str, success: bool = True,
        result_summary: str = "", items_processed: int = 0,
        ocr_pages: int = 0,
    ) -> bool:
        """Marca operación como COMPLETED."""
        return self.settings.mark_operation_completed(
            operation_id=operation_id,
            success=success,
            result_summary=result_summary,
            items_processed=items_processed,
            ocr_pages=ocr_pages,
        )

    def mark_operation_failed(self, operation_id: str, error_code: str, errors: Union[List[str], str]) -> bool:
        """Marca operación como FAILED.

        Acepta una lista de errores o un mensaje único (las llamadas de la UI
        pasan el mensaje del error). El mensaje se conserva como `result_summary`
        y `errors` se persiste siempre como lista JSON.
        """
        if isinstance(errors, str):
            errors = [errors]
        return self.settings.mark_operation_failed(
            operation_id=operation_id,
            error_code=error_code,
            result_summary=errors[0] if errors else "Falló",
            errors=errors,
        )

    def get_operation_status(self, operation_id: str) -> Optional[str]:
        """Obtiene el estado actual de una operación."""
        return self.settings.repo.get_operation_status(operation_id)

    def get_operation_history(
        self, operation_type: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> List[Dict[str, Any]]:
        history = self.settings.get_operation_history(operation_type=operation_type, limit=limit, offset=offset)
        for item in history:
            item["warnings"] = json.loads(item["warnings_json"]) if item.get("warnings_json") else []
            item["errors"] = json.loads(item["errors_json"]) if item.get("errors_json") else []
        return history

    def get_operation_detail(self, operation_id: str) -> Optional[Dict[str, Any]]:
        detail = self.settings.get_operation_detail(operation_id)
        if detail:
            detail["warnings"] = json.loads(detail["warnings_json"]) if detail.get("warnings_json") else []
            detail["errors"] = json.loads(detail["errors_json"]) if detail.get("errors_json") else []
        return detail
