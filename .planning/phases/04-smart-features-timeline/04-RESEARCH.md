# Phase 4: Smart Features & Timeline - Research

**Date:** 2026-04-21
**Phase:** 04-smart-features-timeline

---

## Overview

This phase implements three requirements:
- **SEARCH-01**: Enable sentence-transformers lazy loading in `SemanticScorer`
- **SEARCH-02**: Add recommendations endpoint and page based on bookmarked papers
- **VIZ-01**: Add ECharts timeline bar chart to `DemoGraphPage` with click-to-filter

---

## SEARCH-01: Enable sentence-transformers lazy loading

### How it currently works

In `backend/app/services/semantic.py`, `SemanticScorer` has:
- `__init__(model_name, enabled=False)` — `_load_attempted=False`, `_model=None`
- `_load_model()` — only imports `SentenceTransformer` and loads it if `self.enabled=True`
- `score()` and `score_batch()` — call `_load_model()` on first invocation, then use the model if loaded

The existing fallback path: if `_model` is `None` after `_load_model()` (because `enabled=False` or the import fails), `score()` falls back to `cosine_from_tokens` token-based cosine.

In `paper_graph.py`, `PaperGraphService.__init__` creates the scorer:
```python
semantic_scorer = SemanticScorer(
    settings.semantic_model_name,
    enabled=settings.semantic_model_enabled,  # currently False by default
)
```

The setting `semantic_model_enabled` comes from `app/core/config.py`.

### Required changes

**Backend — 2 files:**

1. **`backend/app/core/config.py`**: Remove the `semantic_model_enabled` field entirely. The `SemanticScorer` constructor will default `enabled=True`, which is D-01's "always enabled" behavior.

2. **`backend/app/services/semantic.py`**: Change `__init__` signature to:
   ```python
   def __init__(self, model_name: str, enabled: bool = True) -> None:
   ```
   The `enabled=True` default means the model will attempt loading on first use. The TF cosine fallback is already wired — it triggers when `_model` is `None` after `_load_model()`.

**Log signal**: `_load_model()` should log a message when the model starts loading and when it succeeds or fails, so the first semantic search request is not silently slow. Since `semantic.py` already has structlog via the service layer (paper_graph service), but `semantic.py` itself doesn't currently import structlog — adding a simple print-based log or importing logger would provide the "Semantic model ready" signal mentioned in the phase context.

### Key mechanism

The lazy loading is already implemented — the model is only loaded when `score()` or `score_batch()` is first called. The change is simply making `enabled=True` by default (removing the config flag), so the lazy-loading path is always taken rather than skipped.

### Pitfalls

- If `sentence-transformers` package is not installed in the environment, `_load_model()` catches the import error and sets `_model=None`, falling back to token cosine. This is acceptable per D-02 (fallback for error cases only).
- The first semantic search call will block while the model loads (~1-2s for `all-MiniLM-L6-v2`). After that, `_load_attempted=True` prevents repeated load attempts. This matches the "lazy-loads on first request" requirement.
- Thread safety: `SemanticScorer` is initialized once per `PaperGraphService` (via `@lru_cache`), and `_model` is only written once during first load. After load completes, `score()` and `score_batch()` are read-only. The `_load_attempted` flag prevents concurrent duplicate loads.

---

## SEARCH-02: Recommendations based on bookmarked papers

### Architecture

The recommendations feature computes the semantic union of all bookmarked papers and returns up to 10 related papers not yet in bookmarks or the current graph.

**Backend — new endpoint and service:**

1. **`backend/app/api/routes.py`**: Add new route:
   ```
   GET /recommendations?limit=10
   Header: X-Session-Id required
   Response: RecommendationsResponse (list of PaperCard with similarity score)
   ```

2. **`backend/app/models/schemas.py`**: Add:
   ```python
   class RecommendationItem(BaseModel):
       paper: PaperCard
       similarity: float  # cosine similarity to bookmark union

   class RecommendationsResponse(BaseModel):
       session_id: str
       recommendations: list[RecommendationItem]
       bookmark_count: int  # how many bookmarks were used
   ```

3. **`backend/app/services/recommendations.py`** (new file):
   - `RecommendationsService` class
   - Takes `BookmarkService` (for bookmark list) and `RecallService` + `SemanticScorer` (for candidate retrieval and scoring)
   - Algorithm:
     1. Get bookmarked paper IDs from `BookmarkService.list_bookmarks(session_id)`
     2. Fetch full paper details for each bookmark via `provider.get_work()`
     3. Compute combined text (title + abstract) for all bookmarks → union text
     4. Use `RecallService` to retrieve ~40 candidate papers (from keyword/topic/author search around bookmarked papers, not from a single seed)
     5. For each candidate, compute `semantic_scorer.score(union_text, candidate_text)` — similarity to the bookmark union
     6. Sort by similarity descending, take top 10
     7. Filter out papers already in bookmarks (by ID)
     8. Return list of `RecommendationItem(paper, similarity)`

