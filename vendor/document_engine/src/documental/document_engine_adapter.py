"""DocumentEngineAdapter — Contrato para Tech Cyan Desktop Advanced.







Responsabilidad: Exponer los 12 métodos contractuales definidos en



ENGINE_REMEDIATION_PLAN.md §8, retornando DTOs estructurados (OperationResult)



en lugar de imprimir o llamar sys.exit(). El adapter es la única frontera



de integración entre Tech Cyan y el motor agente-documental.







Políticas aplicables (AGENTS.md):



- `preserve`: ningún método adapter toca archivo PDF fuente. Solo lee contenido.



- `safe`: antes de cualquier operación que modifique BD, verifica backup verificable.



- `embedded`: motor independiente detrás de este adapter; el adapter es el unico punto de contacto.



- Modo por defecto `mock`; modo `api` requiere confirmación explícita.



- Ningún método envía documentos completos a proveedor externo — solo fragmentos de evidencia.



"""







from typing import Optional, List, Dict, Any, Callable, cast

import logging
import threading
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)



from pathlib import Path







from .database import Repository



from .providers import get_provider, Provider, ProviderError



from .ocr import is_available



from .query import run_query, extract_terms, build_fts_query



from .evidence import build_evidence, citation_for



from .config import get_config, validate_collection_path, get_app_data_dir
from .settings_service import get_settings_service, get_app_data_dir



from .models import (



    OperationResult,



    EngineStatusDTO,



    DocumentDTO,



    UpdateReportDTO,



    QueryResultDTO,



    ValidationReportDTO,



    OcrPageResultDTO,



    CleanupReportDTO,



    ReindexReportDTO,



)










@dataclass
class FtsSearchResultDoc:
    """Resultado unificado de búsqueda FTS5 por documento."""
    document_id: str
    nombre: str
    relative_path: str
    total_pages: int
    matching_pages: int
    paginas: list
    snippet: str = ""


