#!/usr/bin/env python3
"""Regresión del ciclo «Limpiar datos derivados» → recuperación del índice.

Contexto: tras «Limpiar datos derivados» el motor conserva el hash de cada
documento, pero borra el texto y el estado de extracción de sus páginas. El
ciclo de actualización debe ser capaz de recuperar ese estado (CASO CRÍTICO 3:
FTS5 consistente) y nunca debe perder páginas previas si la extracción falla
(CASO CRÍTICO 2: extracción fallida conserva páginas previas).

- DocumentEngineAdapter real (sin mocks del motor)
- SQLite temporal (tmp_path) y PDF sintéticos
- Sin colección real, credenciales, red ni GUI
"""

import os
import sqlite3
import sys
from pathlib import Path

import pytest

# Configurar paths (mismo criterio que el resto de tests de integración)
repo_root = Path(__file__).resolve().parents[2]
for p in (repo_root, repo_root / "vendor" / "document_engine" / "src", repo_root / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

os.environ.pop("TCDA_AI_API_KEY", None)
os.environ.pop("TCDA_AI_PROVIDER", None)
os.environ.pop("TCDA_AI_BASE_URL", None)
os.environ.pop("TCDA_AI_MODEL", None)
os.environ.pop("TCDA_COLLECTION_SOURCE", None)
os.environ.pop("TCDA_DATABASE_PATH", None)
os.environ.pop("TCDA_WORKSPACE_ROOT", None)


def _pdf_sintetico(path: Path, marcador: str = "ORIGINAL", paginas: int = 2) -> Path:
    """Crea un PDF sintético con texto digital extraíble."""
    import pymupdf

    doc = pymupdf.open()
    for i in range(paginas):
        page = doc.new_page()
        page.insert_text((72, 100), f"{marcador} pagina {i + 1} texto de prueba")
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture
def coleccion(tmp_path):
    """Colección sintética con un único PDF de 2 páginas."""
    coll_dir = tmp_path / "coleccion"
    coll_dir.mkdir()
    _pdf_sintetico(coll_dir / "doc.pdf")
    return coll_dir


@pytest.fixture
def adapter(tmp_path):
    """DocumentEngineAdapter real sobre BD temporal."""
    import documental.settings_service as ss_module

    ss_module._settings_service = None

    from documental.document_engine_adapter import DocumentEngineAdapter

    adapter = DocumentEngineAdapter(
        db_path=tmp_path / "documents.db", create_if_missing=True
    )
    yield adapter
    adapter.close()


def _conteo(db_path: Path, sql: str):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return conn.execute(sql).fetchone()[0]
    finally:
        conn.close()


@pytest.mark.isolated
def test_limpiar_derivados_luego_actualizar_restablece_indice(adapter, coleccion, tmp_path):
    """Tras limpiar, «Actualizar Colección» reextrae y reconstruye el índice FTS5.

    CASO CRÍTICO 3 (FTS5 consistente): el índice vuelve a tener una fila por
    página con texto y la búsqueda encuentra contenido.
    """
    db_path = tmp_path / "documents.db"

    r = adapter.update_collection(source=coleccion, use_ocr=False)
    assert r.success, r.message
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages_fts") == 2

    r = adapter.clean_derived_data()
    assert r.success, r.message
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages_fts") == 0
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL") == 0

    r = adapter.update_collection(source=coleccion, use_ocr=False)
    assert r.success, r.message
    assert "modificados" in r.message, r.message
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL") == 2
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages_fts") == 2

    r = adapter.search_documents("pagina")
    assert r.success, r.message
    assert r.data, "la búsqueda debe recuperar documentos tras reconstruir el índice"


@pytest.mark.isolated
def test_paginas_sin_estado_tras_limpiar_quedan_pendientes_ocr(adapter, coleccion):
    """Tras limpiar, las páginas sin estado de extracción quedan pendientes de OCR.

    Sin esto, «Procesar OCR Pendiente» y «Reindexar Colección» no tienen trabajo
    que hacer y el índice no se puede recuperar por esa vía.
    """
    adapter.update_collection(source=coleccion, use_ocr=False)
    adapter.clean_derived_data()

    pendientes = adapter.repo.get_pending_ocr_pages()
    assert len(pendientes) == 2, pendientes


@pytest.mark.isolated
def test_extraccion_fallida_conserva_paginas_previas(adapter, coleccion, tmp_path):
    """CASO CRÍTICO 2: si el PDF deja de ser legible, las páginas previas se conservan.

    Antes de la corrección, la ruta «modificado» insertaba páginas de staging y
    luego borraba TODAS las páginas del documento (incluidas las recién
    insertadas), dejando el documento sin páginas y con su hash desactualizado.
    """
    db_path = tmp_path / "documents.db"
    adapter.update_collection(source=coleccion, use_ocr=False)
    hash_antes = _conteo(db_path, "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL")
    assert hash_antes == 2

    (coleccion / "doc.pdf").write_bytes(b"esto no es un PDF valido")

    r = adapter.update_collection(source=coleccion, use_ocr=False)
    assert r.success, r.message
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages") == 2, "las páginas previos deben conservarse"
    assert _conteo(db_path, "SELECT COUNT(*) FROM pages WHERE text IS NOT NULL") == 2
    assert r.data["summary"]["errores"] == 1, r.data


@pytest.mark.isolated
def test_pagina_en_blanco_marcada_failed_no_es_pendiente_ocr(adapter, coleccion, tmp_path):
    """Una página en blanco marcada como 'failed' no es candidata a OCR.

    Evita un bucle infinito de OCR sobre páginas en blanco y no provoca
    reextracción del documento (que sí tiene datos derivados válidos).
    """
    db_path = tmp_path / "documents.db"
    adapter.update_collection(source=coleccion, use_ocr=False)

    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE pages SET quality_status='failed', extraction_method='ocr', "
        "error_message='pagina_en_blanco' WHERE page_number=1"
    )
    conn.commit()
    conn.close()

    pendientes = adapter.repo.get_pending_ocr_pages()
    assert len(pendientes) == 0, pendientes

    r = adapter.update_collection(source=coleccion, use_ocr=False)
    assert r.success, r.message
    assert "Sin cambios" in r.message, r.message

    estados = dict(
        sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        .execute("SELECT page_number, quality_status FROM pages")
        .fetchall()
    )
    assert estados[1] == "failed", "la página en blanco conserva su estado"