4. **`backend/app/services/paper_graph.py`**: Add `get_recommendations(session_id, limit)` to `PaperGraphService` — wires together `BookmarkService` and `RecommendationsService`.

**Key design decision (D-04)**: Papers are ranked by semantic similarity to the bookmark union. The union text is built by concatenating all bookmarked paper titles and abstracts (space-separated). Semantic similarity is computed with `SemanticScorer.score()`.

**Recall for recommendations**: The recall phase should be multi-strategy, similar to existing `RecallService.recall()` but run per-bookmark or from combined query. Since `RecallService.recall()` takes a single seed work dict, we can call it for each bookmark (or a random subset of bookmarks) and merge results. Alternatively, build a keyword query from bookmark titles combined and call `provider.search_works()`. The `RecallService` existing methods (`search_by_author`, `search_by_topic`, `search_works`) can be used directly without going through `RecallService.recall()`.

**Frontend — new page and API client:**

1. **`frontend/src/api/client.ts`**: Add:
   ```typescript
   export function getRecommendations(limit?: number): Promise<RecommendationsResponse>
   ```

2. **`frontend/src/pages/RecommendationsPage.tsx`** (new file):
   - Route `/demo/recommend` in `App.tsx`
   - On mount: fetch recommendations, show loading skeleton → recommendation cards
   - Each card: title, authors, year, abstract preview (2 lines), similarity indicator (e.g., a bar or percentage)
   - Clicking card → navigate to `/demo/paper?paper_id=X`
   - Empty state (D-08): "收藏一些论文后，我会为你推荐相关论文" with link to `/demo/paper`
   - `RecommendationsResponse` type added to `types/index.ts`

3. **`frontend/src/App.tsx`**: Add route:
   ```tsx
   <Route path="/demo/recommend" element={<RecommendationsPage />} />
   ```

**Navigation**: The bookmarks page (`/bookmarks`) should link to `/demo/recommend` when bookmarks exist. The DemoGraphPage toolbar could also include a "推荐" button.

### Schema changes

New `RecommendationsResponse` and `RecommendationItem` need to be added to `types/index.ts`. `PaperCard` already has `score` and `scoreBreakdown` which can carry the similarity signal, but a dedicated `similarity` field on a wrapper type is cleaner per D-04's ranking requirement.

### Pitfalls

- If a user has fewer than 2 bookmarks, the union text may be too narrow. Accept fewer recommendations as stated in D-05.
- Large bookmark sets (50+ papers): computing union text of all bookmark titles+abstracts is O(n) text concatenation, which is fine for reasonable n. Embedding all bookmarks in a single vector may lose per-paper distinction — but this matches D-04's "union of bookmarked papers" signal.
- Recall deduplication: same paper may be recalled from multiple bookmarks. Deduplicate by compact work ID before scoring.
- Session ID is required (same auth pattern as bookmarks/history).

---

## VIZ-01: Timeline bar chart in DemoGraphPage

### Where it goes

Per D-09: Timeline bar chart embedded **inside DemoGraphPage** as a collapsible section **above the graph area**. Not a separate page or overlay.

### Implementation approach

**New component: `frontend/src/components/TimelineChart.tsx`**

Uses `echarts-for-react` (same library as `GraphView.tsx`). Props:
```typescript
interface TimelineChartProps {
  nodes: GraphNode[];        // nodes currently displayed in the graph (filtered)
  activeYear: number | null; // currently selected year filter (null = no filter)
  onYearSelect: (year: number | null) => void;
}
```

Renders a bar chart:
- X-axis: years (sorted ascending)
- Y-axis: paper count (node count per year)
- Each bar clickable — clicking sets `activeYear` filter
- "显示全部" button visible when `activeYear !== null` — clicking resets to `null`
- Bars colored consistently with graph node color scheme (seed=purple `#c95aa5`, related=teal `#2aa9ba`)

ECharts bar chart option (simplified):
```javascript
{
  tooltip: { trigger: "axis" },
  xAxis: { type: "category", data: years },
  yAxis: { type: "value", name: "论文数" },
  series: [{
    type: "bar",
    data: years.map(year => ({
      value: countByYear[year],
      itemStyle: { color: activeYear === year ? "#c95aa5" : "#2aa9ba" }
    })),
    itemStyle: { borderRadius: [4, 4, 0, 0] }
  }],
  onEvents: {
    click: (params) => { onYearSelect(Number(params.name)) }
  }
}
```

**DemoGraphPage changes (`frontend/src/pages/DemoGraphPage.tsx`):**

