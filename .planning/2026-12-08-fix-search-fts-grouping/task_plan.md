# Task Plan: Fix search_fts grouping - one card per document instead of one per page

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

Fix the "Buscar documentos" search to return one card per document (grouped by document_id) with the document's real filename, total matching pages count, and snippet - instead of one card per page showing "Sin nombre" and "0 páginas".

## Next Step

Done - all phases complete.

## Current Phase

Phase 5

## Phases

### Phase 1: Requirements & Discovery

- [x] Understand user intent: fix search to group by document, not page
- [x] Identify constraints: pages_fts has one row per page, documents table has filename
- [x] Document findings in findings.md
- **Status:** complete

### Phase 2: Planning & Structure

- [x] Define technical approach: SQL with CTE + JOIN + GROUP BY
- [x] Identify exact files to modify: database.py (search_fts), document_engine_adapter.py (search_fts), models.py (dataclass)
- [x] Design dataclass: document_id, filename, relative_path, total_pages, matching_pages, pages(list), snippet
- [x] Plan FTS5 query escaping (double quotes, escape internal quotes)
- [x] Plan pages_fts schema change: document_id UNINDEXED, page_number UNINDEXED
- [x] Document decisions with rationale
- **Status:** complete

### Phase 3: Implementation

- [x] Modify database.py search_fts: CTE + JOIN + GROUP BY d.document_id
- [x] Add FTS5 query escaping (wrap terms in double quotes, escape internal quotes)
- [x] Modify document_engine_adapter.py search_fts to use new query and return dataclass
- [x] Add dataclass FtsSearchResultDoc to models.py (in adapter)
- [x] Update search card in main_window.py to use new fields: filename, matching_pages
- [x] Remove fallback "Sin nombre" / "0 páginas" - log warning if filename missing
- [x] Modify pages_fts schema: document_id UNINDEXED, page_number UNINDEXED
- [x] Update rebuild_fts_index to recreate with new schema
- **Status:** complete

### Phase 4: Testing & Verification

- [x] Test 1: 1 document with 5 pages, query matches all -> 1 result with matching_pages=2 (verified)
- [x] Test 2: Diacritics "teorias" vs "teorías" -> both find 1 doc (verified)
- [x] Test 3: Prefix "condicionam*" -> finds matches (verified)
- [x] Test 3: Phrase '"condicionamiento clásico"' -> finds matches (verified)
- [x] Test 4: Real search "Teorias del aprendizaje" -> 1 card with 2 matching pages (verified)
- [x] Test 5: Integration tests -> 46/46 passed
- [x] Test 6: Build exe -> 35.8 MB successful
- **Status:** complete

### Phase 5: Delivery

- [x] Review all output files
- [x] Ensure deliverables are complete
- [x] Deliver to user
- **Status:** complete

## Key Questions

1. What is the exact current schema of pages_fts? **Verified: text, document_id, page_number with tokenize='unicode61 remove_diacritics 2'**
2. Does the current search_fts in database.py use raw SQL or the query.py helpers? **Uses raw SQL with JOIN to documents**
3. How does the mock provider interact with search_fts vs search_documents? **search_documents uses run_query, search_fts is separate FTS-only path**

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Use CTE + JOIN + GROUP BY in SQL | Single query does grouping at DB level, more efficient |
| Dataclass FtsSearchResultDoc | Type safety, clear contract between adapter and UI; fields: document_id, filename, relative_path, total_pages, matching_pages, pages(list), snippet |
| UNINDEXED for document_id, page_number | These are filters, not searchable text; reduces FTS5 index size |
| Escape FTS5 query terms | Prevents syntax errors on special chars like parentheses, colons, asterisks |
| Log warning if filename missing | No silent fallback - makes data issues visible |

## Errors Encountered

| Error | Attempt | Resolution |
|-------|---------|------------|
| FtsSearchResultDoc missing total_pages | 1 | Added total_pages, matching_pages to dataclass |
| Prefix search not working | 1 | Fixed _build_fts_query to handle * prefixes |
| Windows file locking in tests | - | Known Windows issue, not code bug |

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.