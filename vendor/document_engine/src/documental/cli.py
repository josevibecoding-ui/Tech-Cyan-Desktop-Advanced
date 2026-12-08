"""CLI Fase 1 simplificado.
Excepciones personalizadas para permitir reutilización desde GUI sin sys.exit().
"""
import sys
import argparse
from pathlib import Path

from .models import (OperationResult, JobState, EngineStatusDTO, DocumentDTO,
                     UpdateReportDTO, QueryResultDTO, OcrPageResultDTO, ValidationReportDTO)
from .config import get_collection_source, get_workspace_root, ensure_directories, validate_collection_path, get_config
from .operations import update_collection


class CollectionPathError(Exception):
    """Ruta de colección inválida o no accesible."""
    pass


class OCRNotAvailableError(Exception):
    """Tesseract no configurado o indisponible."""
    pass


class InvalidQuestionError(Exception):
    """Pregunta vacía o inválida."""
    pass


class ProviderConfirmationError(Exception):
    """Falta confirmación explícita para modo API (uso con --yes)."""
    pass


class ValidationError(Exception):
    """Errores de validación de integridad detectados."""
    pass


class ExtractionError(Exception):
    """Errores en la extracción de PDF o proceso OCR."""
    pass
from .scanner import scan_collection
from .database import Repository
from .extractor import extract_pdf_digital, extract_pdf
def cmd_status(args) -> OperationResult:
    """Retorna estado del motor como OperationResult (no imprime ni usa sys.exit())."""
    repo = Repository()
    try:
        dc = repo.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        pc = repo.conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        pw = repo.conn.execute(
            "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL AND LENGTH(TRIM(text)) > 0"
        ).fetchone()[0]
        fts = repo.conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
        return OperationResult.success_result(
            "Estado del motor consultado",
            {
                "documents_total": dc,
                "pages_total": pc,
                "pages_with_text": pw,
                "fts_index_rows": fts,
            },
        )
    except Exception as e:
        return OperationResult.error_result(f"Error consultando estado: {e}", str(e))
    finally: repo.close()
def cmd_scan(args) -> OperationResult:
    """Escanear colección y retornar reporte estructurado (OperationResult)."""
    repo = Repository()
    try:
        # Por defecto: la colección ya registrada en la BD; no la raíz global
        source = args.source or repo.get_meta("collection_root") or get_collection_source()
        sp = Path(source) if source else None
        if not sp:
            return OperationResult.error_result("No se pudo determinar la fuente de colección.")
        if not validate_collection_path(sp):
            return OperationResult.error_result(f"Fuente de colección no accesible: {source}")
        
        files = scan_collection(sp)
        nuevos = [f for f in files if not repo.document_exists(f["document_id"])]
        
        # Construir reporte estructurado
        detalles = []
        for f in files[:20]:  # límite para el reporte
            detalles.append({
                "document_id": f["document_id"],
                "filename": f["filename"],
                "nuevo": repo.document_exists(f["document_id"]) is False,
            })
        
        report = {
            "total_pdfs": len(files),
            "nuevos": len(nuevos),
            "fuente": str(source) if source else None,
        }
        
        return OperationResult.success_result(
            f"Escanenamiento completado: {len(files)} PDFs, {len(nuevos)} nuevos",
            {"report": report, "detalles": detalles},
        )
    except CollectionPathError as e:
        return OperationResult.error_result(str(e))
    except Exception as e:
        return OperationResult.error_result(f"Error durante el escaneo: {e}", str(e))
    finally: repo.close()
def _store_document(repo, fi, meta, pages):
    """Registra documento y páginas (con metadatos de fingerprint)."""
    did = fi["document_id"]
    repo.insert_document(did, fi["relative_path"], fi["filename"],
                         meta["content_sha256"], meta["file_size"],
                         meta["modified_at"], len(pages))
    ocr_total = 0
    for p in pages:
        if p.get("extraction_method") == "ocr":
            ocr_total += 1
        repo.insert_page(f"{did}-p{p['page_number']}", did, p["page_number"],
                         p["text"], p["extraction_method"], p["quality_status"],
                         p["error_message"], p.get("ocr_engine"),
                         p.get("ocr_language"), p.get("ocr_version"))
    return ocr_total


