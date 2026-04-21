# Phase 3: Citation & Comparison - Context

**Gathered:** 2026-04-21
**Status:** Ready for planning

<domain>
## Phase Boundary

Add citation export (BibTeX/APA/MLA), paper comparison view, and citation path finding. These are user-facing features for paper evaluation and academic writing support.

**Requirements:** USER-05, USER-06, USER-07, USER-08

</domain>

<decisions>
## Implementation Decisions

### Citation Export
- **D-01:** Action button on paper detail card with format dropdown (BibTeX/APA/MLA). BibTeX is the default since it's most commonly used by academics.
- **D-02:** Per-paper copy button also available on the comparison page (each paper in the two-panel view has its own citation export).
- **D-03:** Copy-to-clipboard behavior. No download file needed — one click copies formatted citation to clipboard. Toast/snackbar confirmation in Chinese ("已复制到剪贴板").

### Comparison Page
- **D-04:** Dedicated comparison page at `/demo/compare` with two search/select panels. Pre-populated if arrived from graph selection (two nodes selected), otherwise empty with search inputs.
- **D-05:** Each panel shows: title, authors, year, abstract, topics, reference count.
- **D-06:** Comparison section below both panels: shared topics (list + count), shared authors (list + count), shared references (list + count).
- **D-07:** arXiv reference data gracefully shows "引用数据不可用" — not a blocker, just a missing field with explanatory text.

### Citation Path
- **D-08:** Triggered from comparison page — "查找引用路径" button between the two selected papers. Only enabled when both papers are from OpenAlex mode.
- **D-09:** BFS on directed citation graph (OpenAlex's `referenced_works` and `related_works` edges). Shortest directed path from paper A to paper B.
- **D-10:** Output: textual chain display (e.g., "Paper A → Paper C → Paper B") plus "在图谱中显示" button to highlight the path as a subgraph.
- **D-11:** arXiv mode: "查找引用路径" button is disabled with tooltip "引用路径需要 OpenAlex 数据源".

### Source-Specific Messaging
- **D-12:** In arXiv mode, comparison page shows dismissible banner: "引用路径需要 OpenAlex 数据源" with a "切换数据源" action button.
- **D-13:** All user-facing text in Chinese. Error messages: clear and actionable ("切换到 OpenAlex 以获取引用数据" not "not available").

### Claude's Discretion
- Exact BibTeX/APA/MLA field formatting (author name separators, title capitalization rules, etc.)
- BFS implementation details (max depth limit, handling cycles)
- Graph visualization for citation path (node highlighting style, edge labeling)
- Toast notification styling
- Format dropdown vs format toggle UI pattern

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — USER-05, USER-06, USER-07, USER-08 acceptance criteria
- `.planning/ROADMAP.md` — Phase 3 goal and success criteria
- `.planning/PROJECT.md` — ScholarNet core value, constraints (arXiv has no citation data, OpenAlex has citation network)

### Prior Phase Context
- `.planning/phases/01-reliability-observability/01-CONTEXT.md` — Logging, circuit breaker, retry patterns
- `.planning/phases/02-user-data-foundation/02-CONTEXT.md` — Session-based auth, X-Session-Id, Chinese UI convention

### Architecture & Codebase
- `.planning/codebase/ARCHITECTURE.md` — Provider factory, service layer
- `.planning/codebase/STRUCTURE.md` — Backend file layout for integration points
- `backend/app/models/schemas.py` — PaperDetail schema with all citation-relevant fields (authors, year, doi, venue, openAlexId, referencedWorkIds)
- `backend/app/provider/openalex.py` — OpenAlex citation data (`referenced_works`, `related_works`, `cited_by_count`)
- `backend/app/api/routes.py` — API route patterns, error handling
- `frontend/src/pages/DemoPaperPage.tsx` — Paper detail page to add copy button to
- `frontend/src/components/PaperList.tsx` — Reusable paper list component for comparison panel
- `frontend/src/api/client.ts` — Frontend API client pattern

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `PaperDetail` schema already has all fields needed for citation: title, authors, year, doi, venue, openAlexId
- DemoPaperPage action button pattern ("打开 arXiv 页面", "查看相关知识图谱") — reuse for copy citation
- PaperList component for search/select in comparison page
- Three-panel layout from DemoGraphPage as reference for comparison page structure
- Session middleware already in place for user-scoped operations

### Established Patterns
- Action button with dropdown for format selection (existing pattern in many citation tools)
- Disabled button with tooltip for unavailable features
- Toast/snackbar for copy confirmation
- BFS for graph traversal (already used for related paper discovery)
- Graceful degradation when provider data is missing (already shown in search fallback)

### Integration Points
- `backend/app/api/routes.py` — New `/papers/{paper_id}/cite` endpoint with format query param
- `backend/app/services/` — New citation formatter service
- `frontend/src/App.tsx` — New `/demo/compare` route
- `frontend/src/pages/` — New ComparePage component
- `frontend/src/api/client.ts` — New API functions for citation export and path finding

</code_context>

<specifics>
## Specific Ideas

- arXiv has no citation network — referenced_works is empty, cited_by_count is always 0. This is a fundamental data limitation, not a bug.
- OpenAlex citation data is directional: A cites B means A's `referenced_works` includes B's ID.
- BFS should handle cycles (citation graphs can have loops) and max depth (cap at 10 hops to avoid runaway).
- BibTeX is the primary format — academics use it for .bib files in LaTeX.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 03-citation-comparison*
*Context gathered: 2026-04-21*