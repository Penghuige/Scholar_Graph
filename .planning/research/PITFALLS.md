# Pitfalls — ScholarNet Feature Expansion

Domain-specific critical mistakes that scholarly tool projects commonly make when adding features like bookmarks, citation export, semantic search, and path-finding to an existing MVP. Each pitfall is grounded in this project's actual architecture and constraints.

---

## P1: Building Persistence Before Understanding the User Model

**What goes wrong**: Adding bookmarks and search history by bolting on a SQLite table or localStorage without first defining what a "user" means. The result is data that is locked to a device, lost on cache clear, or impossible to merge across sessions.

**Warning signs**:
- Backend API endpoints for bookmarks/history that have no `user_id` or `session_id` parameter
- Frontend storing bookmarks in `localStorage` or `sessionStorage` and calling it done
- Any schema where `paper_id` is the primary key of a bookmark table (instead of a composite with user/session)
- Discussion about "we'll add auth later" without defining the interim model

**Prevention strategy**:
- Define the user model first, even if it starts as an anonymous session token. A minimal `session_id` (UUID generated on first visit, stored in a cookie) gives you cross-tab persistence and a migration path to real auth without a schema break.
- Bookmark and history tables must be keyed on `session_id`, not standalone.
- Design the persistence layer (SQLite is fine) before writing any feature code. The data model for bookmarks/history is trivially small but the identity model is not.

**Phase**: Must be resolved in the first phase that touches bookmarks or history. Do not defer.

---

## P2: Enabling sentence-transformers Without Capacity Planning

**What goes wrong**: Flipping `SCHOLAR_SEMANTIC_MODEL_ENABLED=true` and discovering that `paraphrase-multilingual-MiniLM-L12-v2` consumes ~500MB RAM on first load, adds 2-3s latency to the first request, and the unbounded `_score_cache` dict in `semantic.py:34` grows without eviction. Under load, memory spirals.

**Warning signs**:
- No memory budget defined for the model + cache
- No benchmark of score latency with the model enabled vs. the fallback tokenizer
- `_score_cache` has no LRU eviction, no max-size cap, no TTL
- `score_batch` in `semantic.py:71-84` encodes all candidate texts in one call -- no chunking for large candidate sets
- The `_load_attempted` flag means a failed load is permanent for the process lifetime (`semantic.py:38-39`)

**Prevention strategy**:
- Cap `_score_cache` at a fixed size (e.g., 10,000 entries) with LRU eviction. Replace `dict` with `functools.lru_cache` or a bounded `OrderedDict`.
- Add a configurable TTL to semantic cache entries (embeddings for the same text never change, but memory matters).
- Chunk `score_batch` to encode at most 32-64 texts at a time to avoid memory spikes.
- After a failed model load, allow a retry after a cooldown period instead of permanently disabling.
- Benchmark: measure p50/p99 latency for `recall + rank` with model enabled vs. disabled, and define an SLO (e.g., "total graph build under 8s at p90").
- Document the memory requirement in `.env.example`.

**Phase**: Address in the semantic search enhancement phase. Do not enable the model in production without these guards.

---

## P3: Citation Path Finding That Silently Returns Empty in arXiv Mode

**What goes wrong**: Building a "shortest citation path" feature that only works with OpenAlex (because arXiv has no `referenced_works` or `cited_by_count` data -- see `arxiv.py:286-288`). The feature returns empty or throws a cryptic error when the user is in arXiv mode, which is the default data source.

**Warning signs**:
- Path-finding code does not check the active data source before attempting traversal
- No UI indication that citation path requires OpenAlex mode
- Error messages say "no path found" when the real issue is "no citation data available"
- Tests for path-finding only use OpenAlex fixtures

**Prevention strategy**:
- At the API level, return a distinct error code/message when citation path is requested in arXiv mode (e.g., HTTP 422 with `{"detail": "Citation path finding requires OpenAlex data source. Set SCHOLAR_PAPER_DATA_SOURCE=openalex."}`).
- In the frontend, disable or gray out the path-finding UI when the data source is arXiv.
- If a user searches a paper in arXiv mode and then requests path-finding, offer to re-resolve the paper via OpenAlex automatically.
- Add a data-source capability registry (a dict mapping provider -> supported features) so the frontend can query what is available.

**Phase**: Address in the citation path-finding phase. The capability check is a prerequisite for the feature.