def _copy_pages_from(repo, source_doc_id, fi, meta):
    """Reutiliza la extracción de un contenido idéntico (duplicado exacto).

    Dos ubicaciones conservan dos registros de documento; el texto extraído
    se copia sin volver a leer el PDF (AGENTS.md §7.4 y §8).
    """
    src_pages = repo.get_pages_by_document(source_doc_id)
    if not src_pages:
        return 0
    did = fi["document_id"]
    repo.insert_document(did, fi["relative_path"], fi["filename"],
                         meta["content_sha256"], meta["file_size"],
                         meta["modified_at"], len(src_pages))
    ocr_total = 0
    for p in src_pages:
        if p.get("extraction_method") == "ocr":
            ocr_total += 1
        repo.insert_page(f"{did}-p{p['page_number']}", did, p["page_number"],
                         p["text"], p["extraction_method"], p["quality_status"],
                         p["error_message"], p.get("ocr_engine"),
                         p.get("ocr_language"), p.get("ocr_version"))
    return ocr_total


def cmd_update(args):
    """Actualización manual: procesa solo archivos nuevos o modificados.

    Criterio de cambio: SHA-256 del contenido (no el nombre ni la fecha).
    Un hash idéntico nunca provoca reextracción (AGENTS.md §7).
    Delega la lógica de negocio en operations.update_collection.
    """
    from .operations import update_collection, ExtractionError
    from argparse import Namespace
    
    repo = Repository()
    try:
        source = args.source or repo.get_meta("collection_root") or get_collection_source()
        sp = Path(source) if source else None
        if sp and not validate_collection_path(sp):
            raise CollectionPathError(f"No accesible: {source}")
        use_ocr = not args.no_ocr
        
        with repo.unit_of_work() as conn:
            result = update_collection(repo, sp, use_ocr, conn=conn)
        return result
    except CollectionPathError:
        raise
    except ExtractionError as e:
        return OperationResult.error_result(str(e), str(e))
    except Exception as e:
        return OperationResult.error_result(f"Error actualizando colección: {e}", str(e))
    finally:
        repo.close()


def cmd_search(args) -> OperationResult:
    """Buscar documentos y retornar resultados como OperationResult."""
    repo = Repository()
    try:
        q = args.query.strip()
        if not q:
            return OperationResult.error_result("Término requerido.", str(InvalidQuestionError("Término requerido.")))
        r = repo.search_fts(q, args.limit if args.limit else 20)
        if not r:
            return OperationResult.success_result(
                "Sin resultados",
                {"results": [], "message": "No se encontraron coincidencias."}
            )
        # Formatear resultados estructurados (incluye filename y relative_path)
        results = []
        for rt in r:
            results.append({
                "page_number": rt.get("page_number"),
                "document_id": rt.get("document_id"),
                "text": rt.get("text") or "",
                "extraction_method": rt.get("extraction_method"),
                "quality_status": rt.get("quality_status"),
                "filename": rt.get("filename", ""),
                "relative_path": rt.get("relative_path", ""),
            })
        return OperationResult.success_result(
            "Búsqueda completada",
            {"results": results, "count": len(results)}
        )
    except InvalidQuestionError as e:
        return OperationResult.error_result(str(e), str(e))
    except Exception as e:
        return OperationResult.error_result(f"Error durante la búsqueda: {e}", str(e))
    finally: repo.close()
def cmd_show(args) -> OperationResult:
    """Mostrar documento y sus páginas como OperationResult."""
    repo = Repository()
    try:
        d = repo.get_document(args.document_id)
        if not d:
            return OperationResult.error_result("Documento no encontrado.", "Documento no encontrado.")
        # Construir resultado con metadatos y páginas resumidas
        pages_data = []
        pages = repo.get_pages_by_document(args.document_id)
        for p in pages[:5]:
            pages_data.append({
                "page_number": p.get("page_number"),
                "text_preview": (p.get("text") or "")[:70],
                "extraction_method": p.get("extraction_method"),
                "quality_status": p.get("quality_status"),
            })
        return OperationResult.success_result(
            "Documento consultado",
            {
                "document_id": d.get("document_id"),
                "filename": d.get("filename"),
                "page_count": d.get("page_count"),
                "pages": pages_data,
            },
        )
    except Exception as e:
        return OperationResult.error_result(f"Error consultando documento: {e}", str(e))
    finally: repo.close()

def cmd_rebuild_index(args) -> OperationResult:
    """Reconstruir índice FTS5 y retornar reporte como OperationResult."""
    repo = Repository()
    try:
        with repo.unit_of_work() as conn:
            count = repo.rebuild_fts_index(conn=conn)
        return OperationResult.success_result(
            "Índice FTS5 reconstruido",
            {"indexed_documents": count}
        )
    except Exception as e:
        return OperationResult.error_result(f"Error reconstruyendo FTS5: {e}", str(e))
    finally: repo.close()