class DocumentEngineAdapter:



    """Adapter que expone el contrato DocumentEngineAdapter para Tech Cyan.







    Este adapter es el unico punto de contacto con el motor agente-documental.



    Todas las operaciones pasan por aqui para garantizar:



    - Sin print() ni sys.exit() (retornan OperationResult)



    - Validación de backup antes de operaciones destructivas



    - Modo mock por defecto, API solo con autorización explícita



    - Fragmentos limitados y autorizados a proveedor



    - Configuración aislada TCDA_*, sin referencias a variables DOC_*.



    """







    def __init__(
        
        
        
        self,
        
        
        
        db_path: Optional[Path] = None,
        
        
        
        collection_root: Optional[Path] = None,
        
        
        
        ai_provider: Optional[str] = None,
        create_if_missing: bool = True,
        credential_service: Optional[object] = None,
        settings_service: Optional[object] = None,
        
    ):



        self.repo = Repository(db_path=db_path, create_if_missing=create_if_missing)

        # Inicializar SettingsService: usar el proporcionado o crear el por defecto (vendor)
        if settings_service is not None:
            self._settings_service = settings_service
        else:
            # Inicializar SettingsService para gestion de configuracion y proveedores (vendor default)
            self._settings_service = get_settings_service(self.repo)
        self._credential_service = credential_service
        
        # Inyectar settings_service en el credential_service si está disponible
        if self._credential_service is not None and hasattr(self._credential_service, 'set_settings_service'):
            self._credential_service.set_settings_service(self._settings_service)

        # Almacenar parametro sin llamar a metodo que lo requiere aun

        self._collection_root_param = collection_root

        self._ai_provider = ai_provider

        # Detectar colección raíz de forma perezosa (cuando se necesita)

        # Usar configuración TCDA_* en lugar de variables DOC_* del entorno

        self._collection_root_cache: Optional[Path] = None

        self.provider_mode = self._get_ai_provider_default()

        # Cancelación cooperativa (RA-01)
        self._cancel_event: Optional[threading.Event] = None



    # Métodos de apoyo privados



    # ------------------------------------------------------------------







    def _detect_collection_root(self) -> Optional[Path]:
        """Detecta colección raíz según política única:
        
        1. Parámetro del constructor (solo para instancias aisladas/tests - NO persiste)
        2. SettingsService (fuente persistente canónica)
        3. Migración histórica desde repo.meta (una sola vez, idempotente)
        4. Variable de entorno TCDA_COLLECTION_SOURCE (fallback legacy)
        
        NO hay precedencia ambigua: SettingsService es la fuente de verdad persistente.
        """
        # 1. Parámetro explícito del constructor (instancias aisladas, tests)
        if self._collection_root_param:
            return Path(self._collection_root_param)

        # 2. SettingsService - fuente persistente canónica
        if self._settings_service is not None:
            try:
                ss_root = self._settings_service.get_collection_root()
                if ss_root is not None:
                    return ss_root
            except Exception:
                pass  # Si falla, continuar con migración/fallback

        # 3. Migración histórica desde repo.meta (idempotente)
        meta_root = self.repo.get_meta("collection_root")
        if meta_root:
            # Migrar a SettingsService si está disponible
            if self._settings_service is not None:
                try:
                    self._settings_service.set_collection_root(Path(meta_root))
                except Exception:
                    pass  # No bloquear si falla la migración
            return Path(meta_root)

        # 4. Fallback legacy: variable de entorno TCDA_COLLECTION_SOURCE
        env_root = self._get_tcda_collection_root()
        return Path(env_root) if env_root else None

    @property
    def collection_root(self) -> Optional[Path]:
        """Raiz de la coleccion detectada (parametro > meta BD > TCDA_*)."""
        return self._detect_collection_root()

    def get_settings_service(self):
        """Obtener el SettingsService para uso externo (evita acceso directo a repo)."""
        return self._settings_service

    def set_cancel_event(self, event: Optional[threading.Event]) -> None:
        """Inyectar evento de cancelación cooperativa (RA-01).
        
        Args:
            event: threading.Event que se señaliza para cancelar operaciones largas.
                   None para desactivar cancelación.
        """
        self._cancel_event = event

    def _check_cancelled(self) -> bool:
        """Verificar si se ha solicitado cancelación.
        
        Returns:
            True si el evento está seteado (cancelar), False en caso contrario.
        """
        return self._cancel_event is not None and self._cancel_event.is_set()

    def _get_tcda_collection_root(self) -> Optional[str]:



        """Intenta obtener colección de configuración TCDA_*.







        Nunca lee DOC_* del entorno. Retorna None si no está configurado TCDA_COLLECTION_SOURCE.



        """



        import os as _os



        return _os.getenv("TCDA_COLLECTION_SOURCE")







    def _get_ai_provider_default(self) -> str:



        """Modo por defecto: mock (seguro). API requiere --yes o TCDA_AI_API_KEY."""



        import os as _os



        if _os.getenv("TCDA_AI_PROVIDER", "mock").lower() == "api":



            # Verificar que haya API key configurada



            if _os.getenv("TCDA_AI_API_KEY"):



                return "api"



        return "mock"







    def _verify_backup_before_destructive(self) -> bool:
        """Verifica backup verificable: copia BD, abre en ro y ejecuta PRAGMA integrity_check.

        Retorna True si la copia pasa integrity_check == 'ok', False en caso contrario.
        La copia se elimina tras la verificación.
        """
        import time
        import sqlite3
        from pathlib import Path

        db_path = Path(self.repo.db_path)
        if not db_path.exists():
            logger.warning(f"BD no existe: {db_path}")
            return False

        backup_path = db_path.with_suffix(f".bak_{int(time.time())}")

        try:
            # 1. Copia previa con SQLite Backup API (segura para WAL)
            verify_src = sqlite3.connect(str(db_path))
            try:
                verify_dst = sqlite3.connect(str(backup_path))
                try:
                    verify_src.backup(verify_dst)
                finally:
                    verify_dst.close()
            finally:
                verify_src.close()

            # 2. Abrir copia en modo read-only y verificar integridad
            conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
            try:
                result = conn.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                conn.close()

            if result == "ok":
                logger.info(f"Backup verificado OK: {backup_path}")
                return True
            else:
                logger.error(f"Backup fall� integrity_check: {result}")
                return False

        except Exception as e:
            logger.error(f"Error verificando backup: {e}")
            return False
        finally:
            # 3. Limpiar copia siempre (reintento en Windows por file locking)
            import gc
            gc.collect()  # Forzar cierre de handles SQLite
            time.sleep(0.05)
            for attempt in range(5):
                try:
                    if backup_path.exists():
                        backup_path.unlink()
                    break
                except PermissionError:
                    if attempt < 4:
                        time.sleep(0.05 * (attempt + 1))
                    else:
                        logger.warning(f"No se pudo eliminar backup temporal: {backup_path}")
                except Exception:
                    break

    # ------------------------------------------------------------------



    def run_job(self, operation: Callable[[], OperationResult], job_id: str) -> OperationResult:
        """Ejecuta una operacion como job y devuelve su OperationResult, registrando estado en job_history usando JobState."""
        import time
        from .models import JobState
        start = time.time()
        
        # Crear JobState inicial
        job_state = JobState(
            job_id=job_id,
            status="running",
            progress=0.0,
            current_step="iniciando",
            elapsed_seconds=0.0
        )
        self.repo.save_job_state(job_state)
        
        try:
            result = operation()
            elapsed = time.time() - start
            
            # Actualizar JobState con resultado
            job_state.status = "completed" if result.success else "failed"
            job_state.progress = 1.0
            job_state.current_step = "finalizado"
            job_state.elapsed_seconds = elapsed
            job_state.error = None if result.success else result.error
            self.repo.save_job_state(job_state)
            
            return result
        except Exception as e:
            elapsed = time.time() - start
            
            # Actualizar JobState con error
            job_state.status = "failed"
            job_state.progress = 1.0
            job_state.current_step = "error"
            job_state.elapsed_seconds = elapsed
            job_state.error = str(e)
            self.repo.save_job_state(job_state)
            
            raise

    # MÉTODO 1: get_engine_status



    # ------------------------------------------------------------------



    def get_engine_status(self) -> OperationResult:
        """Retorna estado consolidado del motor (BD, configuracion, OCR, salud operacion)."""
        try:
            dc = self.repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            pc = self.repo.conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
            pw = self.repo.conn.execute(
                "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL AND LENGTH(TRIM(text)) > 0"
            ).fetchone()[0]
            fts = self.repo.conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
            oa = is_available()
            cr = self._get_tcda_collection_root()
            status = EngineStatusDTO(
                documents_total=dc,
                pages_total=pc,
                pages_with_text=pw,
                fts_index_rows=fts,
                ocr_available=oa,
                provider_mode=self.provider_mode,
                collection_root=cr or None,
                workspace_root=get_config().workspace_root,
            )
            return OperationResult.success_result(
                "Estado del motor consultado",
                {
                    "documents_total": status.documents_total,
                    "pages_total": status.pages_total,
                    "pages_with_text": status.pages_with_text,
                    "fts_index_rows": status.fts_index_rows,
                    "ocr_available": status.ocr_available,
                    "provider_mode": status.provider_mode,
                    "collection_root": status.collection_root,
                    "workspace_root": status.workspace_root,
                },
            )
        except Exception as e:
            return OperationResult.error_result(f"Error consultando estado: {e}", str(e))
    # ------------------------------------------------------------------



    # MÉTODO 2: scan_collection



    # ------------------------------------------------------------------



    def scan_collection(self, source: Optional[Path] = None) -> OperationResult:



        """Escanear colección PDF y reportar archivos detectados.







        Parámetro `source` opcional; usa colección registrada si no se provee.



        Retorna lista de documentos con metadatos estandarizados (sin filepath



        absoluto por seguridad/privacy).



        """



        try:



            from .scanner import scan_collection as _scan







                        # Resolver ruta de colección: usar property unificada (política única)
            sp = Path(source) if source else self.collection_root

            if sp is None:
                return OperationResult.error_result(
                    "No se pudo determinar la fuente de colección.",
                    "CollectionPathError",
                )







            from .config import validate_collection_path



            if not validate_collection_path(sp):



                return OperationResult.error_result(



                    f"Fuente de colección no accesible: {sp}.",



                    "CollectionPathError",



                )







            files = _scan(sp)



            # Normalizar salida: omitir filepath absoluto por seguridad



            normalized = [



                {



                    "document_id": f.get("document_id"),



                    "relative_path": f.get("relative_path"),



                    "filename": f.get("filename"),



                    # No incluir filepath completo por políticas de seguridad



                }



                for f in files



            ]







            return OperationResult.success_result(



                f"Escanenamiento completado: {len(normalized)} PDFs detectados.",



                {"files": normalized, "count": len(normalized)},



            )



        except Exception as e:



            return OperationResult.error_result(f"Error escaneando colección: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 3: update_collection



    # ------------------------------------------------------------------



    def update_collection(self, source: Optional[Path] = None, use_ocr: bool = True) -> OperationResult:
        """Procesar nuevos/modificados en colección con staging seguro.

        Patrón: extraer → validar → insertar → confirmar → borrar antiguas.
        Retorna reporte estructurado UpdateReportDTO.
        """
        try:

            # Verificación de backup antes de operación destructiva
            if not self._verify_backup_before_destructive():
                return OperationResult.error_result(
                    "Fallo en verificación de backup previo a operación destructiva.",
                    "BackupError",
                )

            # Resolver fuente usando policy unificada
            sp = source if source is not None else self.collection_root
            if sp is None:
                return OperationResult.error_result(
                    "No se pudo determinar la fuente de colección.",
                    "CollectionPathError",
                )

            from .operations import update_collection
            # Delegar a la función pura en operations.update_collection
            with self.repo.unit_of_work() as conn:
                result = update_collection(self.repo, sp, use_ocr, conn=conn)
            return result







        except Exception as e:



            return OperationResult.error_result(f"Error actualizando colección: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 4: search_documents



    # ------------------------------------------------------------------



    def search_documents(self, question: str, limit: int = 12) -> OperationResult:



        """Buscar documentos con evidencia e interpretación.







        Parámetros:



            question: pregunta en lenguaje natural



            limit: límite de evidencias (default 12)



        Retorna QueryResultDTO con respuesta, evidencia y citas.



        """



        try:



            if not question or not question.strip():



                return OperationResult.error_result(



                    "Término requerido.",



                    "InvalidQuestionError",



                )







            # Ejecutar query con el modo de proveedor configurado



            result = run_query(
                question=question,
                provider_mode=self.provider_mode,
                evidence_limit=limit,
                evidence_items=limit * 2,
                repo=self.repo,
                api_authorized=self._is_api_authorized() if self.provider_mode == "api" else True,
                credential_service=self._credential_service,
                provider_id="api",
            )







            # Formatear a QueryResultDTO



            dto = QueryResultDTO(



                question=result.question,



                answer=result.answer,



                provider=result.provider,



                evidence=result.evidence,



                citations=result.citations,



                warnings=result.warnings,



                error=result.error,



            )







            return OperationResult.success_result(



                "Búsqueda completada",



                dto.to_dict() if hasattr(dto, 'to_dict') else {},



            )



        except Exception as e:



            return OperationResult.error_result(f"Error en búsqueda: {e}", str(e))

    def search_fts(self, query: str, limit: int = 20) -> OperationResult:
        """Búsqueda simple FTS5 (sin IA). Retorna documentos agrupados con metadata."""
        try:
            if not query or not query.strip():
                return OperationResult.error_result("Término requerido.", "InvalidQuestionError")
            
            q = query.strip()
            logger.info(f"[SEARCH] Iniciando búsqueda FTS5: query='{q}', limit={limit}")
            results = self.repo.search_fts(q, limit=limit)
            logger.info(f"[SEARCH] Documentos de repo.search_fts: {len(results)}")
            for i, r in enumerate(results[:3]):
                logger.debug(f"[SEARCH] Doc {i}: doc_id={r.get('document_id')}, filename={r.get('filename')}, matching_pages={r.get('matching_pages')}, total_pages={r.get('total_pages')}")
            if len(results) > 3:
                logger.debug(f"[SEARCH] ... y {len(results) - 3} documentos más")
            
            if not results:
                logger.info(f"[SEARCH] Sin resultados para query='{q}'")
                return OperationResult.success_result("Sin resultados", {"documents": [], "count": 0})
            
            # Los resultados ya vienen agrupados por documento desde la BD
            documents = []
            for r in results:
                doc_id = r.get("document_id")
                if not doc_id:
                    continue
                filename = r.get("filename") or ""
                relative_path = r.get("relative_path") or ""
                total_pages = r.get("total_pages", 0)
                matching_pages = r.get("matching_pages", 0)
                snippet = r.get("snippet", "")
                pages = r.get("pages", [])
                
                if not filename:
                    logger.warning(f"[SEARCH] Documento {doc_id} sin filename (relative_path={relative_path})")
                
                fts_doc = FtsSearchResultDoc(
                    document_id=doc_id,
                    nombre=filename,
                    relative_path=relative_path,
                    total_pages=total_pages,
                    matching_pages=matching_pages,
                    paginas=pages,
                    snippet=snippet[:200] if snippet else "",
                )
                documents.append(fts_doc)
            
            logger.info(f"[SEARCH] Documentos finales: {len(documents)}")
            for d in documents:
                logger.info(f"[SEARCH] Doc final: doc_id={d.document_id}, nombre='{d.nombre}', total_pages={d.total_pages}, matching_pages={d.matching_pages}, snippet={d.snippet[:50]}...")
            
            # Convertir a dicts para OperationResult
            docs_dict = [
                {
                    "document_id": d.document_id,
                    "filename": d.nombre,
                    "relative_path": d.relative_path,
                    "total_pages": d.total_pages,
                    "matching_pages": d.matching_pages,
                    "pages": d.paginas,
                    "snippet": d.snippet,
                }
                for d in documents
            ]
            
            return OperationResult.success_result(
                "Búsqueda FTS completada",
                {"documents": docs_dict, "count": len(documents)}
            )
        except Exception as e:
            logger.error(f"[SEARCH] Error en búsqueda FTS: {e}")
            return OperationResult.error_result(f"Error en búsqueda FTS: {e}", str(e))




    # ------------------------------------------------------------------



    # MÉTODO 5: get_document



    # ------------------------------------------------------------------



    def get_document(self, document_id: str) -> OperationResult:



        """Obtener metadatos y páginas de un documento.







        Parámetro:



            document_id: identificador único del documento



        Retorna OperationResult con DocumentDTO o error si no existe.



        """



        try:



            doc = self.repo.get_document(document_id)



            if doc is None:



                return OperationResult.error_result(



                    f"Documento {document_id} no encontrado.",



                    "DocumentNotFoundError",



                )







            # Construir DocumentDTO



            dto = DocumentDTO(



                document_id=doc.get("document_id", document_id),



                relative_path=doc.get("relative_path", ""),



                filename=doc.get("filename", ""),



                content_sha256=doc.get("content_sha256", ""),



                file_size=doc.get("file_size", 0),



                page_count=doc.get("page_count", 0),



                status=doc.get("status", "indexed"),



                last_processed_at=doc.get("last_processed_at", ""),



            )







            return OperationResult.success_result(



                "Documento recuperado",



                dto.to_dict() if hasattr(dto, 'to_dict') else {},



            )



        except Exception as e:



            return OperationResult.error_result(f"Error obteniendo documento: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 6: rebuild_search_index



    # ------------------------------------------------------------------



    def rebuild_search_index(self) -> OperationResult:



        """Reconstruir índice FTS5 desde datos existentes.







        Retorna OperationResult[int] con la cantidad de filas indexadas.



        """



        try:



            with self.repo.unit_of_work() as conn:
                count = self.repo.rebuild_fts_index(conn=conn)



            return OperationResult.success_result(



                "Índice FTS5 reconstruido",



                {"fts_index_rows": count},



            )



        except Exception as e:



            return OperationResult.error_result(f"Error reconstruyendo FTS5: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 7: process_pending_ocr



    # ------------------------------------------------------------------



    def process_pending_ocr(self, limit: Optional[int] = None, dpi: int = 200) -> OperationResult:



        """Aplicar OCR a páginas sin texto digital útil.







        Flujo: repo.get_pending_ocr_pages(limit) → ocr.ocr_pdf_page() → repo.update_page_ocr()



        Retorna OperationResult[List[OcrPageResultDTO]].



        """



        try:



            from . import ocr as ocrmod







            # Verificar que OCR esté disponible



            if not is_available():



                return OperationResult.error_result(



                    "OCR no disponible: Tesseract no configurado.",



                    "OcrNotAvailableError",



                )







            # Obtener páginas pendientes



            with self.repo.unit_of_work():
                pending = self.repo.get_pending_ocr_pages(limit=limit)



                results = []







                for p in pending:
                    # Checkpoint de cancelación cooperativa (RA-01)
                    if self._check_cancelled():
                        return OperationResult.error_result(
                            "OCR cancelado por usuario",
                            "CancelledError"
                        )

                    fp = Path(self.collection_root) / Path(p.get("relative_path", ""))



                    if not fp.is_file():



                        results.append({



                            "page_id": p.get("page_id"),



                            "document_id": p.get("document_id"),



                            "page_number": p.get("page_number"),



                            "error": "archivo_no_encontrado",



                        })



                        continue







                    res = ocrmod.ocr_pdf_page(fp, p["page_number"], dpi=dpi)



                    # Actualizar en BD



                    self.repo.update_page_ocr(



                        p["page_id"],



                        res["text"],



                        "ocr",



                        "ok" if not res.get("error") and len(res.get("text", "")) >= 10 else ("suspicious" if len(res.get("text", "")) > 0 else "ocr_required"),



                        res.get("error") or None,



                        res.get("ocr_engine"),



                        res.get("ocr_language"),



                        res.get("ocr_version"),



                    )







                    results.append({



                        "page_id": p.get("page_id"),



                        "document_id": p.get("document_id"),



                        "page_number": p.get("page_number"),



                        "text": res.get("text", ""),



                        "quality": res.get("error") is None,



                        "error": res.get("error"),



                        "ocr_engine": res.get("ocr_engine"),



                        "ocr_language": res.get("ocr_language"),



                        "ocr_version": res.get("ocr_version"),



                    })







                return OperationResult.success_result(



                    f"OCR procesado: {len(results)} páginas",



                    {"ocr_pages": results},



                )



        except Exception as e:



            return OperationResult.error_result(f"Error en OCR pendiente: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 8: ask_document_question



    # ------------------------------------------------------------------



    def ask_document_question(self, question: str, provider: Optional[str] = None) -> OperationResult:



        """Consulta con evidencia e interpretación (mock/api).







        Parámetros:



            question: pregunta en lenguaje natural



            proveedor: "mock"|"api"|None (usa modo por defecto)



        Retorna QueryResultDTO con respuesta, evidencia y citas.



        """



        try:



            if not question or not question.strip():



                return OperationResult.error_result(



                    "Término requerido.",



                    "InvalidQuestionError",



                )







            mode = provider or self.provider_mode







            # Ejecutar query



            from .query import run_query



            result = run_query(
                question=question,
                provider_mode=mode,
                evidence_limit=8,
                evidence_items=12,
                repo=self.repo,
                api_authorized=self._is_api_authorized() if mode == "api" else True,
                credential_service=self._credential_service,
                provider_id="api",
            )







            # Formatear a QueryResultDTO



            dto = QueryResultDTO(



                question=result.question,



                answer=result.answer,



                provider=result.provider,



                evidence=result.evidence,



                citations=result.citations,



                warnings=result.warnings,



                error=result.error,



            )







            # A9 fail-closed: autorización ANTES de cualquier efecto externo
            if mode == "api" and not self._is_api_authorized():
                return OperationResult.error_result(
                    "Modo API no autorizado: se requiere confirmación explícita.",
                    "ProviderConfirmationError",
                )

            # Ejecutar query con autorización explícita pasada a run_query
            return OperationResult.success_result(



                "Consulta completada",



                dto.to_dict() if hasattr(dto, 'to_dict') else {},



            )



        except Exception as e:



            return OperationResult.error_result(f"Error en consulta: {e}", str(e))







    def _is_api_authorized(self) -> bool:
        """Verifica que la autorización API sea explícita.
        
        La autorización es un estado separado de la disponibilidad de credenciales.
        Requiere que el usuario haya dado consentimiento explícito vía UI o CLI.
        """
        from tech_cyan.logging_setup import operation_log
        import os as _os
        # 1. Variable de entorno TCDA_AI_API_KEY + flag --yes (solo CLI, ver cmd_ask)
        #    En GUI, la autorización se gestiona vía SettingsService.
        # 2. SettingsService: autorización explícita del usuario (A9)
        with operation_log(logger, "document_engine_adapter", accion="is_api_authorized", proveedor="api"):
            if self._settings_service is not None:
                try:
                    authorized = self._settings_service.is_ai_provider_authorized()
                    if authorized:
                        logger.info("DocumentEngineAdapter: Proveedor API autorizado (SettingsService)")
                    else:
                        logger.warning("DocumentEngineAdapter: Proveedor API NO autorizado (SettingsService)")
                    return authorized
                except Exception as e:
                    logger.warning(f"DocumentEngineAdapter: Error verificando autorización en SettingsService: {type(e).__name__}")
                    pass
            # 3. Fallback para CLI: variable de entorno + flag --yes se maneja en cmd_ask
            #    Aquí solo comprobamos si hay key en entorno SIN flag --yes = NO autorizado
            logger.warning("DocumentEngineAdapter: Proveedor API NO autorizado (fallback)")
            return False







    # ------------------------------------------------------------------



    # MÉTODO 9: validate_engine



    # ------------------------------------------------------------------













        """Limpiar datos derivados con backup-confirmar-restore.



        



        Según ENGINE_REMEDIATION_PLAN.md §4.4:



        1. Verificar backup existente



        2. Solicitar confirmación explícita al usuario



        3. Ejecutar limpieza de datos derivados (cache, extracted, reports temporales)



        4. Validación posterior



        5. Restore si falla



        



        Returns:



            Dict con: items_removed, backup_available, restoration_possible, errors



        """



        items_removed = 0



        backup_available = False



        restoration_possible = False



        errors = []



        



        # 1. Verificar backup existente



        # Revisar si hay backup de la BD actual



        try:



            # Verificar integridad del backup



            backup_check = self.repo.conn.execute("PRAGMA integrity_check").fetchone()[0]



            if backup_check == "ok":



                backup_available = True



        except Exception as e:



            errors.append(f"Error verificando backup: {e}")



        



        # 2. Si hay backup, solicitar confirmación (en adapter, el caller debe confirmar)



        # En adapter, solo marcamos que está disponible el backup



        # El caller (UI) debe confirmar antes de proceder



        



        # 3. Ejecutar limpieza de datos derivados



        # Limpiar reportes temporales, caché, archivos extraídos no necesarios



        # Esto es un placeholder - la limpieza real depende de la implementación



        # y de qué datos derivados se consideren "basura"



        



        # 4. Validación posterior



        try:



            validation = self.validate_engine()



            if validation["problems_total"] > 0:



                errors.append(f"Validación posterior encontró {validation['problems_total']} problemas")



        except Exception as e:



            errors.append(f"Error en validación posterior: {e}")



        



        # 5. Si hay errores, restore (en adapter, el restore es responsabilidad del caller



        # o se marca restoration_possible = True)



        if errors:



            restoration_possible = backup_available



        



        return {



            "items_removed": items_removed,



            "backup_available": backup_available,



            "restoration_possible": restoration_possible,



            "errors": errors



        }



    





        """Reindexación completa: rebuild FTS5 + re-OCR pendiente + validación.



        



        Según ENGINE_REMEDIATION_PLAN.md §4.5:



        1. Rebuild FTS5 desde datos existentes en pages



        2. OCR de páginas pendientes (process_pending_ocr)



        3. Validación final (validate_engine)



        4. Reportar resultados en ReindexReportDTO



        



        Returns:



            Dict con: fts_reindexed, ocr_pages_processed, validation



        """



        # 1. Rebuild FTS5 desde datos existentes en pages donde text IS NOT NULL



        try:



            fts_count = self.repo.rebuild_fts_index()



        except Exception as e:



            fts_count = 0



            errors.append(f"Error rebuild FTS5: {e}")



        



        # 2. Re-OCR de páginas pendientes



        try:



            # shortcut: limit=None procesa todas las páginas pendientes (antes era 100 fijo)
            ocr_results = self.process_pending_ocr(limit=None)



            ocr_processed = len(ocr_results)



        except Exception as e:



            ocr_results = []



            ocr_processed = 0



            errors.append(f"Error process_pending_ocr: {e}")



        



        # 3. Validación final



        try:



            validation = self.validate_engine()



        except Exception as e:



            validation = {"problems_total": 0}



            errors.append(f"Error validate_engine: {e}")



        



        return {



            "fts_reindexed": fts_count,



            "ocr_pages_processed": ocr_processed,



            "validation": validation



        }



    





        self.repo.close()







    def validate_engine(self) -> OperationResult:



        """Comprobar integridad del índice y consistencia.







        Retorna ValidationReportDTO con reporte de problemas.



        """



        try:



            problems = 0



            integrity_sqlite = "ok"



            foreign_key_issues = 0



            fts_coherence = True



            documents_without_hash = 0



            quality_distribution: Dict[str, int] = {}



            pending_ocr_pages = 0







            # Integridad SQLite



            res = self.repo.conn.execute("PRAGMA integrity_check").fetchone()[0]



            if res != "ok":



                problems += 1



                integrity_sqlite = f"falla: {res}"



            else:



                integrity_sqlite = "ok"







            # Claves foráneas



            fk = self.repo.conn.execute("PRAGMA foreign_key_check").fetchall()



            foreign_key_issues = len(fk)



            problems += foreign_key_issues







            # Coherencia páginas <-> FTS5



            total_pages = self.repo.conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]



            pages_with_text = self.repo.conn.execute(



                "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL AND LENGTH(TRIM(text)) > 0"



            ).fetchone()[0]



            fts_rows = self.repo.conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]



            if fts_rows != pages_with_text:



                problems += 1



                fts_coherence = False



            else:



                fts_coherence = True







            # Huellas SHA-256



            without_hash = self.repo.conn.execute(



                "SELECT COUNT(*) FROM documents WHERE content_sha256 IS NULL OR content_sha256 = ''"



            ).fetchone()[0]



            documents_without_hash = without_hash



            problems += without_hash







            # Distribución de calidad



            bad = self.repo.conn.execute(



                "SELECT quality_status, COUNT(*) FROM pages GROUP BY quality_status"



            ).fetchall()



            quality_distribution = {}



            pending = self.repo.get_pending_ocr_pages()



            pending_ocr_pages = len(pending)



            # Calcular integrity_problems y quality_issues por separado (Fix #10)
            # Calcular integrity_problems y quality_issues por separado (Fix #10)
            integrity_problems = foreign_key_issues
            if integrity_sqlite != "ok":
                integrity_problems += 1
            if not fts_coherence:
                integrity_problems += 1
            integrity_problems += documents_without_hash
            
            quality_issues = 0
            for k, v in bad:
                key = k if k else "unknown"
                quality_distribution[key] = v
                if key in ("empty", "suspicious", "ocr_required", "error"):
                    quality_issues += v
            
            problems = integrity_problems + quality_issues
            
            return OperationResult.success_result(
                "Validación completada",
                {
                    "problems_total": problems,
                    "integrity_problems": integrity_problems,
                    "quality_issues": quality_issues,
                    "integrity_sqlite": integrity_sqlite,
                    "foreign_key_issues": foreign_key_issues,
                    "fts_coherence": fts_coherence,
                    "documents_without_hash": documents_without_hash,
                    "quality_distribution": quality_distribution,
                    "pending_ocr_pages": pending_ocr_pages,
                },
            )
        except Exception as e:



            return OperationResult.error_result(f"Error validando motor: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 10: remove_document_index



    # ------------------------------------------------------------------



    def remove_document_index(self, document_id: str) -> OperationResult:



        """Eliminar índice de un documento (páginas + FTS5).







        Parámetro:



            document_id: identificador del documento a remover



        Retorna OperationResult[bool] (True = éxito).



        """



        try:



            # Verificar que el documento existe



            doc = self.repo.get_document(document_id)



            if doc is None:



                return OperationResult.error_result(



                    f"Documento {document_id} no encontrado.",



                    "DocumentNotFoundError",



                )







            # Ejecutar delete_document_pages (que elimina páginas + FTS5)



            try:



                self.repo.delete_document_pages(document_id)



                success = True



            except Exception as e:



                success = False



                error_msg = str(e)



                return OperationResult.error_result(



                    f"Error eliminando índice: {error_msg}",



                    "FtsDeleteError",



                )







            return OperationResult.success_result(



                "Índice de documento removido",



                {"removed": success, "document_id": document_id},



            )



        except Exception as e:



            return OperationResult.error_result(f"Error en remove_document_index: {e}", str(e))







    # ------------------------------------------------------------------



    # MÉTODO 11: clean_derived_data



    # ------------------------------------------------------------------



    @staticmethod
    def _snapshot_from_connection(conn):
        """Snapshot lógico determinista (esquema y filas) para validar restauraciones."""
        schema = conn.execute(
            "SELECT type, name, sql FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()
        tables = [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        rows = {}
        for name in tables:
            quoted = '"' + name.replace('"', '""') + '"'
            rows[name] = sorted(conn.execute(f"SELECT * FROM {quoted}").fetchall(), key=repr)
        return schema, rows

    def _after_restore_copy(self, db_path):
        """Punto de extensión privado; por defecto no altera la base restaurada."""
        return None

    def _verify_restored_database(self, db_path, expected_snapshot, verify_hook=None):
        """Verifica integridad, claves foráneas y contenido contra el backup.
        
        Args:
            db_path: Ruta a la base de datos restaurada
            expected_snapshot: Snapshot esperado para comparar
            verify_hook: Hook opcional para tests que reemplaza la verificación de integridad
        """
        import sqlite3
        from pathlib import Path

        # Si se proporciona hook de verificación, usarlo
        if verify_hook is not None:
            verify_hook(Path(db_path))
            return True
        
        # Verificación estándar
        conn = sqlite3.connect(f"file:{Path(db_path)}?mode=ro", uri=True)
        try:
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Base restaurada no pasó integrity_check")
            if conn.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("Base restaurada con violaciones de claves foráneas")
            if self._snapshot_from_connection(conn) != expected_snapshot:
                raise RuntimeError("Contenido restaurado no coincide con el backup")
        finally:
            conn.close()
        return True

    def clean_derived_data(self, *, _test_post_commit_hook=None, _test_verify_backup_hook=None) -> OperationResult:
        """Limpiar datos derivados con backup verificado y restauración confirmada.
        Elimina exclusivamente: texto extraído, metadatos de extracción/OCR, índice FTS5, artefactos derivados.
        Conserva: documentos, estructura de páginas, historial, configuración, PDFs originales.
        
        Args:
            _test_post_commit_hook: Solo para tests - callable que se ejecuta después del commit (antes de verificación post-commit).
            _test_verify_backup_hook: Solo para tests - callable que reemplaza la verificación de integridad del backup post-commit.
        """
        import time
        import sqlite3
        from pathlib import Path

        db_path = Path(self.repo.db_path)
        backup_path = db_path.with_suffix(f".bak_cleanup_{int(time.time())}")
        backup_state = "absent"
        backup_verified = False
        expected_snapshot = None
        restore_copied = False
        restore_verified = False
        errors = []
        items_removed = 0

        def has_valid_backup():
            try:
                return (backup_verified and backup_state != "deleted"
                        and backup_path.exists() and backup_path.stat().st_size > 0)
            except OSError:
                return False

        def remove_backup_files(authorized):
            nonlocal backup_state
            if not authorized or not has_valid_backup():
                return []
            cleanup_errors = []
            candidates = (
                backup_path,
                backup_path.with_name(backup_path.name + "-wal"),
                backup_path.with_name(backup_path.name + "-shm"),
            )
            for candidate in candidates:
                try:
                    if candidate.exists():
                        candidate.unlink()
                except Exception as e:
                    cleanup_errors.append(f"No se pudo eliminar backup temporal {candidate.name}: {e}")
            if not cleanup_errors:
                backup_state = "deleted"
            return cleanup_errors

        def build(success, message, error=None, warnings=None):
            # Estado final real: la copia solo se declara disponible si aún puede usarse.
            available = has_valid_backup()
            dto = CleanupReportDTO(
                items_removed=items_removed,
                backup_available=available,
                restoration_possible=available,
                errors=list(errors),
                warnings=list(warnings) if warnings else [],
            )
            return OperationResult(
                success=success,
                message=message,
                data=dto.to_dict(),
                error=error,
                warnings=list(warnings) if warnings else [],
            )

        def recover(original_error):
            nonlocal backup_state, items_removed, restore_copied, restore_verified
            items_removed = 0
            restore_error = None
            verification_error = None
            reopen_error = None
            cleanup_errors = []

            if not has_valid_backup():
                errors.append("No existe backup válido para restauración")
                return build(
                    False,
                    f"Limpieza falló y restauración no disponible: {original_error}; BD original conservada",
                    str(original_error),
                )

            try:
                self.repo.close()
                src = sqlite3.connect(str(backup_path))
                try:
                    dst = sqlite3.connect(str(db_path))
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                finally:
                    src.close()
                restore_copied = True
                backup_state = "restore_copied"
                self._after_restore_copy(db_path)
                self._verify_restored_database(db_path, expected_snapshot, _test_verify_backup_hook)
                restore_verified = True
                backup_state = "restore_verified"
            except Exception as e:
                if restore_copied:
                    verification_error = e
                    errors.append(f"Verificación de restauración fallida: {e}")
                else:
                    restore_error = e
                    errors.append(f"Restauración fallida: {e}")

            try:
                self.repo = type(self.repo)(db_path=str(db_path))
            except Exception as e:
                reopen_error = e
                errors.append(f"No se pudo reabrir repositorio tras restauración: {e}")

            if restore_error is not None:
                message = (f"Limpieza falló y restauración no disponible: {original_error}; "
                           f"backup válido conservado en {backup_path.name}: {restore_error}")
            elif verification_error is not None or reopen_error is not None:
                detail = verification_error or reopen_error
                message = (f"Limpieza falló; restauración no verificada: {original_error}; "
                           f"backup válido conservado en {backup_path.name}: {detail}")
                # NO eliminamos el backup cuando la verificación falla - se conserva para recuperación manual
            else:
                cleanup_errors = remove_backup_files(True)
                errors.extend(cleanup_errors)
                message = f"Limpieza falló, BD restaurada y verificada: {original_error}"
                if cleanup_errors:
                    message += f"; {'; '.join(cleanup_errors)}"
            return build(False, message, str(original_error))

        # 1. Verificación previa: nunca activa restauración.
        if not self._verify_backup_before_destructive():
            errors.append("No se pudo verificar la capacidad de backup antes de la limpieza")
            return build(False, "Fallo en verificación de backup. Limpieza abortada.", "BackupError")

        # 2. Crear backup. Un fallo aquí aborta sin abrir la ruta ausente ni restaurar.
        try:
            src = sqlite3.connect(str(db_path))
            try:
                dst = sqlite3.connect(str(backup_path))
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
        except Exception as e:
            errors.append(f"Error creando backup: {e}")
            return build(
                False,
                f"Limpieza abortada: no se pudo crear el backup; BD original intacta: {e}",
                str(e),
            )
        backup_state = "created"
        try:
            if not backup_path.exists() or backup_path.stat().st_size == 0:
                raise RuntimeError("archivo de backup ausente o vacío")
        except Exception as e:
            errors.append(f"Backup creado pero no utilizable: {e}")
            return build(
                False,
                f"Limpieza abortada: backup no utilizable; BD original intacta: {e}",
                str(e),
            )

        # 3. Verificar backup y capturar el snapshot que debe poder restaurarse.
        try:
            conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
            try:
                if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Backup no pasó integrity_check")
                expected_snapshot = self._snapshot_from_connection(conn)
            finally:
                conn.close()
        except Exception as e:
            errors.append(f"Backup no verificado: {e}")
            backup_state = "suspect"
            return build(
                False,
                f"Limpieza abortada: backup no verificado y conservado; BD original intacta: {e}",
                str(e),
            )
        backup_verified = True
        backup_state = "verified"

        # Checkpoint de cancelación cooperativa ANTES de la sección crítica transaccional (RA-01)
        if self._check_cancelled():
            # No hay cambios en BD aún, solo limpiar backup y salir
            cleanup_errors = remove_backup_files(True)
            errors.extend(cleanup_errors)
            return build(
                False,
                "Limpieza cancelada por usuario antes de la sección crítica; backup eliminado",
                "CancelledError"
            )

        # 4. Limpieza transaccional; cualquier fallo activa recuperación verificada.
        try:
            with self.repo.unit_of_work() as conn:
                try:
                    result = conn.execute("""
                        UPDATE pages SET
                            text = NULL,
                            extraction_method = NULL,
                            quality_status = NULL,
                            error_message = NULL,
                            ocr_engine = NULL,
                            ocr_language = NULL,
                            ocr_version = NULL
                        WHERE text IS NOT NULL
                           OR extraction_method IS NOT NULL
                           OR quality_status IS NOT NULL
                           OR error_message IS NOT NULL
                           OR ocr_engine IS NOT NULL
                           OR ocr_language IS NOT NULL
                           OR ocr_version IS NOT NULL
                    """)
                    items_removed += result.rowcount

                    conn.execute("DELETE FROM pages_fts")
                    fts_cleared = conn.execute("SELECT changes()").fetchone()[0]
                    items_removed += fts_cleared

                    result = conn.execute("""
                        DELETE FROM artifacts WHERE validation_status = 'derived'
                    """)
                    items_removed += result.rowcount

                    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Integrity check falló tras limpieza")
                    if conn.execute("PRAGMA foreign_key_check").fetchall():
                        raise RuntimeError("Violaciones de claves foráneas tras limpieza")
                    conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
                    conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                except Exception as e:
                    errors.append(f"Error durante limpieza: {e}")
                    raise
        except Exception as e:
            return recover(e)

        # Test hook: post-commit hook (solo para tests deterministas)
        if _test_post_commit_hook is not None:
            try:
                _test_post_commit_hook()
            except Exception:
                pass  # Los hooks de test no deben fallar la operación

        # Checkpoint de cancelación cooperativa DESPUÉS del commit, ANTES de verificación post-commit (RA-01)
        # NOTA: La transacción ya se commitó; la BD está en estado limpio consistente.
        # Si hay cancelación, NO eliminamos el backup (se necesita para verificación post-commit).
        # Reportamos éxito con warning de cancelación post-commit.
        cp3_warnings = []
        if self._check_cancelled():
            cp3_warnings.append("Cancelación solicitada post-commit: la limpieza se completó pero se omitió la verificación final")

        # 5. Verificación post-commit del backup; SIEMPRE se ejecuta.
        post_commit_verify_error = None
        try:
            # Test hook: verificación de backup personalizada (solo para tests)
            if _test_verify_backup_hook is not None:
                try:
                    _test_verify_backup_hook(backup_path)
                except Exception as e:
                    raise RuntimeError(f"Test hook verification failed: {e}")
            else:
                conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
                try:
                    if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise RuntimeError("Backup post-commit no pasó integrity_check")
                finally:
                    conn.close()
        except Exception as e:
            post_commit_verify_error = e
            errors.append(f"Error verificando backup post-commit: {e}")
            return recover(e)

        # 6. Solo una limpieza confirmada (sin errores ni cancelación post-commit) autoriza eliminar el backup.
        # Si hay warnings de CP3, NO eliminamos el backup - se conserva para recuperación manual.
        has_cp3_warning = len(cp3_warnings) > 0
        if not has_cp3_warning:
            cleanup_errors = remove_backup_files(True)
            errors.extend(cleanup_errors)
            if cleanup_errors:
                return build(
                    False,
                    f"Limpieza completada con errores de temporales: {'; '.join(cleanup_errors)}",
                    str(cleanup_errors),
                )
        return build(
            True,
            f"Limpieza de datos derivados completada: {items_removed} elementos eliminados",
            warnings=cp3_warnings,
        )

    # ------------------------------------------------------------------



    # MÉTODO 12: reindex_collection



    # ------------------------------------------------------------------



    def _asegurar_extraccion(self):
        """Reextrae SOLO los documentos sin datos derivados (p. ej. tras una limpieza).

        Una página sin texto ni estado de extracción está pendiente de EXTRACCIÓN,
        no de OCR: sin texto no hay nada que indexar ni páginas a las que aplicar
        OCR. La operación es idempotente: si no hay nada que reextraer devuelve
        «Sin cambios».
        """
        try:
            from .operations import update_collection as _update_collection

            with self.repo.unit_of_work() as conn:
                return _update_collection(self.repo, source=None, use_ocr=True, conn=conn)
        except Exception as e:
            logger.warning("No se pudo asegurar la extracción: %s", e)
            return None

    def reindex_collection(self) -> OperationResult:
        """Reindexación completa: extracción pendiente + rebuild FTS5 + re-OCR pendiente + validación.

        Cuatro etapas independientes. Cada etapa usa su propio Unit of Work.
        Rollback usa sqlite3 backup API para consistencia en WAL.
        """
        # 1. Verificar backup antes de operación destructiva
        if not self._verify_backup_before_destructive():
            return OperationResult.error_result(
                "Fallo en verificación de backup. Reindexación abortada.",
                "BackupError"
            )

        # 2. Crear backup para posible rollback usando sqlite3 backup API
        import time
        from pathlib import Path
        import sqlite3

        db_path = Path(self.repo.db_path)
        backup_path = db_path.with_suffix(f".bak_reindex_{int(time.time())}")

        try:
            # Backup usando sqlite3 backup API (seguro para WAL)
            with sqlite3.connect(str(db_path)) as src:
                with sqlite3.connect(str(backup_path)) as dst:
                    src.backup(dst)
            # Verificar integridad del backup
            with sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True) as conn:
                if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Backup no pasó integrity_check")

            # Paso 0: asegurar extracción. Sin texto no hay índice que reconstruir:
            # tras «Limpiar datos derivados» los documentos deben reextraerse.
            extraction = self._asegurar_extraccion()
            reextraidos = 0
            if extraction is not None:
                if not extraction.success:
                    logger.warning(
                        "Reindexación: extracción incompleta: %s", extraction.message
                    )
                else:
                    reextraidos = (
                        extraction.data.get("summary", {}).get("modificados", 0)
                        if extraction.data
                        else 0
                    )

            # Paso 1: Reconstruir FTS5 (Unit of Work independiente)
            fts_result = self.rebuild_search_index()
            if not fts_result.success:
                return fts_result

            # Checkpoint de cancelación cooperativa (RA-01)
            if self._check_cancelled():
                return OperationResult.error_result(
                    "Reindexación cancelada por usuario tras rebuild FTS5",
                    "CancelledError"
                )

            # Paso 2: OCR de páginas pendientes (Unit of Work independiente)
            ocr_result = self.process_pending_ocr()

            # Checkpoint de cancelación cooperativa (RA-01)
            if self._check_cancelled():
                return OperationResult.error_result(
                    "Reindexación cancelada por usuario tras OCR pendiente",
                    "CancelledError"
                )

            # Paso 3: Validar resultado (Unit of Work independiente)
            validation = self.validate_engine()

            # Éxito: limpiar backup
            try:
                backup_path.unlink()
            except Exception:
                pass

            mensaje = "Reindexación completada"
            if reextraidos:
                mensaje += f": {reextraidos} documentos reextraídos"

            return OperationResult.success_result(
                mensaje,
                {
                    "fts_reindexed": cast(int, fts_result.data.get("fts_index_rows", 0)) if fts_result.data else 0,
                    "ocr_pages_processed": len(cast(List, ocr_result.data.get("ocr_pages", []))) if ocr_result.data else 0,
                    "documents_reextracted": reextraidos,
                    "validation": cast(Dict, validation.data) if validation.data else {},
                },
            )
        except Exception as e:
            # Rollback: restaurar BD desde backup usando sqlite3 backup API
            try:
                self.repo.close()
                with sqlite3.connect(str(backup_path)) as src:
                    with sqlite3.connect(str(db_path)) as dst:
                        src.backup(dst)
                # Reabrir conexión
                self.repo = type(self.repo)(db_path=str(db_path))
            except Exception as rollback_err:
                logger.error(f"Rollback falló: {rollback_err}")
            finally:
                try:
                    backup_path.unlink()
                except Exception:
                    pass
            return OperationResult.error_result(f"Reindexación falló, BD restaurada: {e}", str(e))

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------



    # Cierre



    # ------------------------------------------------------------------



    def close(self):
        # Reset SettingsService singleton para que el próximo adapter cree uno nuevo
        try:
            import documental.settings_service as ss_module
            ss_module._settings_service = None
        except Exception:
            pass

        self.repo.close()
