import sqlite3
from unittest.mock import patch
import tempfile
from pathlib import Path
import sys
import uuid

sys.path.insert(0, 'vendor/document_engine/src')
sys.path.insert(0, 'scripts/tests')

original_sqlite3_connect = sqlite3.connect

def mock_connect(*args, **kwargs):
    print(f'mock_connect called with args={args}, kwargs={kwargs}')
    # Check for backup verification: URI format with mode=ro and backup in path
    arg0 = str(args[0]) if args else ""
    # Only mock the POST-COMMIT verification (which uses .bak_cleanup_ prefix)
    # The pre-transaction verification uses .bak_<timestamp> without "cleanup"
    is_backup_verification = (
        ("mode=ro" in str(args) and "backup" in str(args[0])) or
        ("backup" in arg0 and "mode=ro" in arg0) or
        ("backup" in arg0 and "mode=ro" in arg0) or
        ("bak_cleanup_" in arg0 and "mode=ro" in arg0)
    ) if (arg0 := str(args[0]) if args else "") else False
    
    if is_backup_verification:
        print('  -> Mocking backup verification connection (POST-COMMIT)')
        # Create a mock connection object
        class MockConnection:
            def __init__(self, real_conn):
                self.real_conn = real_conn
            
            def execute(self, sql, *a, **kw):
                print(f'  execute: {sql[:50]}...')
                if "integrity_check" in sql:
                    print('  -> MOCK: returning fail for integrity_check')
                    # Return a mock cursor with fetchone
                    class MockCursor:
                        def __init__(self):
                            self.results = [("fail", )]
                            self.index = 0
                        
                        def fetchone(self):
                            if self.index < len(self.results):
                                result = self.results[self.index]
                                self.index += 1
                                return result
                            return None
                    
                    return MockCursor()
                
                return MockCursor()
            
            def cursor(self):
                return self.real_conn.cursor()
            
            def commit(self):
                return self.real_conn.commit()
            
            def close(self):
                return self.real_conn.close()
        
        real_conn = original_sqlite3_connect(*args, **kwargs)
        return MockConnection(real_conn)
    return original_sqlite3_connect(*args, **kwargs)

with patch('sqlite3.connect', side_effect=mock_connect):
    from documental.document_engine_adapter import DocumentEngineAdapter
    import tempfile
    from pathlib import Path
    
    import uuid
    db_path = Path(tempfile.gettempdir()) / f'test_mock_{uuid.uuid4().hex[:8]}.db'
    adapter = DocumentEngineAdapter(db_path=str(db_path), create_if_missing=True)
    
    # Setup
    repo = adapter.repo
    with repo.unit_of_work() as conn:
        conn.execute('''
            INSERT INTO documents (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, status)
            VALUES ('doc1', 'test.pdf', 'test.pdf', 'abc123', 100, '2024-01-01', 1, 'indexed')
        ''')
        conn.execute('''
            INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status)
            VALUES ('doc1-p1', 'doc1', 1, 'texto a limpiar', 'digital', 'ok')
        ''')
    
    result = adapter.clean_derived_data()
    print(f'Result: success={result.success}, message={result.message}')
    print(f'Errors: {result.data.get("errors", []) if result.data else []}')