def cmd_ocr(args) -> OperationResult:
    """OCR local de páginas pendientes y retornar reporte como OperationResult."""
    from . import ocr as ocrmod
    if not ocrmod.is_available():
        return OperationResult.error_result("OCR no disponible: Tesseract no instalado o deshabilitado.")
    repo = Repository()
    try:
        root_value = repo.get_meta("collection_root")
        root = Path(args.source) if args.source else (Path(root_value) if root_value else get_collection_source())
        if not root:
            return OperationResult.error_result("Fuente de colección no configurada.")
        if not root.is_dir():
            return OperationResult.error_result(f"Raíz de colección no accesible: {root}")
        with repo.unit_of_work() as conn:
            pending = repo.get_pending_ocr_pages(limit=args.limit, conn=conn)
            if not pending:
                return OperationResult.success_result(
                    "Sin páginas pendientes de OCR",
                    {"processed": 0, "ok": 0, "suspicious": 0, "failed": 0}
                )
            # Agrupar por documento para abrir cada PDF una sola vez
            by_doc = {}
            for p in pending:
                by_doc.setdefault(p["document_id"], []).append(p)
            done = ok = still = failed = 0
            detail = []
            for did, pages in by_doc.items():
                rel = pages[0]["relative_path"]
                fp = root / rel
                if not fp.is_file():
                    failed += len(pages)
                    detail.append({
                        "document_id": did,
                        "relative_path": rel,
                        "pages": len(pages),
                        "error": "archivo_no_encontrado",
                    })
                    continue
                for p in pages:
                    res = ocrmod.ocr_pdf_page(fp, p["page_number"], dpi=args.dpi)
                    text = res["text"]
                    cc = len(text)
                    if res["error"]:
                        quality = "ocr_required"
                        error_msg = res["error"] or "ocr_baja_calidad"
                        failed += 1
                        detail.append({
                            "document_id": did,
                            "page_number": p["page_number"],
                            "error": error_msg,
                        })
                    elif cc == 0:
                        quality = "ocr_required"
                        failed += 1
                        detail.append({
                            "document_id": did,
                            "page_number": p["page_number"],
                            "error": "sin_texto",
                        })
                    elif cc < 10:
                        quality = "suspicious"
                        still += 1
                        detail.append({
                            "document_id": did,
                            "page_number": p["page_number"],
                            "text": text,
                            "quality": False,
                        })
                    else:
                        quality = "ok"
                        ok += 1
                        detail.append({
                            "document_id": did,
                            "page_number": p["page_number"],
                            "text": text,
                            "quality": True,
                        })
                    repo.update_page_ocr(
                        p["page_id"], text, "ocr", quality,
                        None if quality == "ok" else (res["error"] or "ocr_baja_calidad"),
                        res["ocr_engine"], res["ocr_language"], res["ocr_version"],
                        conn=conn)
                    done += 1
            count = repo.rebuild_fts_index(conn=conn)
            report = {
                "processed": done,
                "ok": ok,
                "suspicious": still,
                "failed": failed,
                "indexed": count,
            }
            message = f"OCR finalizado: {done} páginas | ok={ok} | sospechosas={still} | sin texto/fallo={failed}"
            return OperationResult.success_result(message, report)
    except CollectionPathError as e:
        return OperationResult.error_result(str(e))
    except OCRNotAvailableError as e:
        return OperationResult.error_result(str(e))
    except Exception as e:
        return OperationResult.error_result(f"Error durante OCR: {e}", str(e))
    finally: repo.close()

def cmd_ask(args) -> OperationResult:
    """Consulta con evidencia e interpretación y retornar QueryResultDTO en OperationResult."""
    from .query import run_query, render_answer
    from .database import Repository
    q = " ".join(args.question).strip()
    if not q:
        return OperationResult.error_result("Pregunta requerida.", str(InvalidQuestionError("Pregunta requerida.")))
    mode = args.provider or get_config().ai_provider
    # A9: Autorización API explícita — --yes NO autoriza API, solo --api-authorized lo hace
    api_authorized = (mode == "api" and args.api_authorized)
    if mode == "api" and not api_authorized:
        return OperationResult.error_result(
            "Modo API requiere autorización explícita: use --api-authorized para confirmar el envío de fragmentos al proveedor externo.",
            "ProviderConfirmationError: modo API requiere --api-authorized"
        )
    repo = Repository(create_if_missing=True)
    try:
        r = run_query(q, repo, provider_mode=mode,
                      evidence_limit=args.evidence,
                      evidence_items=args.limit,
                      api_authorized=api_authorized)
    finally:
        repo.close()
    
    # Formatear respuesta usando render_answer internamente o construir DTO
    answer_text = render_answer(r) if render_answer else (r.answer or "")
    
    return OperationResult.success_result(
        "Consulta completada",
        {
            "question": r.question,
            "answer": answer_text,
            "provider": r.provider,
            "evidence": [{"id": e["id"], "text": e["text"], "refs": [{"document_id": r["document_id"], "filename": r["filename"], "page": r["page_number"]} for r in e["refs"]]} for e in r.evidence],
            "citations": r.citations,
            "warnings": r.warnings,
        }
    )


