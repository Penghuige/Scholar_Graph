---
phase: 03-citation-comparison
plan: "04"
subsystem: api,ui
tags: [BFS, citation-graph, OpenAlex, React, FastAPI, echarts]

# Dependency graph
requires:
  - phase: 03-03
    provides: ComparePage with paper A/B selection, PaperGraphService with paper detail resolution
provides:
  - Citation path BFS endpoint GET /api/papers/citation-path
  - Citation path UI section in ComparePage with find-path and show-in-graph buttons
  - Graph path highlighting via highlight_path URL param in DemoGraphPage
affects: [03-05]

# Tech tracking
tech-stack:
  added: [CitationPathResponse schema, CitationPathEntry schema]
  patterns: [BFS on directed citation graph, URL param-driven graph highlighting]

key-files:
  created: []
  modified:
    - backend/app/api/routes.py
    - backend/app/models/schemas.py
    - frontend/src/api/client.ts
    - frontend/src/pages/ComparePage.tsx
    - frontend/src/pages/DemoGraphPage.tsx
    - frontend/src/components/GraphView.tsx
    - frontend/src/styles.css

key-decisions:
  - "BFS explores both referencedWorkIds and relatedWorkIds as directed edges"
  - "Max depth cap of 10 hops prevents citation chain runaway"
  - "highlight_path URL param drives path highlighting via GraphView itemStyle/lineStyle overrides"

patterns-established:
  - "Pattern: API response shape = { path: [{id}], hops }"
  - "Pattern: highlightPath prop drives visual overrides in echarts graph"

requirements-completed: [USER-08]

# Metrics
duration: 10min
completed: 2026-04-21T11:54:45Z
---

# Phase 03 Plan 04: Citation Path Finding Summary

**BFS citation path endpoint + comparison page path button + graph path highlighting via URL param**

## Performance

- **Duration:** 10 min
- **Started:** 2026-04-21T11:45:35Z
- **Completed:** 2026-04-21T11:54:45Z
- **Tasks:** 3
- **Files modified:** 7

## Accomplishments
- BFS citation path algorithm finds shortest directed path between two OpenAlex papers
- "查找引用路径" button centered below comparison section, enabled only when both papers have openAlexId
- Disabled button with tooltip for arXiv papers (no openAlexId)
- Path displayed as "id1 → id2 → id3" chain with hop count
- "在图谱中显示" navigates to DemoGraphPage with `highlight_path` URL param
- Graph highlights path nodes with cyan (#2aa9ba) border and thickens/highlights path edges

## Task Commits

Each task was committed atomically:

1. **Task 1: Citation path backend endpoint** - `5e7ddc2` (feat/03-04)
2. **Task 2: Citation path UI in comparison page** - `21b6b3a` (feat/03-04)
3. **Task 3: Path highlight in DemoGraphPage** - `e3fe9bb` (feat/03-04)

**Plan metadata:** `bfc74ad` (docs: record phase 03 context session)

## Files Created/Modified
- `backend/app/api/routes.py` - Added GET /papers/citation-path BFS endpoint
- `backend/app/models/schemas.py` - Added CitationPathEntry and CitationPathResponse schemas
- `frontend/src/api/client.ts` - Added fetchCitationPath API function
- `frontend/src/pages/ComparePage.tsx` - Added citation path state, handlers, and UI section
- `frontend/src/pages/DemoGraphPage.tsx` - Added highlightPath from URL param, passed to GraphView
- `frontend/src/components/GraphView.tsx` - Added highlightPath prop, renders cyan borders/edges for path nodes/edges
- `frontend/src/styles.css` - Added CSS for compare-path-section, path-btn, path-chain, path-show-btn

## Decisions Made
- BFS explores both `referencedWorkIds` and `relatedWorkIds` as directed edges from paper A to paper B
- Max depth cap of 10 hops prevents citation chain runaway
- Path highlighting uses existing echarts itemStyle/lineStyle overrides without breaking existing selection highlighting
- `highlight_path` URL param is comma-separated list of paper IDs

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Citation path finding is complete; next plan (03-05) can build on this foundation
- Backend endpoint ready for integration with any future path visualization improvements

---
*Phase: 03-citation-comparison*
*Completed: 2026-04-21*
