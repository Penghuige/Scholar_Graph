---
phase: 03-citation-comparison
plan: "01"
subsystem: api
tags: [bibtex, apa, mla, citation, fastapi, backend]

# Dependency graph
requires:
  - phase: 02-search-history
    provides: PaperDetail schema, PaperGraphService, API route patterns
provides:
  - CitationFormatter service with BibTeX/APA/MLA formatting
  - /api/papers/{paper_id}/cite endpoint (GET, format query param)
affects: [03-02, 03-03, 03-04]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Service class with pure formatting methods accepting PaperDetail schema
    - FastAPI route using Query regex validation

key-files:
  created:
    - backend/app/services/citation_formatter.py
  modified:
    - backend/app/api/routes.py

key-decisions:
  - "Used `get_paper_detail` (already cached) instead of adding `resolve_paper_internal` public method to PaperGraphService — simpler and sufficient"
  - "BibTeX key falls back to `lastname_year` when openAlexId is absent"
  - "Missing venue uses 'Preprint' in BibTeX, omitted in APA/MLA"
  - "Special LaTeX characters (&, %, $, #, _, etc.) escaped in BibTeX titles"

patterns-established:
  - "Formatter service: one class, pure transformation methods, no side effects"

requirements-completed: []

# Metrics
duration: 2 min
completed: 2026-04-21T11:36:15Z
---

# Phase 03 Plan 01: Citation Export Backend Summary

**CitationFormatter service with BibTeX/APA/MLA formatting and /api/papers/{paper_id}/cite GET endpoint**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-21T11:34:36Z
- **Completed:** 2026-04-21T11:36:15Z
- **Tasks:** 2
- **Files modified:** 2 (1 created, 1 modified)

## Accomplishments
- `CitationFormatter` class with `format_bibtex`, `format_apa`, `format_mla` — all three produce correct output for papers with and without optional fields (doi, venue)
- `/api/papers/{paper_id}/cite` route registered with `format` query param (`bibtex`|`apa`|`mla`, default `bibtex`), 404 on missing paper, 400 on invalid format
- Graceful handling of missing optional fields: venue=None uses "Preprint" for BibTeX, omitted for APA/MLA; doi=None omits DOI link
- LaTeX special characters (`&`, `%`, `$`, `#`, `_`, `{`, `}`, `~`, `^`) properly escaped in BibTeX titles
- Author names formatted per style: APA uses initials, MLA uses full first name for first author then "First Last" for subsequent

## Task Commits

1. **Task 1: Citation formatter service** - `7c27dcd` (feat)
2. **Task 2: Cite API endpoint** - `cfaae21` (feat)

**Plan metadata:** `03-PLAN-01` (docs: plan 03-01)

## Files Created/Modified
- `backend/app/services/citation_formatter.py` - CitationFormatter class with format_bibtex, format_apa, format_mla
- `backend/app/api/routes.py` - Added get_citation route + CitationFormatter import

## Decisions Made
- Used existing `get_paper_detail` (already has cache) instead of exposing `resolve_paper_internal` — plan had suggested adding a public wrapper but existing method already covers the use case
- BibTeX key uses openAlexId when available, falls back to `Lastname_year` pattern when absent
- Special characters in BibTeX titles escaped using standard LaTeX escape sequences

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Next Phase Readiness
- CitationFormatter imported and used by routes — ready for 03-02 (Citation Copy UI) to wire up the frontend
- Backend API contract established: GET /api/papers/{paper_id}/cite?format={bibtex|apa|mla}

---
*Phase: 03-citation-comparison*
*Completed: 2026-04-21*
