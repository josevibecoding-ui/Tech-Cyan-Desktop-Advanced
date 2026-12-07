import sys
sys.path.insert(0, 'src')
sys.path.insert(0, 'vendor/document_engine/src')
import tempfile
from pathlib import Path
from datetime import datetime
import sqlite3
from tech_cyan.history_service import HistoryService
from tech_cyan.settings_service import SettingsService
from documental.database import Repository

with tempfile.TemporaryDirectory() as tmpdir:
    db_path = Path(tmpdir) / 'test.db'
    repo = Repository(db_path=str(db_path), create_if_missing=True)
    settings = SettingsService(repo)
    history = HistoryService(settings)
    
    today = datetime.now().strftime('%Y-%m-%d')
    print('Today:', today)
    
    history.add_search_history('q1', None, 1, 'mock')
    history.add_search_history('q2', None, 2, 'mock')
    
    # Check what's in the database directly
    import sqlite3
    conn = sqlite3.connect(str(Path(tmpdir) / 'test.db'))
    cursor = conn.execute('SELECT search_id, query, created_at FROM search_history')
    rows = cursor.fetchall()
    for row in rows:
        print(f'  ID: {row[0]}, Query: {row[1]}, Created: {row[2]}')
    conn.close()
    
    results = history.get_searches_by_date_range('2026-12-06', '2026-12-06', limit=10)
    print('Results:', len(results))
    for r in results:
        print(f'  Query: {r["query"]}, Created: {r["created_at"]}')