def cmd_validate(args) -> OperationResult:
    """Comprobar integridad del índice y retornar reporte como OperationResult."""
    repo = Repository()
    try:
        # 1. Integridad SQLite
        res = repo.conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = repo.conn.execute("PRAGMA foreign_key_check").fetchall()
        
        # 2. Coherencia páginas <-> índice FTS5
        total_pages = repo.conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        pages_with_text = repo.conn.execute(
            "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL AND LENGTH(TRIM(text)) > 0"
        ).fetchone()[0]
        fts_rows = repo.conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
        fts_coherence = fts_rows == pages_with_text
        
        # 3. Huellas SHA-256
        without_hash = repo.conn.execute(
            "SELECT COUNT(*) FROM documents WHERE content_sha256 IS NULL "
            "OR content_sha256 = ''").fetchone()[0]
        dup_hashes = repo.conn.execute(
            "SELECT content_sha256, COUNT(*) FROM documents "
            "WHERE content_sha256 IS NOT NULL AND content_sha256 != '' "
            "GROUP BY content_sha256 HAVING COUNT(*) > 1").fetchall()
        
        # 4. Páginas vacías / sospechosas / OCR pendiente
        bad = repo.conn.execute(
            "SELECT quality_status, COUNT(*) FROM pages GROUP BY quality_status"
        ).fetchall()
        bad_map = {k: v for k, v in bad if k in ("empty", "suspicious", "ocr_required", "error")}
        pendientes = repo.get_pending_ocr_pages()
        
        # 5. Páginas con error de extracción
        errs = repo.conn.execute(
            "SELECT COUNT(*) FROM pages WHERE error_message IS NOT NULL "
            "AND error_message != ''").fetchone()[0]
        
        # 6. Documentos marcados y comprobación en disco
        root_value = repo.get_meta("collection_root")
        root = Path(root_value) if root_value else None
        marked = repo.conn.execute(
            "SELECT document_id, status, relative_path FROM documents "
            "WHERE status != 'indexed'").fetchall()
        missing_on_disk = 0
        if root:
            for (rel,) in repo.conn.execute("SELECT relative_path FROM documents").fetchall():
                if not (root / rel).is_file():
                    missing_on_disk += 1
        
        # 7. Último procesamiento
        last = repo.conn.execute(
            "SELECT run_type, started_at, files_processed, pages_extracted, pages_ocr "
            "FROM processing_runs ORDER BY run_id DESC LIMIT 1").fetchone()
        
        report = {
            "integrity_sqlite": res,
            "foreign_key_issues": len(fk),
            "fts_coherence": fts_coherence,
            "total_pages": total_pages,
            "pages_with_text": pages_with_text,
            "fts_rows": fts_rows,
            "documents_without_hash": without_hash,
            "dup_hashes_count": len(dup_hashes),
            "quality_distribution": bad_map,
            "pending_ocr_pages": len(pendientes),
            "pages_with_error": errs,
            "marked_documents": len(marked),
            "missing_on_disk": missing_on_disk,
            "last_processing_run": last,
        }
        
        total_problems = (
            (1 if res != "ok" else 0) +
            len(fk) +
            (0 if fts_coherence else 1) +
            without_hash +
            len(dup_hashes) +
            missing_on_disk
        )
        
        return OperationResult.success_result(
            "Validación completada",
            {
                "problems_total": total_problems,
                "report": report,
                "ok": total_problems == 0,
            }
        )
    except Exception as e:
        return OperationResult.error_result(f"Error durante la validación: {e}", str(e))
    finally: repo.close()


