# Phase 4: Smart Features & Timeline - Context

**Gathered:** 2026-04-21
**Status:** Ready for planning

<domain>
## Phase Boundary

Enable three smart features: (1) semantic similarity search using sentence-transformers embeddings, (2) paper recommendations based on bookmarked papers, and (3) a paper timeline visualization showing year distribution with click-to-filter. These are enhancements to existing search and graph exploration workflows.

**Requirements:** SEARCH-01, SEARCH-02, VIZ-01

</domain>

<decisions>
## Implementation Decisions

### Semantic Search Activation
- **D-01:** Semantic search is always enabled — no user-facing toggle. The sentence-transformers model lazy-loads on first semantic search request (first recall/ranking call that needs embeddings). After loaded, it stays in memory for the process lifetime.
- **D-02:** `SCHOLAR_SEMANTIC_MODEL_ENABLED` is removed or set to true by default in this phase. The TF cosine fallback is retained only for error cases (model fails to load).

### Recommendations Signal
- **D-03:** Recommendations are based on **bookmarked papers only** — not search history or all visited papers. This is a clean, high-intent signal. The user explicitly bookmarked papers they care about.
- **D-04:** Recommendations are ranked by semantic similarity to the union of bookmarked papers. Papers already in bookmarks or currently in the graph are excluded from results.
- **D-05:** Up to 10 recommended papers are returned. If fewer than 10 bookmarked papers exist for similarity matching, return what's available (could be fewer).

### Recommendations Page
- **D-06:** Dedicated route `/demo/recommend` — new `RecommendationsPage` component. Full page focused on showing recommended papers.
- **D-07:** Each recommendation card shows: title, authors, year, abstract preview (2 lines), similarity score indicator. Clicking navigates to paper detail.
- **D-08:** Empty state when no bookmarks exist: "收藏一些论文后，我会为你推荐相关论文" with a link to search papers.

### Timeline Visualization
- **D-09:** Timeline bar chart is embedded **inside DemoGraphPage** as a collapsible section above the graph area (not a separate page or overlay).
- **D-10:** The timeline shows year distribution of papers currently in the graph view. X-axis = years, Y-axis = paper count. Bars are colored consistently with graph node colors.
- **D-11:** Clicking a year bar **filters the graph** to show only papers from that year (client-side filter, same as existing year filter in `applyGraphFilters`). Active filter shown as a chip with × to clear.
- **D-12:** "显示全部" button to reset the year filter and show all years again.

### Data Source Consistency
- **D-13:** Semantic search uses the same data source as the current session (arXiv or OpenAlex). In arXiv mode, semantic similarity is computed over title + abstract text available from arXiv.
- **D-14:** Recommendations respect the current data source — if in arXiv mode, recommendations are computed from arXiv paper content; OpenAlex mode uses richer metadata.

### Source-Specific Messaging
- **D-15:** All user-facing text in Chinese (consistent with prior phases). Error states: clear and actionable.

### Claude's Discretion
- Exact embedding model choice (sentence-transformers model variant — `all-MiniLM-L6-v2` is the default)
- Bar chart styling (colors, hover behavior)
- Similarity score display format (percentage, stars, etc.)
- Recommendations page layout (card grid vs list)
- Year binning strategy (single year vs ranges for dense distributions)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — SEARCH-01, SEARCH-02, VIZ-01 acceptance criteria
- `.planning/ROADMAP.md` — Phase 4 goal and success criteria
- `.planning/PROJECT.md` — ScholarNet core value, constraints (arXiv vs OpenAlex data differences)

### Prior Phase Context
- `.planning/phases/01-reliability-observability/01-CONTEXT.md` — Logging, circuit breaker, retry patterns
- `.planning/phases/02-user-data-foundation/02-CONTEXT.md` — Session-based auth, X-Session-Id, Chinese UI convention
- `.planning/phases/03-citation-comparison/03-CONTEXT.md` — D-13 (Chinese UI), arXiv/OpenAlex graceful degradation

### Architecture & Codebase
- `.planning/codebase/ARCHITECTURE.md` — Service layer, PaperGraphService orchestrator, provider factory
- `.planning/codebase/STRUCTURE.md` — Backend service layout, frontend page/component structure
- `backend/app/services/semantic.py` — Existing semantic scorer (TF cosine + sentence-transformers, disabled by default)
- `backend/app/services/ranking.py` — Existing ranking service (multi-signal weighted scoring)
- `backend/app/services/recall.py` — Existing recall service (multi-strategy related paper retrieval)
- `backend/app/services/bookmark.py` — Existing bookmark service (SQLite-backed)
- `backend/app/models/schemas.py` — PaperCard, PaperDetail schemas
- `frontend/src/pages/DemoGraphPage.tsx` — Graph page to add timeline to
- `frontend/src/components/GraphView.tsx` — ECharts visualization component
- `frontend/src/lib/graphFilters.ts` — Existing client-side filtering logic

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `semantic.py` already has `SemanticScorer` class with `score()` method — needs `SCHOLAR_SEMANTIC_MODEL_ENABLED=true` and lazy loading wiring
- `graphFilters.ts` — `applyGraphFilters()` already has year filtering logic, can be reused for timeline filter
- `BookmarkButton.tsx`, `BookmarkService` — existing bookmark infrastructure for recommendations signal
- ECharts bar chart — GraphView.tsx uses ECharts, same library for timeline

### Established Patterns
- Collapsible sections in graph page (existing filter panel pattern)
- Client-side filtering (year filter already exists in applyGraphFilters)
- Service-layer orchestration (PaperGraphService wires recall → rank → graph)
- Chinese UI labels throughout

### Integration Points
- `backend/app/api/routes.py` — New `/api/recommendations` endpoint
- `backend/app/services/semantic.py` — Enable lazy loading of sentence-transformers
- `frontend/src/App.tsx` — New `/demo/recommend` route
- `frontend/src/pages/DemoGraphPage.tsx` — New TimelineChart component above graph
- `frontend/src/pages/RecommendationsPage.tsx` — New recommendations page

</code_context>

<specifics>
## Specific Ideas

- Timeline should feel integrated with the graph, not tacked on — same visual language
- Recommendations are "related papers you haven't seen yet" — exclude papers already in the current graph
- The model should log when it's loaded ("Semantic model ready") so users know why first search is slow
- If a user has 0 bookmarks, show the empty state rather than an error

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 04-smart-features-timeline*
*Context gathered: 2026-04-21*
