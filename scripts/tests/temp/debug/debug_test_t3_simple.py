import sqlite3
from unittest.mock import patch
import tempfile
from pathlib import Path
import sys
import glob
from pathlib import Path
import time

sys.path.insert(0, 'vendor/document_engine/src')
sys.path.insert(0, 'scripts/tests')

from scripts.tests.test_ra01_ra02_deterministic import make_temp_db, cleanup_adapter
from documental.document_engine_adapter import DocumentEngineAdapter

# First, create the adapter to get the unique db_path
adapter, db_path = make_temp_db()
repo = adapter.repo
db_path_str = str(db_path)

# Clean up the database file that was just created
try:
    cleanup_adapter(adapter, db_path)
except:
    pass

# Also clean up any backup files
for f in list(Path(tempfile.gettempdir()).glob('test_ra_*.bak_*')):
    try:
        f.unlink()
    except:
        pass

# NOW delete the database file if it exists (wait a bit for Windows file locking)
time.sleep(0.2)
try:
    if db_path.exists():
        db_path.unlink()
except:
    pass

# Wait a bit more for Windows file locking
time.sleep(0.1)

# NOW recreate the adapter with the same path (will create new empty DB)
adapter = DocumentEngineAdapter(db_path=str(db_path), create_if_missing=True)
repo = adapter.repo

with repo.unit_of_work() as conn:
    conn.execute('''
        INSERT INTO documents (document_id, relative_path, filename, content_sha256, file_size, modified_at, page_count, status)
        VALUES ('doc1', 'test.pdf', 'test.pdf', 'abc123', 100, '2024-01-01', 1, 'indexed')
    ''')
    conn.execute(''')
        INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, quality_status)
        VALUES ('doc1-p1', 'doc1', 1, 'texto a limpiar', 'digital', 'ok')
    ''')

original_connect = sqlite3.connect

def mock_connect(*args, **kwargs):
    print(f'mock_connect called with args={args}')
    arg0 = str(args[0]) if args else ""
    # Mock BOTH post-commit backup verification AND restore verification
    is_backup_verification = (
        ("bak_cleanup_" in str(args[0]) and "mode=ro" in str(args)) or
        (str(db_path) in str(args[0]) and "mode=ro" in str(args))
    )
    
    if is_backup_verification:
        print(f'  -> MOCK triggered for: {args[0]}')
        # Use the ORIGINAL connect to avoid recursion
        conn = original_connect(*args, **kwargs)
        original_execute = conn.execute
        def mock_execute(sql, *a, **kw):
            if "integrity_check" in sql:
                print('  -> MOCK: returning fail for integrity_check')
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
                    
                    def execute(self, sql, *a, **kw):
                        return self
                    
                    def fetchone(self):
                        if self.index < len(self.results):
                            result = self.results[self.index]
                            self.index += 1
                            return result
                        return None
                
                return MockCursor()
            
            return original_connect(*args, **kwargs).execute(sql, *a, **kw)
        conn.execute = mock_execute
        return conn
    return original_connect(*args, **kwargs)

original_connect = sqlite3.connect

with patch('sqlite3.connect', side_effect=mock_connect):
    adapter = DocumentEngineAdapter(db_path=str(db_path), create_if_missing=True)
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
    
    backup_files = glob.glob(str(db_path) + '.bak_cleanup_*')
    print(f'Backup files: {backup_files}')