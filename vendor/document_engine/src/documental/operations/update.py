"""Lógica de negocio para actualización de colección (extraída de cli.py).
Función pura que recibe repo y parámetros tipados, sin dependencias de argparse.
"""
import logging
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any

from ..fingerprint import compute_file_metadata
from ..config import validate_collection_path, get_collection_source
from ..scanner import scan_collection
from ..extractor import extract_pdf
from ..models import OperationResult
from ..database import Repository

logger = logging.getLogger(__name__)


def _copy_pages_from(repo, origen: str, fi: dict, meta: dict, conn=None) -> int:
    """Copiar páginas de un documento origen a un documento destino (duplicado)."""
    pages = repo.get_pages_by_document(origen, conn=conn)
    ocr_total = 0
    did = fi["document_id"]
    for p in pages:
        repo.insert_page(
            f"{did}-p{p['page_number']}",
            did, p["page_number"],
            p["text"], p["extraction_method"], p["quality_status"],
            p["error_message"], p.get("ocr_engine"),
            p.get("ocr_language"), p.get("ocr_version"),
            conn=conn)
        if p.get("ocr_engine"):
            ocr_total += 1
    return ocr_total


def _handle_duplicado(repo, origen: str, fi: dict, meta: dict, did: str, conn=None) -> bool:
    """Procesa un documento duplicado."""
    _copy_pages_from(repo, origen, fi, meta, conn=conn)
    (conn if conn is not None else repo.conn).execute(
        "UPDATE documents SET status='duplicate' WHERE document_id=?", (fi["document_id"],))
    return True


def _documentos_sin_datos_derivados(repo, conn=None) -> set:
    """Documentos con páginas sin datos derivados (text/quality_status/extraction_method NULL).

    Es el estado que deja `clean_derived_data`: el hash del documento sigue vigente,
    pero sus páginas no tienen texto ni estado de extracción, así que el documento
    debe reextraerse aunque el fichero de origen no haya cambiado.
    """
    c = conn if conn is not None else repo.conn
    rows = c.execute(
        "SELECT DISTINCT document_id FROM pages "
        "WHERE text IS NULL AND extraction_method IS NULL AND quality_status IS NULL"
    ).fetchall()
    return {r[0] for r in rows}


def _handle_modificado(repo, fp: Path, fi: dict, meta: dict, did: str, use_ocr: bool, conn=None) -> bool:
    """Procesa un documento modificado con staging transaccional.

    Devuelve False si la extracción no produjo ninguna página (fallo total del
    lector): en ese caso las páginas previas se conservan intactas. Una página en
    blanco marcada como 'failed' NO invalida el resto del documento.
    """
    pr_new = extract_pdf(fp, use_ocr=use_ocr)
    paginas = [p for p in pr_new if p.get("page_number", 0) > 0]
    if not paginas:
        logger.error("Extracción sin páginas para %s: se conservan las páginas previas", fp.name)
        return False

    c = conn if conn is not None else repo.conn
    c.execute("SAVEPOINT staging")
    try:
        repo.delete_document_pages(did, conn=conn)
        for p in paginas:
            repo.insert_page(
                f"{did}-p{p['page_number']}", did, p["page_number"],
                p["text"], p["extraction_method"], p["quality_status"],
                p["error_message"], p.get("ocr_engine"),
                p.get("ocr_language"), p.get("ocr_version"),
                conn=conn)
        c.execute(
            "UPDATE documents SET content_sha256=?, file_size=?, modified_at=?, page_count=?, "
            "status='indexed', last_processed_at=datetime('now') WHERE document_id=?",
            (meta["content_sha256"], meta["file_size"], meta["modified_at"], len(paginas), did))
        c.execute("RELEASE SAVEPOINT staging")
    except Exception as e:
        c.execute("ROLLBACK TO SAVEPOINT staging")
        raise RuntimeError(f"Error staging: {e}")
    return True