---

## P4: Pickle Cache Poisoning After Schema Changes

**What goes wrong**: The cache layer uses `pickle` for persistence (`cache.py:57,69`). When a Pydantic model field is added, renamed, or removed (e.g., adding a `bookmarkedAt` field to `PaperDetail`), existing cache files contain the old schema. Pickle deserialization silently returns stale objects that fail Pydantic validation, or worse, objects with missing fields that cause runtime `AttributeError` deep in business logic.

**Warning signs**:
- Adding a new field to a Pydantic model causes "KeyError" or "missing field" errors that only reproduce after a cache hit
- Cache entries survive across deployments without any version check
- `pickle.loads` in `cache.py:69` has a bare `except Exception` that swallows deserialization errors
- No cache versioning or migration mechanism

**Prevention strategy**:
- Add a `CACHE_VERSION` constant in `config.py`. Include it in the cache key hash. When the schema changes, bump the version -- this invalidates all stale entries automatically.
- Alternatively, switch the persistence format from pickle to JSON. JSON is schema-agnostic, human-readable, and has no deserialization security risk. The performance difference is negligible for cached API responses.
- If keeping pickle: add an `isinstance(entry, CacheEntry)` check after deserialization (already done at `cache.py:76`) but also validate the `entry.value` against the current Pydantic model before returning it.
- Add a startup check that logs the cache directory size and entry count for operational visibility.

**Phase**: Address before any feature that changes the Pydantic schemas (bookmarks, history, comparison will all add fields). Ideally in the logging/reliability phase.

---

## P5: Synchronous Graph Computation Blocking the Event Loop

**What goes wrong**: `GraphService.build_graph()` is synchronous (`graph.py:38-100`) and runs inside async FastAPI handlers. For 80 nodes, this means computing O(n^2) edge pairs, running Louvain community detection, and building the response -- all while the asyncio event loop is blocked. During this time, no other HTTP request can be served.

**Warning signs**:
- Request latency spikes when multiple users trigger graph builds simultaneously
- Health check endpoint times out during graph computation
- Adding more nodes (k=80) causes noticeably worse p99 for unrelated endpoints
- No `await` between recall completion and graph construction in `paper_graph.py:164-166`

**Prevention strategy**:
- Wrap `build_graph` in `asyncio.to_thread()` so it runs in a thread pool: `return await asyncio.to_thread(self.graph_service.build_graph, seed_detail, ranked_items, min_edge_weight)`.
- Alternatively, refactor `build_graph` into an async method with explicit `await asyncio.sleep(0)` yield points inside the O(n^2) loop.
- Set a maximum concurrent graph-build semaphore to prevent thread pool exhaustion.
- Add a request timeout middleware to FastAPI (e.g., 30s hard limit).
- Benchmark graph build time at k=40, k=60, k=80 and set `k` limits accordingly.

**Phase**: Address in the reliability/resilience phase. This is a latency and availability risk that worsens with every new feature that triggers graph builds.

---

## P6: Dual Data Source Leaking Implementation Details

**What goes wrong**: The two providers (`ArxivProvider`, `OpenAlexProvider`) have no shared abstract interface. `RecallService` is typed as `OpenAlexProvider` (`recall.py:10`). arXiv provider returns OpenAlex-shaped dicts (`arxiv.py:267-290`). When adding new features (comparison, path-finding, timeline), each feature must independently handle the "which provider am I using" question, leading to scattered `if self.settings.paper_data_source == "arxiv"` checks.

**Warning signs**:
- New feature code importing a specific provider class instead of the factory
- Provider-specific conditional logic in service or route code
- `hasattr` checks to determine which provider is active (already present in `paper_graph.py:202`)
- Features that work with one provider but silently degrade with the other

**Prevention strategy**:
- Define a `Protocol` or `ABC` for the provider interface with all methods both providers implement. This makes the implicit contract explicit.
- Add a `capabilities` property to each provider that returns a set of supported features (e.g., `{"citation", "path_finding", "semantic_recall"}`). `ArxivProvider.capabilities` would exclude `"citation"` and `"path_finding"`.
- Make `RecallService` accept the protocol type, not `OpenAlexProvider`.
- When a feature requires a capability the active provider lacks, fail early and clearly at the API boundary, not deep in service logic.

