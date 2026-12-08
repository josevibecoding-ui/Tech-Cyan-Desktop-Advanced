#!/usr/bin/env python3
"""
Test automatizado para verificar que search_fts agrupa correctamente por documento.
"""
import tempfile
import os
import sys
from datetime import datetime
from pathlib import Path

# Añadir vendor al path
VENDOR_PATH = Path(__file__).parent.parent.parent / "vendor" / "document_engine" / "src"
if str(VENDOR_PATH) not in sys.path:
    sys.path.insert(0, str(VENDOR_PATH))

from documental.document_engine_adapter import DocumentEngineAdapter
from documental.database import Repository


def test_search_fts_groups_by_document():
    """Test: 1 documento con 3 páginas coincidentes debe producir 1 tarjeta con nombre y '3 páginas coincidentes'."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        repo = Repository(db_path=db_path, create_if_missing=True)
        
        # Insertar documento de prueba
        doc_id = "doc-test-1"
        repo.insert_document(
            document_id=doc_id,
            relative_path="carpeta/test.pdf",
            filename="Teorias del aprendizaje.pdf",
            content_sha256="abc123",
            file_size=1000,
            modified_at=datetime.now().isoformat(),
            page_count=5
        )
        
        # Insertar 3 páginas con texto que coincida
        repo.insert_page("p1", doc_id, 1, "Teorias del aprendizaje contenido página 1", "text", "clean", None)
        repo.insert_page("p2", doc_id, 2, "Teorias del aprendizaje contenido página 2", "text", "clean", None)
        repo.insert_page("p3", doc_id, 3, "Otro texto sin coincidencia", "text", "clean", None)
        
        # Rebuild FTS
        repo.rebuild_fts_index()
        repo.close()
        
        # Probar adapter
        adapter = DocumentEngineAdapter(db_path=db_path)
        result = adapter.search_fts("Teorias del aprendizaje", limit=20)
        
        # Verificaciones
        assert result.success, f"Búsqueda falló: {result.message}"
        assert result.data is not None, "No hay datos en resultado"
        assert "documents" in result.data, "Falta clave 'documents'"
        
        docs = result.data["documents"]
        assert len(docs) == 1, f"Se esperaba 1 documento agrupado, got {len(docs)}"
        
        doc = docs[0]
        assert doc["document_id"] == doc_id, "document_id incorrecto"
        assert doc["filename"] == "Teorias del aprendizaje.pdf", f"filename incorrecto: {doc['filename']}"
        assert doc["relative_path"] == "carpeta/test.pdf", f"relative_path incorrecto: {doc['relative_path']}"
        assert doc["matching_pages"] == 2, f"matching_pages debe ser 2 (páginas coincidentes), got {doc['matching_pages']}"
        assert len(doc["pages"]) == 2, f"lista pages debe tener 2 elementos, got {len(doc['pages'])}"
        assert doc["snippet"], "snippet vacío"
        
        adapter.close()
        print("✅ TEST PASÓ: 1 documento con 3 páginas (2 coincidentes) -> 1 tarjeta con nombre y '2 páginas coincidentes'")


def test_search_fts_multiple_documents():
    """Test: 3 documentos con coincidencias debe producir 3 tarjetas."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        repo = Repository(db_path=db_path, create_if_missing=True)
        
        # Doc 1
        repo.insert_document("doc1", "a.pdf", "a.pdf", "h1", 100, datetime.now().isoformat(), 2)
        repo.insert_page("p1", "doc1", 1, "aprendizaje texto", "text", "clean", None)
        repo.insert_page("p2", "doc1", 2, "otro texto", "text", "clean", None)
        
        # Doc 2
        repo.insert_document("doc2", "b.pdf", "b.pdf", "h2", 200, datetime.now().isoformat(), 2)
        repo.insert_page("p3", "doc2", 1, "aprendizaje más texto", "text", "clean", None)
        repo.insert_page("p4", "doc2", 2, "sin coincidencia", "text", "clean", None)
        
        # Doc 3
        repo.insert_document("doc3", "c.pdf", "c.pdf", "h3", 300, datetime.now().isoformat(), 1)
        repo.insert_page("p5", "doc3", 1, "aprendizaje final", "text", "clean", None)
        
        repo.rebuild_fts_index()
        repo.close()
        
        adapter = DocumentEngineAdapter(db_path=db_path)
        result = adapter.search_fts("aprendizaje", limit=20)
        
        assert result.success
        docs = result.data["documents"]
        assert len(docs) == 3, f"Se esperaban 3 docs, got {len(docs)}"
        
        # Verificar matching_pages
        counts = {d["document_id"]: d["matching_pages"] for d in docs}
        assert counts["doc1"] == 1
        assert counts["doc2"] == 1
        assert counts["doc3"] == 1
        
        adapter.close()
        print("✅ TEST PASÓ: 3 documentos -> 3 tarjetas con conteos correctos")