def _handle_nuevo(repo, fi: dict, meta: dict, fp: Path, use_ocr: bool, conn=None) -> Dict[str, Any]:
    """Procesa un documento nuevo. Retorna info para el reporte."""
    pr = extract_pdf(fp, use_ocr=use_ocr)

    # INSERTAR el documento PRIMERO (falta en el original vendor)
    repo.insert_document(
        fi["document_id"],
        fi["relative_path"],
        fi["filename"],
        meta["content_sha256"],
        meta["file_size"],
        meta["modified_at"],
        len(pr),
        conn=conn)

    ocr_count = 0
    for p in pr:
        repo.insert_page(
            f"{fi['document_id']}-p{p['page_number']}",
            fi["document_id"], p["page_number"],
            p["text"], p["extraction_method"], p["quality_status"],
            p["error_message"], p.get("ocr_engine"),
            p.get("ocr_language"), p.get("ocr_version"),
            conn=conn)
        if p.get("extraction_method") == "ocr":
            ocr_count += 1

    return {"pages": len(pr), "ocr_pages": ocr_count, "action": "nuevo"}


def update_collection(
    repo,
    source: Optional[Path] = None,
    use_ocr: bool = True,
    conn=None,
) -> OperationResult:
    """
    Actualizar colección: procesa nuevos/modificados con staging seguro.

    Args:
        repo: Repositorio ya inicializado
        source: Ruta de la colección (None = usa la registrada en BD/config)
        use_ocr: Si aplicar OCR a páginas pendientes (respeta --no-ocr)

    Returns:
        OperationResult con reporte de actualización por archivo
    """
    try:
        # Resolver fuente
        sp = source or repo.get_meta("collection_root", conn=conn)
        if sp is None:
            sp = get_collection_source()
        if sp is None:
            return OperationResult.error_result("No se pudo determinar la fuente de colección.", "CollectionPathError")
        sp = Path(sp)
        if not validate_collection_path(sp):
            return OperationResult.error_result(f"Fuente de colección no accesible: {sp}.", "CollectionPathError")

        repo.set_meta("collection_root", str(sp), conn=conn)

        files = scan_collection(sp)
        if not files:
            return OperationResult.error_result("No hay PDFs en la colección.")

        # Clasificar por huella de contenido
        plan = []
        hash_to_doc = {}
        # Documentos cuyo texto/estado de extracción fue eliminado (p. ej. por
        # `clean_derived_data`): deben reextraerse aunque su hash no haya cambiado.
        docs_sin_datos = _documentos_sin_datos_derivados(repo, conn=conn)

        for fi in files:
            fp = Path(fi["filepath"])
            try:
                meta = compute_file_metadata(fp)
            except Exception as e:
                logger.error(f"Error de fingerprint {fi['filename']}: {e}")
                continue

            doc = repo.get_document(fi["document_id"], conn=conn)
            if doc is None:
                origen = hash_to_doc.get(meta["content_sha256"])
                if origen is None:
                    origen_row = (conn if conn is not None else repo.conn).execute(
                        "SELECT document_id FROM documents WHERE content_sha256=? AND document_id!=?",
                        (meta["content_sha256"], fi["document_id"])).fetchone()
                    origen = origen_row[0] if origen_row else None
                if origen:
                    plan.append((fi, meta, "duplicado", origen))
                else:
                    plan.append((fi, meta, "nuevo", None))
            elif doc.get("content_sha256") == meta["content_sha256"] and doc.get("content_sha256"):
                if (doc.get("file_size") != meta["file_size"] or doc.get("modified_at") != meta["modified_at"]):
                    (conn if conn is not None else repo.conn).execute(
                        "UPDATE documents SET file_size=?, modified_at=? WHERE document_id=?",
                        (meta["file_size"], meta["modified_at"], fi["document_id"]))
                if fi["document_id"] in docs_sin_datos:
                    plan.append((fi, meta, "modificado", None))
                else:
                    plan.append((fi, meta, "sin_cambios", None))
            elif not doc.get("content_sha256") and (doc.get("page_count") or 0) > 0:
                (conn if conn is not None else repo.conn).execute(
                    "UPDATE documents SET content_sha256=?, file_size=?, modified_at=? WHERE document_id=?",
                    (meta["content_sha256"], meta["file_size"], meta["modified_at"], fi["document_id"]))
                plan.append((fi, meta, "sin_cambios", None))
            else:
                plan.append((fi, meta, "modificado", None))
            hash_to_doc[meta["content_sha256"]] = fi["document_id"]

        scanned_ids = {f["document_id"] for f in files}
        missing = [r[0] for r in (conn if conn is not None else repo.conn).execute(
            "SELECT document_id FROM documents").fetchall() if r[0] not in scanned_ids]
        for did in missing:
            repo.update_document_status(did, "not_found", conn=conn)

        todo = [p for p in plan if p[2] in ("nuevo", "modificado", "duplicado")]
        if not todo:
            return OperationResult.success_result(
                f"Sin cambios: {len([p for p in plan if p[2]=='sin_cambios'])} archivos con hash idéntico, no reextraídos.",
                {"no_encontrados": len(missing)}
            )

        # Procesar y construir reporte por archivo
        report = {}
        total_new = total_modified = total_duplicates = total_pages = total_ocr = total_errores = 0

        for fi, meta, accion, origen in todo:
            did = fi["document_id"]
            fp = Path(fi["filepath"])
            fn = fi["filename"]

            if accion == "duplicado":
                _copy_pages_from(repo, origen, fi, meta, conn=conn)
                (conn if conn is not None else repo.conn).execute(
                    "UPDATE documents SET status='duplicate' WHERE document_id=?", (fi["document_id"],))
                report[fn] = {"action": "duplicado", "source": origen}
                total_duplicates += 1
                continue

            if accion == "modificado":
                if not _handle_modificado(repo, fp, fi, meta, did, use_ocr, conn=conn):
                    report[fn] = {"action": "error", "error": "extraccion_fallida"}
                    total_errores += 1
                    continue
                # Contar páginas reprocesadas
                pages_after = repo.get_pages_by_document(did, conn=conn)
                ocr_after = sum(1 for p in pages_after if p.get("extraction_method") == "ocr")
                report[fn] = {"action": "modificado", "pages": len(pages_after), "ocr_pages": ocr_after}
                total_modified += 1
                total_pages += len(pages_after)
                total_ocr += ocr_after
                continue

            # Nuevo
            result = _handle_nuevo(repo, fi, meta, fp, use_ocr, conn=conn)
            report[fn] = result
            total_new += 1
            total_pages += result["pages"]
            total_ocr += result["ocr_pages"]

        # Resumen global
        summary = {
            "nuevos": total_new,
            "modificados": total_modified,
            "duplicados": total_duplicates,
            "total_paginas": total_pages,
            "paginas_ocr": total_ocr,
            "sin_cambios": len([p for p in plan if p[2] == "sin_cambios"]),
            "no_encontrados": len(missing),
            "errores": total_errores,
        }

        # Reconstruir índice FTS5 automáticamente tras actualizar
        fts_count = repo.rebuild_fts_index(conn=conn)
        summary["fts_index_rows"] = fts_count

        msg = (f"Actualización completada: {total_new} nuevos, {total_modified} modificados, "
               f"{total_duplicates} duplicados | {total_pages} páginas ({total_ocr} OCR) | FTS5: {fts_count} filas")
        if total_errores:
            msg += f" | {total_errores} errores (páginas previas conservadas)"

        return OperationResult.success_result(msg, {"report": report, "summary": summary})
    except Exception as e:
        logger.error(f"Error en update_collection: {e}")
        return OperationResult.error_result(f"Error actualizando colección: {e}", str(e))


class ExtractionError(Exception):
    """Error en extracción o validación de PDF."""
    pass