**Phase**: Address before adding citation path-finding or any feature that is provider-dependent. The protocol definition is a one-time cost; the capability check pays dividends forever.

---

## P7: Citation Export Without Canonical Source Data

**What goes wrong**: Implementing BibTeX/APA/MLA export using the in-memory `PaperCard`/`PaperDetail` models, which lack many fields required for proper citations (volume, issue, pages, publisher, conference name). arXiv papers have no journal metadata at all. The exported citations are incomplete or fabricated, which is worse than no export -- researchers rely on citation accuracy.

**Warning signs**:
- BibTeX output with missing `journal`, `volume`, `pages` fields
- Hardcoded venue or publisher values to fill gaps
- Using arXiv category as journal name
- No validation of exported citations against a reference manager

**Prevention strategy**:
- For arXiv papers, generate arXiv-style citations (e.g., `@misc{...}` with `eprint` and `archiveprefix` fields) rather than pretending they are journal articles.
- For OpenAlex papers, fetch additional bibliographic fields from the API that are not currently in `PaperDetail` (OpenAlex provides `primary_location.source`, `volume`, `issue`, `first_page`, `last_page`).
- Add a `citation_data` field to `PaperDetail` that explicitly tracks which citation fields are available vs. missing, so the formatter can decide what to emit.
- Test exported BibTeX by importing it into Zotero/JabRef and verifying round-trip fidelity.

**Phase**: Address in the citation export phase. The data model extension is a prerequisite for the formatting logic.

---

## P8: Paper Comparison Built on Incompatible Data Shapes

**What goes wrong**: A "compare two papers" feature fetches two `PaperDetail` objects and tries to compute overlap. But when one paper was resolved via arXiv and the other via OpenAlex, the overlap logic breaks: arXiv `referencedWorkIds` is always empty (`arxiv.py:165`), author IDs use different schemes (`arxiv-author:Name` vs. OpenAlex `A123456789`), and topic IDs are arXiv categories vs. OpenAlex topic IDs. The comparison shows zero overlap even for highly related papers.

**Warning signs**:
- Comparison results show 0% overlap for papers that are clearly related
- Author matching uses string comparison as a fallback (fragile for name variations)
- No normalization layer between provider ID schemes
- Comparison only tested with same-source papers

**Prevention strategy**:
- Comparison must normalize identifiers before computing overlap. For authors, match on normalized name strings as a fallback when IDs are incompatible. For references, use DOI matching instead of provider-specific IDs (both providers include DOI).
- Add a `normalize_for_comparison()` utility that strips provider prefixes and lowercases names.
- If papers come from different providers, clearly label the overlap metrics as approximate and explain why (e.g., "Citation overlap is unavailable because one paper uses arXiv data").
- Consider resolving both papers via the same provider for comparison purposes (prefer OpenAlex if available).

**Phase**: Address in the paper comparison phase. The normalization layer must exist before the comparison logic.

---

## P9: Search History That Becomes a Performance Liability

**What goes wrong**: Storing full search results (including graph analysis responses with 40+ nodes and edges) in history. Each `GraphAnalysisResponse` can be 50-100KB of JSON. After 100 searches, history consumes 5-10MB of storage. On page load, fetching and deserializing all history blocks the UI.

**Warning signs**:
- History API returns full `GraphAnalysisResponse` objects
- No pagination on the history endpoint
- Frontend loads all history on mount
- History entries include ranked paper lists and graph nodes

**Prevention strategy**:
- Store only the search input (`query`, `paper_id`, `doi`, `title`) and the resolved paper summary (`PaperCard`, not `PaperDetail`) in history. Do not store graph data.
- When the user clicks a history entry, re-fetch the graph analysis (which is cached server-side anyway).
- Paginate the history endpoint (20 entries per page).
- Add a max history limit (e.g., 200 entries) with FIFO eviction.

**Phase**: Address in the search history phase. The data model decision must be made before writing the first line of history code.

---

## P10: Adding Features Without Structured Logging

**What goes wrong**: The backend currently has zero logging (noted in CONCERNS.md). Adding bookmarks, history, comparison, path-finding -- all of which make external API calls and have multi-step logic -- without logging means that when things break in production, the only debug tool is `print()` added ad-hoc and redeployed.

**Warning signs**:
- Feature code has no `logger.info()` or `logger.error()` calls
- Errors are caught and re-raised as `HTTPException` without logging the original traceback
- No correlation ID to trace a request across multiple service calls
- Adding `print()` statements to debug production issues

