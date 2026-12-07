import sys
import os
import tempfile

sys.path.insert(0, 'src')
sys.path.insert(0, 'vendor/document_engine/src')

# Test database creation with new tables
with tempfile.TemporaryDirectory() as tmpdir:
    db_path = os.path.join(tmpdir, 'test.db')
    from documental.database import Repository
    repo = Repository(db_path=db_path, create_if_missing=True)
    
    # Check tables exist
    import sqlite3
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cur.fetchall()]
    conn.close()
    
    expected = ['conversation_sessions', 'conversation_messages', 'search_history', 'operation_history']
    for t in expected:
        if t in tables:
            print(f'OK: Tabla {t} creada')
        else:
            print(f'FALLO: Tabla {t} NO creada')
    
    # Test indices
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='index'")
    indices = [row[0] for row in cur.fetchall()]
    conn.close()
    
    expected_idx = ['idx_conv_sess_updated', 'idx_conv_msgs_session', 'idx_search_created', 'idx_ops_finished', 'idx_ops_type']
    for idx in expected_idx:
        if idx in indices:
            print(f'OK: Indice {idx} creado')
        else:
            print(f'FALLO: Indice {idx} NO creado')
    
    print('\nMigracion BD verificada!')