import re
import sqlite3
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DocumentHit:
    document_id: str
    filename: str
    relative_path: str
    total_pages: int
    matching_pages: int
    pages: list = field(default_factory=list)
    snippet: str = ""


def build_fts_query(text: str) -> str:
    """Cada palabra entre comillas (AND implícito); evita errores de sintaxis FTS5."""
    terms = re.findall(r"\w+", text, flags=re.UNICODE)
    return " ".join('"' + t.replace('"', '""') + '"' for t in terms)


def search_documents(con: sqlite3.Connection, text: str, limit: int = 50):
    fts = build_fts_query(text)
    if not fts:
        return []

    rows = con.execute(
        """
        SELECT document_id,
               page_number,
               bm25(pages_fts) AS score,
               snippet(pages_fts, 0, '[', ']', '…', 12) AS snip
        FROM pages_fts
        WHERE pages_fts MATCH ?
        ORDER BY score
        LIMIT 1000
        """,
        (fts,),
    ).fetchall()

    grouped = {}  # document_id -> dict, conserva el orden de relevancia
    for document_id, page_number, score, snip in rows:
        g = grouped.setdefault(
            document_id, {"pages": [], "best_snip": snip}
        )
        g["pages"].append(int(page_number))

    hits = []
    for document_id, g in list(grouped.items())[:limit]:
        d = con.execute(
            "SELECT filename, relative_path, page_count FROM documents WHERE document_id = ?",
            (document_id,),
        ).fetchone()
        if d is None:
            continue  # página huérfana: registrar warning con el document_id
        filename, relative_path, page_count = d
        hits.append(
            DocumentHit(
                document_id=document_id,
                filename=filename or relative_path.replace("\\", "/").split("/")[-1],
                relative_path=relative_path,
                total_pages=page_count or 0,
                matching_pages=len(g["pages"]),
                pages=sorted(g["pages"]),
                snippet=g["best_snip"],
            )
        )
    return hits