**Prevention strategy**:
- Add structured logging (Python `logging` with JSON formatter) before adding any new feature. This is a blocking prerequisite.
- Every API request should log: request ID, endpoint, parameters, provider used, latency, and outcome (success/error).
- Every external API call should log: URL, status code, latency, cache hit/miss.
- Every error should log the full traceback at `ERROR` level before converting to `HTTPException`.
- Use `structlog` or a simple JSON formatter for machine-parseable logs.

**Phase**: This is the first thing to address. All subsequent phases depend on observability. Do not add features to a system you cannot debug.

---

## P11: Frontend State Growing Unbounded During Graph Expansion

**What goes wrong**: The `mergeGraphAnalysis` function in `DemoGraphPage.tsx:287-328` rebuilds all maps on every expansion. Each double-click adds another 12 nodes. After 5 expansions, the graph has 80+ nodes and the `nodeMap`, `paperMap`, `edgeMap` grow without bound. ECharts force-directed layout degrades quadratically. The UI becomes sluggish.

**Warning signs**:
- Graph expansion has no upper bound on total nodes
- Each expansion triggers a full re-render of all nodes and edges
- ECharts `force` layout recalculates from scratch on every merge
- No "collapse" or "undo expansion" capability

**Prevention strategy**:
- Cap total graph nodes at a maximum (e.g., 100). After that, either refuse expansion or remove the oldest/lowest-score expansion nodes.
- When merging, recompute community assignments for the full merged graph (currently communities from the expanded subgraph are disjoint from the main graph, leading to duplicate community IDs).
- Add a visual indicator of graph size and warn the user before hitting the cap.
- Consider incremental ECharts layout updates instead of full re-layout on merge.

**Phase**: Address in any phase that touches graph expansion or the graph page. The cap is a one-line guard; the community recomputation is a correctness issue.

---

## P12: API Retry/Circuit-Breaker Without Backoff Coordination

**What goes wrong**: Adding retry with exponential backoff to each HTTP call independently, without considering that a single user request triggers 6-10 API calls (recall.py makes 3 keyword searches, 10 `get_work` calls, cited-by, 8 referenced, author, topic). If arXiv is rate-limiting, all 6+ retries fire in parallel, multiplying the load and making the rate limit worse.

**Warning signs**:
- Retry logic added per-provider method instead of at the HTTP client level
- No coordination between concurrent retries from the same recall request
- Circuit breaker trips for the entire provider when only one endpoint is failing
- Retry count multiplied by parallelism leads to 50+ API calls for a single user request

**Prevention strategy**:
- Implement retry and circuit-breaking at the `httpx.AsyncClient` level (via `httpx` transport or middleware), not per-method. This ensures a single backoff state per provider endpoint.
- Add a concurrency limiter (asyncio Semaphore) for outgoing API calls per provider (e.g., max 3 concurrent requests to arXiv, 5 to OpenAlex).
- When the circuit breaker is open for a provider, fail fast and return partial results where possible (e.g., skip citation recall but still return keyword results).
- Log every retry attempt and circuit state change.
- Consider a request-level timeout that caps total recall time (e.g., 8 seconds), returning whatever results have been gathered so far.

**Phase**: Address in the API retry/circuit-breaker phase. The concurrency limiter and request-level timeout are essential companions to retry logic.

---

## Summary: Phase Priority Mapping

| Phase | Must Address | Why |
|-------|-------------|-----|
| Logging/Reliability (first) | P10, P5, P12 | Cannot build on a system you cannot observe. Event loop blocking and retry coordination are reliability fundamentals. |
| Bookmarks/History | P1, P9 | User model and data model decisions are blocking prerequisites. |
| Citation Export | P7 | Citation accuracy is a trust issue; incomplete data makes it worse. |
| Semantic Search | P2 | Memory and latency must be bounded before enabling the model. |
| Citation Path-Finding | P3, P6 | Provider capability check and protocol abstraction are prerequisites. |
| Paper Comparison | P6, P8 | Provider normalization and cross-source comparison must work before the feature. |
| Schema Changes (any) | P4 | Cache versioning must exist before any Pydantic model changes. |
| Graph Expansion (any) | P11 | Node cap and community recomputation are correctness issues. |

---

*Last updated: 2026-04-20*