1. Add state:
   ```typescript
   const [timelineCollapsed, setTimelineCollapsed] = useState(false);
   const [activeYear, setActiveYear] = useState<number | null>(null);
   ```

2. Compute year distribution from `filteredGraph.nodes` (the already-filtered node list):
   ```typescript
   const yearCounts = filteredGraph.nodes.reduce<Record<number, number>>((acc, node) => {
     if (node.year) acc[node.year] = (acc[node.year] || 0) + 1;
     return acc;
   }, {});
   ```

3. Add collapsible section above `<section className="cp-center">`:
   ```tsx
   <section className={`cp-timeline ${timelineCollapsed ? "collapsed" : ""}`}>
     <button onClick={() => setTimelineCollapsed(c => !c)} type="button">
       论文时间线 {timelineCollapsed ? "▶" : "▼"}
     </button>
     {!timelineCollapsed && (
       <>
         <TimelineChart
           nodes={filteredGraph.nodes}
           activeYear={activeYear}
           onYearSelect={(year) => setActiveYear(year)}
         />
         {activeYear !== null && (
           <button onClick={() => setActiveYear(null)} type="button">
             显示全部
           </button>
         )}
       </>
     )}
   </section>
   ```

4. Integrate with existing filter pipeline: when `activeYear` is set, it should filter the graph to only show papers from that year. This is similar to `minYear` filter but restricts to an exact year. The `applyGraphFilters` function in `graphFilters.ts` only supports `minYear` (a minimum boundary). We need to extend `GraphFilters` to include an optional `year` field for exact-year filtering.

**`frontend/src/lib/graphFilters.ts` changes:**

Add `year?: number` to `GraphFilters` type, and in `applyGraphFilters`:
```typescript
if (filters.year && node.year !== filters.year) {
  return false;
}
```

Then in `DemoGraphPage`, derive `filters` with the new `year` field:
```typescript
const filters: GraphFilters = {
  ...DEFAULT_FILTERS,
  nodeLimit,
  minYear,
  strongOnly,
  sameCommunityOnly,
  sortBy,
  year: activeYear,  // new field, undefined when no filter
};
```

**Active filter chip**: When `activeYear` is set, show a chip in the toolbar area:
```tsx
{activeYear !== null && (
  <span className="cp-year-chip">
    {activeYear}年
    <button onClick={() => setActiveYear(null)}>×</button>
  </span>
)}
```

### Pitfalls

- Year distribution should be computed from the **filtered** graph nodes (after existing filters like `nodeLimit`, `minYear`, etc.), not the raw graph. This matches D-10: "papers currently in the graph view."
- The timeline shows distribution in the current view — if user scrolls to 20 nodes, the distribution changes accordingly. This is the intended behavior.
- Collapsing the timeline section should not reset the `activeYear` filter — the filter persists even when the section is collapsed.
- Year `null` or missing (`node.year === undefined`) should be excluded from the bar chart (no "unknown year" bar).
- If no nodes have year data, show empty state in the timeline section: "当前图谱暂无年份数据。"

### CSS

Timeline section styling: minimal, consistent with existing `cp-subbar` / `cp-toolbar` patterns. The chart itself should be compact (~120px tall), expandable on click of section header.

---

## Summary of File Changes

### Backend
- `backend/app/core/config.py` — remove `semantic_model_enabled` setting
- `backend/app/services/semantic.py` — change `enabled=True` default in constructor, add logging on model load
- `backend/app/models/schemas.py` — add `RecommendationsResponse`, `RecommendationItem` schemas
- `backend/app/services/recommendations.py` — new service for recommendation computation
- `backend/app/api/routes.py` — add `GET /recommendations` endpoint
- `backend/app/services/paper_graph.py` — add `get_recommendations()` method to `PaperGraphService`

### Frontend
- `frontend/src/types/index.ts` — add `RecommendationsResponse`, `RecommendationItem` types
- `frontend/src/api/client.ts` — add `getRecommendations()` API function
- `frontend/src/components/TimelineChart.tsx` — new ECharts bar chart component
- `frontend/src/pages/RecommendationsPage.tsx` — new recommendations page
- `frontend/src/pages/DemoGraphPage.tsx` — add timeline section, `activeYear` state, filter integration
- `frontend/src/lib/graphFilters.ts` — add `year` field to `GraphFilters`
- `frontend/src/App.tsx` — add `/demo/recommend` route

### No changes needed
- `semantic.py` lazy loading mechanism already implemented — just needs `enabled=True` default
- `bookmark.py` service already provides `list_bookmarks()` — no changes needed
- `recall.py` service already has recall methods usable for recommendations
- `GraphView.tsx` does not need modification (timeline is a separate section above it)