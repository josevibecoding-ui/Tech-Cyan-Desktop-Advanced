import tempfile, os
from pathlib import Path
from documental.database import Repository

with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
    db_path = f.name

try:
    repo = Repository(db_path, create_if_missing=True)
    print('Tables:', repo.conn.execute('SELECT name FROM sqlite_master WHERE type="table"').fetchall())
finally:
    repo.close()
    os.unlink(db_path)