def main():
    # Consola Windows (cp1252) no puede representar todos los glifos OCR/Unicode
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    # En PyInstaller, stdin puede no estar disponible o no tener isatty()
    # Manejar stdin de forma segura
    try:
        stdin_isatty = hasattr(sys.stdin, "isatty") and sys.stdin.isatty()
    except Exception:
        stdin_isatty = False
    # En PyInstaller, stdin puede no estar disponible o no tener isatty()
    # No intentamos redirigir a os.devnull (causa deadlock en Windows frozen).
    # Simplemente verificamos si es tty de forma segura; si falla, asumimos no interactivo.
    # argparse no leerá de stdin si no se le piden argumentos posicionales.
    parser = argparse.ArgumentParser(prog="documental", description="Agente documental PDF")
    sub = parser.add_subparsers(dest="command")
    p1 = sub.add_parser("status", help="Estado")
    p1.set_defaults(func=cmd_status)
    p2 = sub.add_parser("scan", help="Inventario")
    p2.add_argument("--source")
    p2.set_defaults(func=cmd_scan)
    p3 = sub.add_parser("update", help="Extraer")
    p3.add_argument("--source")
    p3.add_argument("--no-ocr", action="store_true", help="Deshabilitar OCR en esta ejecución")
    p3.set_defaults(func=cmd_update)
    p4 = sub.add_parser("search", help="Buscar")
    p4.add_argument("query")
    p4.add_argument("--limit", type=int, default=20)
    p4.set_defaults(func=cmd_search)
    p5 = sub.add_parser("show", help="Mostrar")
    p5.add_argument("document_id")
    p5.add_argument("--page", type=int)
    p5.set_defaults(func=cmd_show)
    p6 = sub.add_parser("rebuild-index", help="Reconstruir índice FTS5")
    p6.set_defaults(func=cmd_rebuild_index)
    p7 = sub.add_parser("ocr", help="OCR local de páginas pendientes")
    p7.add_argument("--source", help="Raíz de la colección (por defecto: la usada en update)")
    p7.add_argument("--limit", type=int, default=None, help="Máximo de páginas a procesar")
    p7.add_argument("--dpi", type=int, default=None, help="Resolución de render (por defecto: OCR_DPI, 200)")
    p7.set_defaults(func=cmd_ocr)
    p8 = sub.add_parser("ask", help="Consulta con evidencia citable (mock por defecto)")
    p8.add_argument("question", nargs="+", help="Pregunta en español")
    p8.add_argument("--provider", choices=["mock", "api"], default=None,
                    help="Proveedor de síntesis (por defecto: TCDA_AI_PROVIDER o mock, sin red)")
    p8.add_argument("--limit", type=int, default=8, help="Máximo de evidencias (por defecto: 8)")
    p8.add_argument("--evidence", type=int, default=12, help="Máximo de resultados FTS5 a considerar")
    p8.add_argument("--yes", action="store_true", help="Confirma operaciones destructivas (no autoriza API)")
    p8.add_argument("--api-authorized", action="store_true", help="Autoriza explícitamente el uso de proveedor API externo (requerido en modo api)")
    p8.set_defaults(func=cmd_ask)
    p9 = sub.add_parser("validate", help="Comprobar integridad del índice")
    p9.set_defaults(func=cmd_validate)
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return OperationResult.success_result("Ayuda mostrada")
    try:
        result = args.func(args)
        # Si el resultado es OperationResult, mostrar mensaje y data
        if isinstance(result, OperationResult):
            if result.success:
                print(f"Éxito: {result.message}")
                if result.data:
                    # Formateo simple de datos para consola
                    for k, v in result.data.items():
                        if not isinstance(v, (list, dict)) or len(str(v)) < 200:
                            print(f"  {k}: {v}")
                        else:
                            print(f"  {k}: [datos omitidos para brevedad]")
            else:
                print(f"Error: {result.error or result.message}")
                if result.data:
                    print(f"  Detalle: {result.data}")
        return
    except CollectionPathError as e:
        print(f"Error de colección: {e}")
        raise
    except InvalidQuestionError as e:
        print(f"Error de pregunta: {e}")
        raise
    except OCRNotAvailableError as e:
        print(f"Error de OCR: {e}")
        raise
    except ProviderConfirmationError as e:
        print(f"Confirmación requerida: {e}")
        print("Use --api-authorized para autorizar el proveedor API externo.")
        raise
    except ValidationError as e:
        print(f"Validación fallida: {e}")
        raise
    except ExtractionError as e:
        print(f"Error de extracción: {e}")
        raise
    except Exception as e:
        print(f"Error inesperado: {e}")
        raise