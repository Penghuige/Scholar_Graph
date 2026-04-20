# Feature Competitive Analysis & Categorization

## Competitor Feature Matrix

Based on analysis of Connected Papers, Semantic Scholar, ResearchRabbit, and Litmaps.

| Feature | Connected Papers | Semantic Scholar | ResearchRabbit | Litmaps | ScholarNet (current) |
|---------|-----------------|-----------------|----------------|---------|---------------------|
| Paper search | Basic (title/DOI) | Advanced (full-text, filters) | Basic | Basic | Title/arXiv/DOI |
| Citation graph visualization | Core (similarity graph) | No | Network graph | Timeline + map | Force-directed (ECharts) |
| Community detection | No | No | No | No | Louvain |
| Paper bookmarks/saved | Yes (collections) | Yes (library) | Yes (collections) | Yes | No |
| Citation export (BibTeX/APA) | Yes | Yes (BibTeX) | Yes | Yes | No |
| Search history | No | Recent searches | No | No | No |
| Semantic search | Co-citation similarity | TLDR, embeddings | Similarity-based | Citation-based | Token cosine (fallback) |
| Smart recommendations | Prior/derivative works | Recommended papers | Yes (seed-based) | Yes | No |
| Paper timeline | No | No | No | Yes (core feature) | No |
| Citation path finding | No | No | No | No | No |
| Paper comparison | No | No | Side-by-side | No | No |
| Graph expansion | Click to explore | No | Click to add | Click to expand | Double-click expand |
| Multi-signal ranking | No (single similarity) | Relevance + recency | No | No | 5-signal weighted |
| Dual data source | Single (Semantic Scholar) | Own corpus | Own corpus | Own corpus (Semantic Scholar) | arXiv + OpenAlex |
| API reliability (retry/circuit-breaker) | N/A (first-party data) | N/A | N/A | N/A | No |
| Structured logging | N/A | N/A | N/A | N/A | No |
| Full-text search | No | Yes | No | No | No |
| Author profiles | No | Yes | Yes | Yes | No |
| PDF links | Yes | Yes | Yes | Yes | Partial (sourceUrl) |
| Open API | No public API | Yes (free API) | No public API | No public API | Internal only |

---

## Feature Categorization

### TABLE STAKES (Must Have or Users Leave)

Features that users expect from *any* academic paper tool. Without these, the product feels incomplete compared to even the most basic alternatives.

#### 1. Citation Export (BibTeX/APA/MLA)
- **Why table stakes**: Every single competitor offers this. Researchers need to drop citations into their writing workflow. Connected Papers, Semantic Scholar, ResearchRabbit, Litmaps all support BibTeX at minimum.
- **Complexity**: LOW. The PaperDetail schema already has authors, year, title, venue, DOI. BibTeX/APA/MLA are string formatting -- no external deps, no state, ~50 lines each format.
- **Dependencies**: None. Purely a formatting layer on existing data.
- **Risk if missing**: Users copy-paste metadata manually and leave frustrated.

#### 2. Paper Bookmarks / Saved Papers
- **Why table stakes**: Every competitor has a "save to library" or "add to collection" feature. Without it, users lose their discoveries between sessions. ResearchRabbit's entire workflow is collection-based.
- **Complexity**: MEDIUM. Requires user identity (even if anonymous/local), persistent storage, and a new API surface (CRUD bookmarks). Must decide: browser localStorage only vs. server-side persistence. localStorage is simpler but loses data on browser clear; server-side needs a user model.
- **Dependencies**: Requires user/session model. This is the gating feature -- search history, smart recommendations, and paper comparison all depend on knowing what the user cares about.
- **Recommendation**: Implement with localStorage first (no backend auth needed), migrate to server-side in v2 if user accounts are added.

#### 3. API Retry & Circuit-Breaker
- **Why table stakes**: This is infrastructure table stakes, not feature table stakes. The product crashes on transient API failures today. No production tool can ship without basic resilience. None of the competitors face this because they own their data; ScholarNet depends on external APIs (arXiv, OpenAlex) that are notoriously flaky.
- **Complexity**: LOW. Use `tenacity` or `httpx` with retry config. Circuit-breaker via `pybreaker` or a simple counter. ~100 lines total.
- **Dependencies**: None.
- **Risk if missing**: Intermittent 502 errors erode user trust immediately.

#### 4. Structured Logging
- **Why table stakes**: Another infrastructure table stakes. Currently zero logging. Cannot debug issues, cannot measure usage, cannot detect problems. Every production service needs this.
- **Complexity**: LOW. Add `structlog` or configure Python stdlib logging. ~50 lines across the service layer.
- **Dependencies**: None.

---

### DIFFERENTIATORS (Competitive Advantage)

