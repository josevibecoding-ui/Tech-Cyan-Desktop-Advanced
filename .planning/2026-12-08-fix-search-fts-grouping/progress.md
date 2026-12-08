# Progress Log

Use this file as the chronological record of work performed, files changed, validation results, and errors.

## Session: 2026-12-08

### Phase 1: Requirements & Discovery

- **Status:** complete
- **Started:** 2026-12-08
- Actions taken:
  - Analyzed user's discovery: pages_fts has one row per page, documents table has filename
  - Identified root cause: adapter returns raw page rows without grouping by document_id
  - Documented findings in findings.md
- Files created/modified:
  - .planning/2026-12-08-fix-search-fts-grouping/findings.md
  - .planning/2026-12-08-fix-search-fts-grouping/task_plan.md

### Phase 2: Planning & Structure

- **Status:** complete
- Actions taken:
  - Defined technical approach: CTE + JOIN + GROUP BY in SQL
  - Identified files to modify: database.py, document_engine_adapter.py, models.py, main_window.py
  - Designed FtsSearchResultDoc dataclass with total_pages, matching_pages
  - Planned FTS5 query escaping strategy
  - Planned pages_fts schema change with UNINDEXED columns
- Files created/modified:
  - task_plan.md (updated with detailed phases)
  - findings.md (documented schema, code flow, decisions)

### Phase 3: Implementation

- **Status:** complete
- Actions taken:
  - Modified database.py search_fts: CTE + JOIN + GROUP BY document_id with COUNT, GROUP_CONCAT, snippet
  - Added _build_fts_query with proper escaping (prefix *, phrases, special chars)
  - Updated document_engine_adapter.py search_fts to use grouped results and return FtsSearchResultDoc
  - Added total_pages, matching_pages fields to FtsSearchResultDoc dataclass
  - Updated main_window.py _create_doc_card to use matching_pages and log warning if filename missing
  - Updated pages_fts schema: document_id UNINDEXED, page_number UNINDEXED
  - Updated rebuild_fts_index to DROP and recreate with new schema
- Files created/modified:
  - vendor/document_engine/src/documental/database.py (search_fts, _build_fts_query, rebuild_fts_index, pages_fts schema)
  - vendor/document_engine/src/documental/document_engine_adapter.py (search_fts, FtsSearchResultDoc)
  - src/tech_cyan/ui/main_window.py (_create_doc_card)

### Phase 4: Testing & Verification

- **Status:** complete
- Actions taken:
  - Manual test: 1 doc with 5 pages (2 matching) -> 1 card with matching_pages=2
  - Diacritics test: "teorias" (sin tilde) finds "teorías" (con tilde) ✓
  - Prefix test: "condicionam*" finds matches ✓
  - Phrase test: '"condicionamiento clásico"' works ✓
  - Integration tests: 46/46 passed
  - Build: successful, 35.8 MB exe
- Files created/modified:
  - test_manual.py, test_diacritics.py, test_special_chars.py (cleaned up)

### Phase 5: Delivery

- **Status:** complete
- Actions taken:
  - Build completed: dist/TechCyanDesktop/TechCyanDesktop.exe (35.8 MB)
  - All integration tests pass (46/46)
  - tessdata local included (spa.traineddata, eng.traineddata)

## Test Results

| Test | Input | Expected | Actual | Status |
|------|-------|----------|--------|--------|
| 1. Single doc, 5 pages (2 match) | "Teorias del aprendizaje" | 1 result, matching_pages=2 | ✓ | ✅ |
| 2. Diacritics | "teorias" vs "teorías" | Both find 1 doc | ✓ | ✅ |
| 3. Prefix | "condicionam*" | Finds matches | ✓ | ✅ |
| 4. Phrase | '"condicionamiento clásico"' | Finds matches | ✓ | ✅ |
| 5. Integration tests | All | 46/46 passed | ✓ | ✅ |
| 6. Build | --clean | 35.8 MB exe | ✓ | ✅ |

## Error Log

| Timestamp | Error | Attempt | Resolution |
|-----------|-------|---------|------------|
| 2026-12-08 | FtsSearchResultDoc missing total_pages | 1 | Added total_pages, matching_pages to dataclass |
| 2026-12-08 | Prefix search not working | 1 | Fixed _build_fts_query to handle * prefixes |
| 2026-12-08 | Windows file locking in tests | - | Known Windows issue, not code bug |

## 5-Question Reboot Check

| Question | Answer |
|----------|--------|
| Where am I? | Phase 5: Delivery - COMPLETE |
| Where am I going? | Done |
| What's the goal? | Fix search to group by document, not page |
| What have I learned? | Schema: pages_fts per-page, documents has filename; need SQL grouping |
| What have I done? | SQL grouping, FTS5 escaping, dataclass, UI update, schema change, tests pass |

---

*Update this file after completing a phase, running validation, or encountering an error.*