def test_search_fts_diacritics():
    """Test: búsqueda sin tilde encuentra documento con tilde (diacríticos)."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        repo = Repository(db_path=db_path, create_if_missing=True)
        
        repo.insert_document("doc1", "teorías.pdf", "teorías.pdf", "h1", 100, datetime.now().isoformat(), 1)
        repo.insert_page("p1", "doc1", 1, "teorías del aprendizaje", "text", "clean", None)
        
        repo.rebuild_fts_index()
        repo.close()
        
        adapter = DocumentEngineAdapter(db_path=db_path)
        
        # Buscar sin tilde
        result1 = adapter.search_fts("teorias del aprendizaje", limit=20)
        # Buscar con tilde
        result2 = adapter.search_fts("teorías del aprendizaje", limit=20)
        
        assert result1.success and result2.success
        docs1 = result1.data["documents"]
        docs2 = result2.data["documents"]
        assert len(docs1) == 1 and len(docs2) == 1
        assert docs1[0]["document_id"] == docs2[0]["document_id"]
        
        adapter.close()
        print("✅ TEST PASÓ: Diacríticos - 'teorias' encuentra 'teorías'")


def test_search_fts_no_results():
    """Test: búsqueda sin resultados devuelve lista vacía."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        repo = Repository(db_path=db_path, create_if_missing=True)
        
        repo.insert_document("doc1", "a.pdf", "a.pdf", "h1", 100, datetime.now().isoformat(), 1)
        repo.insert_page("p1", "doc1", 1, "texto sin coincidencia", "text", "clean", None)
        
        repo.rebuild_fts_index()
        repo.close()
        
        adapter = DocumentEngineAdapter(db_path=db_path)
        result = adapter.search_fts("noexiste123", limit=20)
        
        assert result.success
        docs = result.data["documents"]
        assert len(docs) == 0, f"Se esperaba 0 docs, got {len(docs)}"
        
        adapter.close()
        print("✅ TEST PASÓ: Sin resultados -> lista vacía")


def test_search_fts_special_chars():
    """Test: caracteres especiales en query."""
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        repo = Repository(db_path=db_path, create_if_missing=True)
        
        repo.insert_document("doc1", "a.pdf", "a.pdf", "h1", 100, datetime.now().isoformat(), 1)
        repo.insert_page("p1", "doc1", 1, "condicionamiento clásico", "text", "clean", None)
        
        repo.rebuild_fts_index()
        repo.close()
        
        adapter = DocumentEngineAdapter(db_path=db_path)
        
        # Prefijo
        result = adapter.search_fts("condicionam*", limit=20)
        assert result.success
        assert len(result.data["documents"]) == 1
        
        adapter.close()
        print("✅ TEST PASÓ: Prefijo 'condicionam*' funciona")


if __name__ == "__main__":
    print("=" * 60)
    print("TESTS AUTOMATIZADOS DE search_fts AGRUPADO")
    print("=" * 60)
    
    test_search_fts_groups_by_document()
    test_search_fts_multiple_documents()
    test_search_fts_diacritics()
    test_search_fts_no_results()
    test_search_fts_special_chars()
    
    print("\n" + "=" * 60)
    print("✅ TODOS LOS TESTS PASARON")
    print("=" * 60)