Features that set ScholarNet apart from competitors. These are worth investing in because they are rare or unique in the current landscape.

#### 5. Citation Path Finding (Strongest Differentiator)
- **Why differentiating**: No competitor offers this. The closest is Litmaps' timeline view, which shows temporal sequence but not shortest citation chain. Finding the intellectual lineage between two papers (e.g., "How did idea X in paper A influence paper B?") is genuinely novel and directly serves the core value of "exploring academic association networks."
- **Complexity**: MEDIUM-HIGH. Requires building a directed citation graph (OpenAlex mode only; arXiv lacks citation data), then running BFS/Dijkstra. Main challenge: the citation graph is incomplete (only papers in the current graph have edge data). May need to iteratively fetch citation data for intermediate nodes.
- **Dependencies**: OpenAlex data source (arXiv has no citation data). Works best when the citation graph is dense.
- **Risk**: Citation chains may be long or broken in practice. Need graceful degradation ("No path found within N hops").

#### 6. Community Detection + Multi-Signal Ranking
- **Why differentiating**: Already built, but worth calling out. Connected Papers uses a single similarity metric. Semantic Scholar ranks by relevance. No competitor clusters papers into thematic communities. This is ScholarNet's existing edge -- the Louvain community detection plus 5-signal weighted ranking is unique.
- **Complexity**: ALREADY BUILT. Maintain and refine.
- **Dependencies**: None.

#### 7. Paper Comparison
- **Why differentiating**: No competitor does side-by-side comparison with overlap analysis. Researchers frequently need to understand how two papers relate (same topic? competing approaches? one extends the other?). This is a natural extension of the existing graph data.
- **Complexity**: MEDIUM. Need a comparison UI (side-by-side), overlap calculation (shared references, shared topics, shared authors), and a new API endpoint. The data already exists in PaperDetail (referencedWorkIds, topicObjects, authorObjects).
- **Dependencies**: Works best with OpenAlex (has reference data). Bookmarks feature helps (users select from saved papers), but not required.

#### 8. Paper Timeline Visualization
- **Why differentiating**: Only Litmaps offers timeline, and it's their core feature. But Litmaps' timeline is temporal-only; ScholarNet can combine timeline with community coloring (which Litmaps lacks), showing *when* and *how* research communities emerged.
- **Complexity**: MEDIUM. Data exists (year field on every node). ECharts has timeline/axis chart types. New component + API endpoint to aggregate papers by year with community breakdown.
- **Dependencies**: Year data on nodes (already present).

