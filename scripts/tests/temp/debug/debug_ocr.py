import sys
import os
import tempfile
import threading
from pathlib import Path

repo_root = Path('C:/workspace/Tech-Cyan-Desktop-Advanced')
engine_src = repo_root / 'vendor' / 'document_engine' / 'src'
for p in (engine_src, repo_root / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from documental.document_engine_adapter import DocumentEngineAdapter
from documental.database import Repository


class DeterministicEvent:
    def __init__(self):
        self._event = threading.Event()
        self._signaled = False
    def set(self):
        self._signaled = True
        self._event.set()
    def is_set(self):
        return self._signaled

with tempfile.TemporaryDirectory() as tmpdir:
    pdf_path = Path(tmpdir) / 'test.pdf'
    pdf_path.write_bytes(b'%PDF-1.4 mock')
    
    db_path = Path(tempfile.gettempdir()) / f'debug_{os.getpid()}.db'
    adapter = DocumentEngineAdapter(db_path=str(db_path), create_if_missing=True, collection_root=Path(tmpdir))
    
    repo = adapter.repo
    with repo.unit_of_work() as conn:
        conn.execute("""
            INSERT INTO documents (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, status)
            VALUES ('doc1', 'test.pdf', 'test.pdf', 'abc123', 100, '2024-01-01', 1, 'indexed')
        """)
        conn.execute("""
            INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status)
            VALUES ('doc1-p1', 'doc1', 1, NULL, NULL, 'ocr_required')
        """)
    
    cancel_event = DeterministicEvent()
    
    import documental.ocr as ocrmod
    original_ocr = ocrmod.ocr_pdf_page
    call_count = [0]
    def mock_ocr_pdf_page(*args, **kwargs):
        call_count[0] += 1
        print(f'OCR called #{call_count[0]}, cancel_event.is_set()={cancel_event.is_set()}')
        if call_count[0] == 1:
            cancel_event.set()
        return {'text': 'ocr text', 'error': None, 'ocr_engine': 'tesseract', 'ocr_language': 'spa', 'ocr_version': '5.3'}
    
    ocrmod.ocr_pdf_page = mock_ocr_pdf_page
    
    try:
        adapter.set_cancel_event(cancel_event)
        print(f'Before process_pending_ocr, cancel_event.is_set()={cancel_event.is_set()}')
        result = adapter.process_pending_ocr(limit=10)
        print(f'Result: success={result.success}, error={result.error}, message={result.message}')
    finally:
        ocrmod.ocr_pdf_page = original_ocr
        adapter.repo.close()
        if db_path.exists():
            db_path.unlink()