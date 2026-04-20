# Architecture Evolution Plan

## Current State Summary

The system is a single-process FastAPI app with in-memory + pickle TTL cache, a Provider Factory for dual data sources (arXiv / OpenAlex), and a React SPA with ECharts. There is no database, no user concept, and no structured logging.

---

## Proposed Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                         Browser                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │                  React SPA (Vite)                      │  │
│  │  SearchPage │ GraphPage │ BookmarksPage │ CompareView  │  │
│  │  TimelineView │ CitationExport │ HistoryDrawer          │  │
│  └──────────────────────┬─────────────────────────────────┘  │
│                         │ fetch /api/*                        │
│                         │ Header: X-Session-Id                │
│                         │ (Vite proxy :5173→:8000)            │
└─────────────────────────┼────────────────────────────────────┘
                          │
┌─────────────────────────┼────────────────────────────────────┐
│          FastAPI Backend (Uvicorn :8000)                      │
│  ┌──────────────────────┴──────────────────────────────────┐ │
│  │                   API Routes Layer                       │ │
│  │  routes.py (existing)  │  user_routes.py (new)          │ │
│  │                        │  bookmark_routes.py (new)       │ │
│  │                        │  history_routes.py (new)        │ │
│  │                        │  citation_routes.py (new)       │ │
│  │                        │  recommend_routes.py (new)      │ │
│  └──────────────────────┬──────────────────────────────────┘ │
│  ┌──────────────────────┴──────────────────────────────────┐ │
│  │              Session Middleware (new)                     │ │
│  │  Reads X-Session-Id → loads/creates Session object      │ │
│  │  No login, no password. Session = anonymous identity.   │ │
│  └──────────────────────┬──────────────────────────────────┘ │
│  ┌──────────────────────┴──────────────────────────────────┐ │
│  │              Service Layer (existing + new)              │ │
│  │                                                         │ │
│  │  EXISTING:                    NEW:                      │ │
│  │  PaperGraphService            BookmarkService           │ │
│  │  SeedSearchService            HistoryService            │ │
│  │  RecallService                CitationPathService       │ │
│  │  RankingService               RecommendService         │ │
│  │  GraphService                 CitationExportService     │ │
│  │  SemanticService              ResilienceService         │ │
│  └────┬──────────┬──────────┬──────────┬──────────────────┘ │
│       │          │          │          │                      │
│  ┌────┴──────────┴──────────┴──────────┴─────────────────┐  │
│  │            Provider (Factory pattern, unchanged)        │  │
│  │  ┌──────────────┐  ┌───────────────────┐              │  │
│  │  │ ArxivProvider │  │ OpenAlexProvider  │              │  │
│  │  └──────┬───────┘  └────────┬──────────┘              │  │
│  └─────────┼───────────────────┼──────────────────────────┘  │
│            │                   │                              │
│  ┌─────────┴───────────────────┴──────────────────────────┐  │
│  │         Resilience Layer (new, wraps Provider)          │  │
│  │  Retry with exponential backoff │ Circuit breaker       │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │               Persistence Layer (new)                   │  │
│  │  ┌─────────────────────┐  ┌────────────────────────┐   │  │
│  │  │ SQLite via aiosqlite│  │ TTLCache (existing,     │   │  │
│  │  │ (bookmarks, history, │  │  API response cache)    │   │  │
│  │  │  sessions, graphs)  │  │                        │   │  │
│  │  └─────────────────────┘  └────────────────────────┘   │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │             Structured Logging (new)                    │  │
│  │  structlog + JSON output → stderr                       │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
            │                   │
     ┌──────┴──────┐   ┌───────┴──────┐
     │  arXiv API  │   │ OpenAlex API │
     └─────────────┘   └──────────────┘
```

---

## Component Boundaries

### 1. Session Middleware (New)

**Boundary**: Intercepts every inbound HTTP request. Reads `X-Session-Id` from header (or `session_id` cookie). If absent, generates a new UUID, persists a Session row, and injects the session ID into `request.state.session_id`. Downstream services receive the session ID as a string parameter — they never touch HTTP concerns.

**Why not full auth**: The project has no multi-tenancy or security requirements. A session is a lightweight identity for grouping bookmarks and history. It avoids the complexity of password hashing, JWT rotation, and login flows while giving us the grouping primitive we need.

**Session model**:
- `session_id` (UUID string, PK)
- `created_at` (datetime)
- `last_active_at` (datetime) — updated on each request

**Frontend**: On first load, check `localStorage` for `scholar_session_id`. If missing, call `POST /api/sessions` to create one. Send it as `X-Session-Id` header on every subsequent request. No login UI, no logout, no password.

### 2. Persistence Layer — SQLite via aiosqlite (New)

**Boundary**: All user-scoped data (bookmarks, history, sessions) and computed data (cached graph structures for path finding) go through a thin repository layer backed by SQLite. API response caching stays on the existing TTLCache with pickle — those two systems do not overlap.

**Why SQLite**: Zero external dependencies (no Redis, no Postgres), single-file database, ships with Python, supports concurrent reads via WAL mode, sufficient for single-user or small-team deployment. aiosqlite provides async access compatible with FastAPI's async route handlers.

**Schema** (initial):

```sql
-- Sessions
CREATE TABLE sessions (
    session_id  TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    last_active TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Bookmarks
CREATE TABLE bookmarks (
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    paper_id   TEXT NOT NULL,
    title      TEXT NOT NULL DEFAULT '',
    year       INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (session_id, paper_id)
);

-- Search History
CREATE TABLE search_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    query      TEXT NOT NULL,
    paper_id   TEXT,           -- NULL if search yielded no click
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_history_session ON search_history(session_id, created_at DESC);

-- Cached Graphs (for citation path finding across sessions)
CREATE TABLE cached_graphs (
    seed_paper_id TEXT PRIMARY KEY,
    graph_json    TEXT NOT NULL,   -- serialized GraphResponse
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
```

**Migration strategy**: Schema lives in `backend/app/db/schema.sql`. On startup, a `init_db()` function checks `sqlite_master` and creates missing tables. No migration framework needed at this scale — add `ALTER TABLE` statements to schema.sql with guard clauses.

**Repository layer**: Each table gets a thin async repository class in `backend/app/db/repositories/`:
- `SessionRepository` — create, get, touch (update last_active)
- `BookmarkRepository` — add, remove, list (by session), check (exists)
- `HistoryRepository` — add, list (by session, paginated), clear (by session)
- `GraphCacheRepository` — store, get, list_seeds

Repositories receive `aiosqlite.Connection` via dependency injection. A `get_db()` dependency creates a connection per request.

### 3. BookmarkService (New)

**Boundary**: Depends on `BookmarkRepository`. Exposes `add_bookmark(session_id, paper_id, metadata)`, `remove_bookmark(session_id, paper_id)`, `list_bookmarks(session_id)`, `is_bookmarked(session_id, paper_id)`. Does not depend on Provider or other services.

**API endpoints**:
- `GET /api/bookmarks` — list all bookmarks for session
- `POST /api/bookmarks/{paper_id}` — add bookmark (idempotent)
- `DELETE /api/bookmarks/{paper_id}` — remove bookmark

### 4. HistoryService (New)

**Boundary**: Depends on `HistoryRepository`. Exposes `record_search(session_id, query, paper_id?)`, `list_history(session_id, limit)`, `clear_history(session_id)`. Called from existing routes as a side effect — when `search_papers` or `resolve_paper` is called, the route also calls `history_service.record_search()`.

**API endpoints**:
- `GET /api/history` — list recent searches (paginated)
- `DELETE /api/history` — clear all history for session

### 5. CitationPathService (New)

**Boundary**: Depends on `GraphService` (existing) and `GraphCacheRepository`. Exposes `find_path(from_paper_id, to_paper_id) -> list[PaperCard]`. Internally: load or build graph for both papers, merge into a single NetworkX digraph, run BFS/shortest_path.

**Data flow**:
1. Receive `from_id` and `to_id`
2. Check `GraphCacheRepository` for existing graphs seeded from each
3. If missing, call `PaperGraphService.get_graph()` to build and cache
4. Merge both graphs into one NetworkX DiGraph
5. Run `nx.shortest_path()` on the directed graph (citation edges)
6. Return ordered list of `PaperCard` along the path, or 404 if no path

**Constraint**: Citation paths only work with OpenAlex (arXiv has no citation data). The service should return a clear error when the data source is arXiv.

**API endpoint**:
- `GET /api/citation-path?from={id}&to={id}` — returns path or 404

### 6. RecommendService (New)

**Boundary**: Depends on `BookmarkRepository`, `HistoryRepository`, `RecallService` (existing), and `RankingService` (existing). Exposes `get_recommendations(session_id, limit) -> list[PaperCard]`.

**Algorithm** (simple, no ML training loop):
1. Collect paper IDs from user's bookmarks + recent history (last 20)
2. For each collected paper, call `RecallService.recall()` with small k
3. Deduplicate, remove already-bookmarked papers
4. Re-rank with `RankingService` using a boost for papers that appear across multiple seed results
5. Return top-N

**API endpoint**:
- `GET /api/recommendations?limit=10` — recommended papers

### 7. CitationExportService (New)

**Boundary**: Pure transformation service. Depends on nothing external. Takes a `PaperDetail` object and a format string, returns a formatted citation string. Stateless.

**Supported formats**: BibTeX, APA, MLA.

**API endpoint**:
- `GET /api/papers/{paper_id}/export?format=bibtex|apa|mla` — returns plain text citation

### 8. ResilienceService (New)

**Boundary**: Wraps the Provider layer. Implements retry with exponential backoff and circuit breaker per provider. Transparent to existing services — `PaperGraphService` calls provider through the same interface, but the provider calls are now wrapped.

**Implementation**: Decorator or wrapper class around each Provider's HTTP methods. Configurable via Settings:
- `SCHOLAR_RETRY_MAX_ATTEMPTS` (default: 3)
- `SCHOLAR_RETRY_BACKOFF_BASE` (default: 1.0 seconds)
- `SCHOLAR_CIRCUIT_BREAKER_THRESHOLD` (default: 5 failures)
- `SCHOLAR_CIRCUIT_BREAKER_RESET_TIMEOUT` (default: 60 seconds)

### 9. Structured Logging (New)

**Boundary**: Cross-cutting. Replaces all `print()` / silent failures with `structlog` calls. Middleware adds `request_id`, `session_id`, `method`, `path` to every log entry. Output as JSON to stderr for local development readability.

**Implementation**:
- `structlog` with `JSONRenderer` for production, `ConsoleRenderer` for dev
- FastAPI middleware logs request entry/exit with duration and status
- Services use `structlog.get_logger()` — log at `info` for normal flow, `warning` for retries, `error` for provider failures

---

## Data Flow

### Existing Flow (Unchanged)

```
User query → parseFreeformPaperInput()
  → /api/papers/resolve or /api/papers/search
  → PaperGraphService → Provider → arXiv/OpenAlex
  → TTLCache (hit/miss) → Response
```

### New Flow: Bookmarks

```
User clicks "Bookmark" on PaperCard
  → POST /api/bookmarks/{paper_id}
  → SessionMiddleware injects session_id
  → BookmarkService.add_bookmark(session_id, paper_id, metadata)
  → BookmarkRepository → SQLite INSERT
  → 201 Created

User opens BookmarksPage
  → GET /api/bookmarks
  → BookmarkService.list_bookmarks(session_id)
  → BookmarkRepository → SQLite SELECT
  → list[BookmarkResponse]
```

### New Flow: Search History

```
User searches for a paper
  → GET /api/papers/search?q=...
  → [existing] PaperGraphService.search_papers(q)
  → [NEW SIDE EFFECT] HistoryService.record_search(session_id, q)
  → HistoryRepository → SQLite INSERT
  → Response (unchanged)

User opens HistoryDrawer
  → GET /api/history
  → HistoryService.list_history(session_id)
  → list[HistoryEntry]
```

### New Flow: Citation Path

```
User enters two paper IDs in CitationPathView
  → GET /api/citation-path?from=A&to=B
  → CitationPathService.find_path(A, B)
    → GraphCacheRepository.get(A) → miss → PaperGraphService.get_graph(A) → cache
    → GraphCacheRepository.get(B) → miss → PaperGraphService.get_graph(B) → cache
    → Merge both graphs into single NetworkX DiGraph
    → nx.shortest_path(digraph, A, B)
  → list[PaperCard] along path, or 404
```

### New Flow: Recommendations

```
User visits Recommendations panel
  → GET /api/recommendations?limit=10
  → RecommendService.get_recommendations(session_id)
    → BookmarkRepository.list(session_id) → paper IDs
    → HistoryRepository.recent(session_id, 20) → paper IDs
    → For each seed: RecallService.recall(seed, k=5) → candidates
    → Deduplicate, remove already-bookmarked
    → RankingService.rank(candidates) with cross-seed boost
  → list[PaperCard]
```

### New Flow: Resilience Wrapping

```
Any Provider call
  → ResilienceService.wrap(provider_method)
    → Circuit breaker check (open → immediate 503)
    → Retry loop (attempt 1..N with exponential backoff)
    → On success: reset circuit breaker
    → On failure: increment failure counter, log warning
  → Provider result or exception
```

---

## User Concept Without Full Auth

### Design: Anonymous Sessions

The system uses **stateless session tokens** — UUIDs stored in the browser's `localStorage`. There are no passwords, no login, no registration, no JWTs.

| Aspect | Decision |
|--------|----------|
| Identity | UUID session ID, generated client-side or server-side on first visit |
| Storage | `localStorage.scholar_session_id` on frontend; `sessions` table in SQLite on backend |
| Transmission | `X-Session-Id` HTTP header on every request |
| Expiry | Sessions with `last_active_at` older than 90 days are pruned by a startup job |
| Multi-device | Each device gets its own session. No cross-device sync (out of scope). |
| Abuse potential | Minimal — no write-shared resources, rate limiting is per-IP not per-session |

**Why this works**: Bookmarks and history are inherently personal-but-not-sensitive. There is no private data (no user email, no passwords). If someone guesses a session UUID, the worst case is they see your reading list. For a local-dev or small-team tool, this is acceptable. If the project ever needs real auth, replace the session middleware with an auth middleware — the service layer is already session-aware via string IDs.

---

## Build Order (Dependencies Between Components)

Components must be built in this order because of hard dependencies:

```
Phase 0: Infrastructure (no feature dependencies, everything else depends on these)
  ├── Structured Logging          ← no deps, enables debugging all subsequent work
  ├── SQLite + Repository Layer   ← BookmarkService, HistoryService, CitationPathService all need it
  └── Session Middleware          ← BookmarkService, HistoryService need session_id

Phase 1: Core Persistence Features (depend on Phase 0)
  ├── BookmarkService + API       ← depends on SQLite repos + session middleware
  ├── HistoryService + API        ← depends on SQLite repos + session middleware
  └── CitationExportService + API ← depends on nothing (pure transform), but grouped here

Phase 2: Graph Intelligence (depends on Phase 1 indirectly for GraphCacheRepository)
  ├── Resilience Layer            ← wraps Provider, no feature deps but touches core
  ├── GraphCacheRepository        ← needs SQLite from Phase 0
  └── CitationPathService + API   ← depends on GraphService + GraphCacheRepository

Phase 3: Smart Features (depends on Phase 1 + Phase 2)
  ├── RecommendService + API      ← depends on BookmarkRepository, HistoryRepository, RecallService
  ├── Paper Comparison UI         ← frontend-only, uses existing /api/papers/{id} endpoints
  └── Timeline Visualization      ← frontend-only, uses existing GraphResponse data

Phase 4: Frontend Integration (depends on Phase 1-3 APIs)
  ├── BookmarksPage + UI controls ← calls /api/bookmarks
  ├── HistoryDrawer               ← calls /api/history
  ├── CitationPathView            ← calls /api/citation-path
  ├── RecommendationsPanel        ← calls /api/recommendations
  └── Export button on PaperDetail ← calls /api/papers/{id}/export
```

### Dependency Rationale

- **Logging first**: Without structured logging, debugging the SQLite layer, session middleware, and resilience wrapper is unnecessarily painful. Logging has zero runtime dependencies and takes minimal effort.
- **SQLite before services**: All three user-facing features (bookmarks, history, citation path) need the database. Building the schema + repositories first means services can be developed against real storage immediately.
- **Session middleware before bookmarks/history**: These services need a `session_id` to scope data. The middleware is what provides it.
- **Resilience layer early but after SQLite**: It wraps the Provider, which is a core dependency. Placing it in Phase 2 means Phase 1 features still work (just without retries), and the resilience layer can be tested against already-working endpoints.
- **CitationPath after GraphCache**: Path finding requires loading large graphs. The `GraphCacheRepository` avoids rebuilding the same graph repeatedly. Without it, path finding is too slow to be useful.
- **Recommendations last among backend features**: It depends on both bookmarks and history (to know what the user has seen) and on RecallService (to find candidates). It cannot function without Phase 1 data.

---

## New Directory Structure

```
backend/app/
├── api/
│   ├── routes.py              # existing (add history side-effects)
│   ├── bookmark_routes.py     # new
│   ├── history_routes.py      # new
│   ├── citation_routes.py     # new
│   └── recommend_routes.py    # new
├── core/
│   ├── cache.py               # existing (unchanged)
│   ├── config.py              # existing (add resilience + logging settings)
│   ├── logging.py             # new — structlog configuration
│   └── middleware.py           # new — session middleware
├── db/                        # new
│   ├── __init__.py
│   ├── database.py            # aiosqlite connection factory + init_db
│   ├── schema.sql             # DDL
│   └── repositories/
│       ├── __init__.py
│       ├── session_repo.py
│       ├── bookmark_repo.py
│       ├── history_repo.py
│       └── graph_cache_repo.py
├── models/
│   ├── schemas.py             # existing (add Bookmark, History, CitationPath schemas)
│   └── user_schemas.py        # new — session, bookmark, history response models
├── provider/                  # existing (unchanged)
├── services/
│   ├── paper_graph.py         # existing
│   ├── seed_search.py         # existing
│   ├── recall.py              # existing
│   ├── ranking.py             # existing
│   ├── graph.py               # existing
│   ├── semantic.py            # existing
│   ├── bookmark_service.py    # new
│   ├── history_service.py     # new
│   ├── citation_path_service.py # new
│   ├── citation_export_service.py # new
│   ├── recommend_service.py   # new
│   └── resilience.py          # new — retry + circuit breaker wrapper
└── main.py                    # existing (register new routers + middleware)
```

---

## Key Decisions

| Decision | Rationale | Tradeoff |
|----------|-----------|----------|
| SQLite over Postgres | Zero ops, single-file, ships with Python, WAL mode handles concurrent reads | Not suitable for high-write concurrency; single-writer limitation. Acceptable for this scale. |
| Anonymous sessions over JWT auth | No passwords, no login flow, minimal UX friction | Session IDs are bearer tokens — anyone with the ID can read bookmarks. Acceptable for non-sensitive data. |
| aiosqlite over SQLAlchemy | Lighter weight, closer to SQL, no ORM learning curve | More boilerplate for complex queries. Acceptable given the simple schema. |
| GraphCacheRepository over in-memory graph store | Persisted across restarts, shared between requests | Slightly slower than in-memory. Mitigated by SQLite read speed for small graphs. |
| Structlog over stdlib logging | Structured JSON output, easy to grep, supports context binding | One more dependency. structlog is mature and widely used in the Python ecosystem. |
| RecommendService as aggregation (not ML model) | Uses existing RecallService + RankingService, no training data needed | Lower recommendation quality than a trained model. Can upgrade later without API changes. |
| Resilience as wrapper (not provider change) | Doesn't modify existing Provider code, can be removed/adjusted independently | Adds one indirection layer. Minimal performance cost. |
| Citation export as pure function | Stateless, testable, no I/O dependency | Needs PaperDetail as input (caller must fetch it first). |

---

## What Does NOT Change

- **Provider Factory pattern** — unchanged. Resilience wraps the factory output; it does not replace the factory.
- **TTLCache** — unchanged. It caches API responses. SQLite stores user data and graph cache. These are separate concerns.
- **Existing API routes** — unchanged signatures. History recording is added as a side-effect call within the route handler, not as middleware, to keep it explicit.
- **Frontend state management** — still component-local `useState`. Bookmarks and history add new pages/drawers, not new global state.
- **Pydantic models** — extended, not replaced. New models added in `user_schemas.py`; existing `schemas.py` untouched.