#### 9. Smart Recommendations
- **Why differentiating**: ResearchRabbit and Litmaps offer recommendations, but they are citation-graph-only. ScholarNet can leverage its multi-signal ranking (semantic + citation + structural + topical + temporal) to produce richer recommendations from a user's browsing/bookmark history.
- **Complexity**: MEDIUM-HIGH. Requires bookmark/history data (depends on features #2 and #10), then aggregates the user's interest profile and re-uses the existing ranking pipeline to score candidates.
- **Dependencies**: Bookmarks (#2) and/or Search History (#10). Without user behavior data, there is no signal for recommendations.

#### 10. Search History
- **Why differentiating**: Surprisingly, no major competitor exposes search history as a first-class feature. It is a lightweight way to add session persistence and feed into recommendations.
- **Complexity**: LOW. localStorage or lightweight server storage. New UI component (history list). New API if server-side.
- **Dependencies**: If server-side, requires user model. Can start with localStorage.

---

### ANTI-FEATURES (Deliberately NOT Build)

Things that competitors do that ScholarNet should avoid, either because they are commoditized traps, misaligned with the core value, or disproportionately expensive.

#### A1. Full-Text Search
- **Why avoid**: Semantic Scholar invested years and massive compute into full-text indexing. ScholarNet's value is *relationship discovery*, not *document retrieval*. Users already have Google Scholar for full-text search.
- **Cost**: Requires crawling, indexing, and storing millions of full texts. Infrastructure cost is enormous.
- **Alternative**: Semantic search enhancement (#11 below) provides better matching without full-text indexing.

#### A2. Author Profiles / Author Graph
- **Why avoid**: Semantic Scholar, ResearchRabbit, and Litmaps all have author pages. This is a separate product. ScholarNet's core value is paper-centric, not author-centric. Building author profiles leads to scope creep (h-index, affiliation, funding -- none of which serve the relationship-discovery use case).
- **Already in Out of Scope**: Confirmed in PROJECT.md.

#### A3. PDF Hosting / Reader
- **Why avoid**: Legal minefield (copyright), massive storage costs, and outside the core value. Link to source PDFs is sufficient.
- **Alternative**: Deep links to arXiv/publisher pages (already partially via sourceUrl).

#### A4. Social Features (Following, Comments, Sharing)
- **Why avoid**: ResearchRabbit added social features and they added complexity without clear engagement. ScholarNet is a solo research tool, not a social platform. No user accounts in v1.
- **Cost**: User auth, moderation, spam prevention, privacy compliance. Massive scope expansion.

#### A5. Real-Time Collaboration
- **Why avoid**: Google Docs for papers is a different product. No user accounts, no collaboration infrastructure. Would require WebSocket layers, conflict resolution, presence -- all orthogonal to the core value.

#### A6. Mobile App / Mobile-First Design
- **Why avoid**: Already in Out of Scope. Academic graph exploration is fundamentally a desktop experience. Mobile graph interaction is poor. Responsive web is sufficient.

#### A7. General-Purpose Literature Review Automation
- **Why avoid**: Tools like Elicit and Consensus are building LLM-powered literature review. That is a different category (question-answering over papers). ScholarNet's value is visual exploration and relationship discovery. Do not compete on synthesis; compete on exploration.

---

### ENHANCEMENT (Not Table Stakes, Not Differentiating, But Valuable)

#### 11. Semantic Search Enhancement (Enable sentence-transformers)
- **Why here**: Improves matching quality (replacing token cosine with actual embeddings), but not visible as a user-facing feature. It is an internal quality improvement.
- **Complexity**: LOW. Code already exists (SemanticScorer). Just flip the config flag and ensure the model downloads correctly. Add proper error handling for missing model.
- **Dependencies**: sentence-transformers package, model download (~100MB).
- **Note**: Not table stakes because users do not see "semantic search" as a checkbox feature. Not differentiating because competitors already use embeddings internally.

---

## Feature Dependency Graph

```
Bookmarks (#2) ──────────┐
                          ├──> Smart Recommendations (#9)
Search History (#10) ─────┘

Citation Path (#5) ──> Requires OpenAlex data source (already available)

Paper Comparison (#7) ──> Enhanced by Bookmarks (#2) but not dependent

Timeline (#8) ──> No dependencies (year data already in nodes)

Citation Export (#1) ──> No dependencies

API Retry/Circuit-Breaker (#3) ──> No dependencies

Structured Logging (#4) ─> No dependencies

Semantic Enhancement (#11) ──> No dependencies
```

## Implementation Priority (Recommended Order)

Priority is based on: (1) unblock other features, (2) table stakes before differentiators, (3) low complexity before high.

| Priority | Feature | Category | Complexity | Unblocks |
|----------|---------|----------|------------|----------|
| P0 | Structured Logging (#4) | Table Stakes | LOW | Debugging everything else |
| P0 | API Retry & Circuit-Breaker (#3) | Table Stakes | LOW | Stable API calls |
| P1 | Citation Export (#1) | Table Stakes | LOW | -- |
| P1 | Search History (#10) | Table Stakes | LOW | Recommendations (#9) |
| P1 | Paper Bookmarks (#2) | Table Stakes | MEDIUM | Recommendations (#9) |
| P2 | Semantic Enhancement (#11) | Enhancement | LOW | Better ranking quality |
| P2 | Paper Timeline (#8) | Differentiator | MEDIUM | -- |
| P3 | Paper Comparison (#7) | Differentiator | MEDIUM | -- |
| P3 | Smart Recommendations (#9) | Differentiator | MEDIUM-HIGH | Needs #2, #10 |
| P4 | Citation Path Finding (#5) | Differentiator | MEDIUM-HIGH | -- |

---

## Key Insights

1. **ScholarNet's unique advantage is the graph + community detection layer.** No competitor clusters papers into thematic communities. Every new feature should reinforce the graph-exploration narrative.

2. **Bookmarks and search history are the keystone features.** They are table stakes on their own, but they also unlock recommendations -- the most commercially interesting differentiator. Ship them early.

3. **Citation path finding is the "wow" feature.** It is genuinely novel. No tool does it. It directly serves the "exploring academic association networks" mission. But it is complex and requires citation data (OpenAlex only), so it ships last.

4. **Avoid the full-text search trap.** It feels like an obvious feature but it leads to an arms race with Google Scholar and Semantic Scholar that ScholarNet cannot win. The niche is *relationship discovery*, not *document retrieval*.

5. **Infrastructure table stakes are not optional.** Retry/circuit-breaker and logging are not "features" users ask for, but their absence makes every other feature unreliable. Ship them first.

---

*Research conducted: 2026-04-20*
*Sources: Competitive analysis based on product knowledge of Connected Papers, Semantic Scholar, ResearchRabbit, and Litmaps (web access unavailable; analysis based on training data).*
