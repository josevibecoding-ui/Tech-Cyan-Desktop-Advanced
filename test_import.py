#!/usr/bin/env python
import os
import sys

# Temporarily add __init__.py to enable imports
init_path = 'vendor/document_engine/src/documental/__init__.py'

# Create minimal __init__.py
with open(init_path, 'w') as f:
    f.write('#')

# Add to path
sys.path.insert(0, 'vendor/document_engine/src')

try:
    from database import Repository
    print('SUCCESS: Repository imported')
    repo = Repository(db_path=':memory:', create_if_missing=True)
    with repo.unit_of_work() as uow:
        repo.insert_document('test-doc', '/tmp/test.pdf', 'test.pdf', 
                           'sha256test', 100, '2024-01-01', 1, conn=uow)
    print('SUCCESS: unit_of_work test passed')
    
    # Test rebuild_fts_index
    import sqlite3
    conn = sqlite3.connect(':memory:')
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('''CREATE TABLE pages (
        page_id TEXT PRIMARY KEY, document_id TEXT NOT NULL, 
        page_number INTEGER NOT NULL, text TEXT, extraction_method TEXT, 
        quality_status TEXT)''')
    conn.execute("INSERT INTO pages VALUES ('p1', 'doc1', 1, 'Test text for FTS', 'extract', 'ok')")
    conn.execute("CREATE VIRTUAL TABLE pages_fts USING fts5(text, document_id, page_number, tokenize='unicode61 remove_diacritics 2')")
    conn.execute("INSERT INTO pages_fts(text, document_id, page_number) VALUES ('test text', 'doc1', 1)")
    conn.commit()
    
    with repo.unit_of_work() as conn2:
        count = repo.rebuild_fts_index(conn=conn2)
    print(f'SUCCESS: rebuild_fts_index returned {count}')
    
except Exception as e:
    print(f'ERROR: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()
finally:
    # Remove the __init__.py
    if os.path.exists(init_path):
        os.remove(init_path)
    print('__init__.py removed')