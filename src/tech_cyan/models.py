"""Modelos y DTOs de dominio para Tech Cyan Desktop Advanced.

Extiende los DTOs del motor documental con tipos específicos de la capa de aplicación
(historial de conversaciones, búsquedas y operaciones).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime


# --- DTOs de Historial ---

@dataclass
class ConversationSessionDTO:
    """Sesión de conversación (chat temático)."""
    session_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int
    provider_mode: str  # 'mock' | 'api'
    is_archived: bool
    deleted_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "message_count": self.message_count,
            "provider_mode": self.provider_mode,
            "is_archived": self.is_archived,
            "deleted_at": self.deleted_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationSessionDTO':
        return cls(**data)


@dataclass
class ConversationMessageDTO:
    """Mensaje individual dentro de una sesión (pregunta o respuesta)."""
    message_id: str
    session_id: str
    role: str  # 'user' | 'assistant'
    content: str
    created_at: str
    provider_mode: str                       # 'mock' | 'api'
    evidence_json: Optional[str] = None      # JSON: evidencia con refs y citations
    citations_json: Optional[str] = None     # JSON: citations válidas/inválidas
    warnings_json: Optional[str] = None      # JSON array de warnings
    tokens_used: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "session_id": self.session_id,
            "role": self.role,
            "content": self.content,
            "created_at": self.created_at,
            "provider_mode": self.provider_mode,
            "evidence_json": self.evidence_json,
            "citations_json": self.citations_json,
            "warnings_json": self.warnings_json,
            "tokens_used": self.tokens_used,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationMessageDTO':
        return cls(**data)


@dataclass
class SearchHistoryDTO:
    """Registro de una búsqueda realizada por el usuario."""
    search_id: str
    query: str
    results_count: int
    provider_mode: str                       # 'mock' | 'api'
    created_at: str
    filters_json: Optional[str] = None       # JSON: filtros aplicados (extensible)
    clicked_doc_id: Optional[str] = None     # document_id si abrió resultado

    def to_dict(self) -> Dict[str, Any]:
        return {
            "search_id": self.search_id,
            "query": self.query,
            "results_count": self.results_count,
            "provider_mode": self.provider_mode,
            "created_at": self.created_at,
            "filters_json": self.filters_json,
            "clicked_doc_id": self.clicked_doc_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SearchHistoryDTO':
        return cls(**data)


@dataclass
class OperationHistoryDTO:
    """Registro de una operación documental (scan, update, ocr, rebuild, validate, reindex, clean)."""
    operation_id: str
    operation_type: str                      # 'scan'|'update'|'ocr'|'rebuild'|'validate'|'reindex'|'clean'
    display_name: str                        # 'Escanear Colección', 'Actualizar', etc.
    started_at: str
    status: str                              # 'running'|'completed'|'failed'|'cancelled'
    result_summary: str
    created_at: str
    triggered_by: str = 'user'               # 'user'|'auto'|'scheduled'
    items_processed: int = 0
    ocr_pages: int = 0
    finished_at: Optional[str] = None
    duration_seconds: Optional[float] = None
    warnings_json: Optional[str] = None      # JSON array
    errors_json: Optional[str] = None        # JSON array
    error_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "operation_type": self.operation_type,
            "display_name": self.display_name,
            "started_at": self.started_at,
            "status": self.status,
            "result_summary": self.result_summary,
            "created_at": self.created_at,
            "triggered_by": self.triggered_by,
            "items_processed": self.items_processed,
            "ocr_pages": self.ocr_pages,
            "finished_at": self.finished_at,
            "duration_seconds": self.duration_seconds,
            "warnings_json": self.warnings_json,
            "errors_json": self.errors_json,
            "error_code": self.error_code,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OperationHistoryDTO':
        return cls(**data)


@dataclass
class EvidenceCitationDTO:
    """Evidencia/cita ligera referenciada a documento para respuestas históricas.
    
    No duplica contenido PDF: solo metadatos y referencia.
    is_historical=True marca referencias a documentos que cambiaron.
    source_hash permite detectar cambios en el documento/index.
    """
    evidence_id: str
    message_id: str
    doc_index: int
    page_number: int
    section_text: str
    source_hash: str
    is_historical: bool
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "message_id": self.message_id,
            "doc_index": self.doc_index,
            "page_number": self.page_number,
            "section_text": self.section_text,
            "source_hash": self.source_hash,
            "is_historical": self.is_historical,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EvidenceCitationDTO':
        return cls(**data)


# --- Utilidades ---

def new_id() -> str:
    """Genera un ID único (UUID v4 hex)."""
    import uuid
    return uuid.uuid4().hex


def now_iso() -> str:
    """Timestamp actual en formato ISO 8601."""
    return datetime.now().isoformat()


def to_json(obj: Any) -> str:
    """Serializa a JSON compacto."""
    import json
    return json.dumps(obj, ensure_ascii=False)


def from_json(json_str: Optional[str], default: Any = None) -> Any:
    """Deserializa JSON con fallback."""
    if not json_str:
        return default
    import json
    try:
        return json.loads(json_str)
    except Exception:
        return default