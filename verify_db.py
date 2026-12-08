import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "vendor" / "document_engine" / "src"))

from documental.database import Repository
from pathlib import Path

db_path = Path(__file__).parent / "dist" / "TechCyanDesktop" / "database" / "documents.db"
repo = Repository(db_path=db_path.resolve())

print("=== Documents in DB ===")
cur = repo.conn.execute("SELECT document_id, filename, relative_path, page_count FROM documents")
for row in cur.fetchall():
    print(f"  doc_id={row[0]}, filename={row[1]}, rel_path={row[2]}, page_count={row[3]}")

print("\n=== Pages in FTS ===")
cur = repo.conn.execute("SELECT COUNT(*) FROM pages_fts")
print(f"  Total pages in FTS: {cur.fetchone()[0]}")

cur = repo.conn.execute("SELECT document_id, COUNT(*) as cnt FROM pages_fts GROUP BY document_id")
for row in cur.fetchall():
    print(f"  {row[0]}: {row[1]} pages")

print("\n=== search_fts('Teorias del aprendizaje') ===")
results = repo.search_fts("Teorias del aprendizaje", limit=20)
print(f"Results: {len(results)}")
for r in results:
    print(f"  doc_id={r.get('document_id')}, filename={r.get('filename')}, matching_pages={r.get('matching_pages')}, total_pages={r.get('total_pages')}")

repo.close()
print("\nDone!")