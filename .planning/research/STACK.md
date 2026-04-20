# Stack Additions for v1 Features

This document prescribes every new library and stack choice required to implement the v1 feature set defined in PROJECT.md. It covers the *why* for each choice, explicit *what not to use* decisions, and confidence levels. Existing stack choices (FastAPI, React, ECharts, NetworkX, httpx, pydantic, pickle TTL cache) are not re-evaluated unless a v1 feature forces a change.

---

## Current Stack (Unchanged)

| Layer | Existing | Version | Notes |
|-------|----------|---------|-------|
| Backend framework | FastAPI | 0.115.0 | Keep. No reason to upgrade during feature work. |
| ASGI server | uvicorn[standard] | 0.30.6 | Keep. |
| HTTP client | httpx | 0.27.2 | Keep. Retry logic wraps this, does not replace it. |
| Data validation | pydantic / pydantic-settings | 2.9.2 / 2.5.2 | Keep. New schemas extend existing ones. |
| Graph algorithms | NetworkX | 3.4.1 | Keep. Citation path finding uses `nx.shortest_path`. |
| Semantic (optional) | sentence-transformers | (lazy import) | Keep. Enhancement only adds guards, not a library change. |
| Frontend framework | React | 18.3.1 | Keep. |
| Frontend routing | react-router-dom | 6.30.1 | Keep. |
| Frontend charts | echarts / echarts-for-react | 5.5.1 / 3.0.2 | Keep. Timeline uses existing ECharts. |
| Frontend icons | lucide-react | 1.8.0 | Keep. New icons available from same package. |
| Build | Vite / TypeScript | 4.5.5 / 5.4.5 | Keep. |

---

## New Backend Libraries

### 1. aiosqlite >= 0.20.0 -- Persistent Storage

**What it does**: Async wrapper around Python's built-in `sqlite3` module. Provides `aiosqlite.connect()` that returns an async context manager compatible with FastAPI's async route handlers.

**Why this and not the alternative**:
- **Not SQLAlchemy / Tortoise ORM**: The schema is 4 tables with no joins more complex than `WHERE session_id = ?`. An ORM adds import overhead, learning curve, and abstraction that obscures the trivial queries. aiosqlite lets us write the SQL directly, which is faster to implement and easier to audit for a schema this small. If the project ever migrates to Postgres (v2+), the repository layer abstracts the switch -- the service layer never sees raw SQL.
- **Not plain sqlite3**: All route handlers are async. Using synchronous `sqlite3` would block the event loop (see PITFALLS.md P5). `aiosqlite` runs sqlite3 operations in a thread pool, matching the existing async architecture.
- **Not Redis**: The project constraints explicitly state "no Redis." Redis adds an external process dependency and is overkill for structured relational data (bookmarks, history, sessions). SQLite with WAL mode handles concurrent reads well for single-user or small-team deployment.

**Confidence**: HIGH. aiosqlite is mature, lightweight (one dependency), and the standard choice for async SQLite in FastAPI projects.

**New requirements.txt line**: `aiosqlite>=0.20.0`

---

### 2. structlog >= 24.4.0 -- Structured Logging

**What it does**: Structured logging library that outputs JSON-serializable log entries. Supports context binding (request_id, session_id, provider) that propagates through a request's entire call chain.

**Why this and not the alternative**:
- **Not stdlib `logging` with JSONFormatter**: Python's `logging` module can output JSON with a custom formatter, but it lacks native context binding. Every log call would need to manually pass request_id, session_id, etc. `structlog` binds context once per request (in middleware) and every subsequent `log.info()` automatically includes it. This reduces boilerplate and eliminates the "forgot to log session_id" class of bugs.
- **Not loguru**: loguru is simpler to configure but its context management is weaker (no native bound logger pattern). structlog's `bound_loggers` are the idiomatic way to add per-request context in ASGI middleware. structlog also has a well-documented stdlib integration layer that lets you capture logs from third-party libraries (httpx, uvicorn) in the same structured format.
- **Not adding logging incrementally with print()**: PITFALLS.md P10 is explicit: zero logging plus new features equals un-debuggable system. structlog is the first thing to install.

**Configuration**:
- Dev mode: `ConsoleRenderer` (human-readable, colored)
- Production mode: `JSONRenderer` (machine-parseable, grep-friendly)
- Middleware: Binds `request_id`, `session_id`, `method`, `path` on every inbound request

**Confidence**: HIGH. structlog is the de facto standard for structured logging in Python. Version 24.4.0+ supports native asyncio integration.

**New requirements.txt line**: `structlog>=24.4.0`

---

### 3. tenacity >= 8.5.0 -- API Retry with Exponential Backoff

**What it does**: Retry decorator with configurable stop conditions, wait strategies (exponential backoff, jitter), and retry-on-exception filters. Works with both sync and async callables.

**Why this and not the alternative**:
- **Not hand-rolled retry loop**: Writing retry logic manually leads to subtle bugs (forgetting jitter causes thundering herd, forgetting to log retry attempts, inconsistent backoff calculations). tenacity is a battle-tested 500-line library that handles all edge cases.
- **Not httpx-transport-level retry**: httpx has no built-in retry transport (unlike requests' `HTTPAdapter`). A custom httpx transport is possible but reinvents tenacity's features with less configurability. tenacity wraps the provider method calls, which is cleaner than modifying the HTTP transport layer.
- **Not backoff library**: `backoff` is a valid alternative with similar features. tenacity has a slightly more Pythonic API (decorator-based configuration with `stop=`, `wait=`, `retry=` params) and better integration with structlog (tenacity's `before_sleep` hook can log retry attempts via the bound logger).

**Implementation note** (from PITFALLS.md P12): Retry must be applied at the provider method level, not at the httpx client level, because a single user request triggers 6-10 API calls via `RecallService`. A concurrency limiter (`asyncio.Semaphore`) must accompany the retry logic to prevent parallel retries from amplifying rate limits.

**Configuration** (via Settings):
```
SCHOLAR_RETRY_MAX_ATTEMPTS=3
SCHOLAR_RETRY_BACKOFF_BASE=1.0   # seconds
SCHOLAR_RETRY_MAX_BACKOFF=10.0   # seconds cap
```

**Confidence**: HIGH. tenacity is widely adopted and well-maintained.

**New requirements.txt line**: `tenacity>=8.5.0`

---

### 4. No External Circuit-Breaker Library -- Implement Inline

**What**: A simple circuit breaker class (~80 lines) in `backend/app/services/resilience.py`. Tracks consecutive failure count per provider, opens the circuit after a threshold, and resets after a cooldown.

**Why no library**:
- **Not pybreaker**: `pybreaker` is the main Python circuit-breaker library, but it is designed for synchronous code and has not had a meaningful update since 2020. Integrating it with async httpx calls requires wrapping every call in `asyncio.to_thread`, which adds complexity without benefit.
- **Not circuitbreaker library**: The `circuitbreaker` package has async support but its API is decorator-only, making it hard to inspect circuit state programmatically (needed for logging and partial-result fallback per PITFALLS.md P12).
- **Inline implementation rationale**: The circuit breaker logic for this project is trivially simple -- a per-provider counter with open/half-open/closed states. The two external libraries combined add ~200KB of code for what we can implement in ~80 lines that are perfectly tailored to our async needs and can log state changes directly through structlog.

**Circuit breaker behavior**:
- Closed: Normal operation. Increment failure counter on exceptions.
- Open (>5 consecutive failures): Immediately raise `ProviderUnavailableError` without calling the API. Log at WARNING.
- Half-open (after 60s cooldown): Allow one request. If it succeeds, close the circuit. If it fails, stay open.

**Confidence**: MEDIUM-HIGH. The logic is straightforward but hand-rolled concurrency primitives need careful testing. The tradeoff of simplicity vs. library dependency is acceptable because the behavior is small and well-defined.

**No new dependency** -- pure Python in `resilience.py`.

---

### 5. No New Citation Export Library -- Implement Inline

**What**: BibTeX, APA, and MLA formatters as pure functions in `backend/app/services/citation_export_service.py`. Each format is ~40-60 lines of string formatting using data from `PaperDetail`.

**Why no library**:
- **Not citeproc-py / citeproc-py-styles**: These are powerful but massive overkill. They implement the full CSL (Citation Style Language) processor with 8000+ lines of style definitions. Our use case is three fixed formats with known field mappings. The CSL processor would need a CSL-JSON input format that we would have to construct from our Pydantic models -- adding a translation layer to use a library that is too general for our needs.
- **Not python-bibtex / bibtexparser**: These parse BibTeX, they do not generate it. Our need is generation, not parsing.
- **Inline rationale**: BibTeX format is a string template with ~12 fields. APA and MLA are sentence-formatting rules with well-documented specifications. Implementing these as pure functions avoids an external dependency, makes the output trivially testable, and lets us emit arXiv-specific citation format (with `eprint` and `archiveprefix` fields) rather than forcing arXiv papers into journal-article format (see PITFALLS.md P7).

**Data prerequisite** (from PITFALLS.md P7): The `PaperDetail` schema must be extended with citation-specific fields (`volume`, `issue`, `pages`, `publisher`) for OpenAlex papers. arXiv papers use the existing `doi` and `sourceUrl` fields for `@misc`-style entries. This is a schema change, not a library addition.

**Confidence**: HIGH. String formatting is trivial. The real risk is incomplete data (P7), not formatting logic.

**No new dependency** -- pure Python.

---

## New Frontend Libraries

### 6. @dnd-kit/core >= 6.1.0 + @dnd-kit/sortable >= 8.0.0 -- Paper Comparison Drag-and-Drop

**What it does**: Lightweight, accessible drag-and-drop toolkit for React. Used in the Paper Comparison UI to let users drag two papers into a comparison panel from the paper list or bookmarks.

**Why this and not the alternative**:
- **Not react-beautiful-dnd**: Deprecated. The maintainer (Atlassian) archived the project in 2023. No maintenance, no React 18 strict mode support, no future bug fixes.
- **Not HTML5 native drag-and-drop**: The native HTML5 DnD API has severe accessibility issues, inconsistent cross-browser behavior (especially in Firefox), and no touch-device support. @dnd-kit handles all of these.
- **Not building comparison without drag**: The comparison UI could use a simpler two-dropdown selector instead of drag-and-drop. However, drag-and-drop is more natural for the workflow (drag from search results or bookmarks into comparison slots) and @dnd-kit is small (~12KB gzipped). If drag-and-drop proves too complex for v1, the comparison UI can fall back to a dropdown pattern -- @dnd-kit is not a hard dependency for the feature to function.

**Confidence**: MEDIUM. The comparison UI design is not finalized. If the UX settles on a dropdown-based selector, this library can be dropped. Adding it as a tentative dependency.

**New package.json dependency**: `@dnd-kit/core@^6.1.0`, `@dnd-kit/sortable@^8.0.0`

---

### 7. No New State Management Library -- Keep useState + Context

**What**: Continue using React's built-in `useState` and `useReducer` for component-local state. Introduce React Context only for cross-component state that truly needs it (session ID, bookmark count).

**Why no library**:
- **Not Zustand / Jotai / Recoil**: The frontend currently has 4 components and 2 pages. Adding bookmarks and history introduces at most 3-4 new pages and a shared session context. This is well within React Context's capability. A state management library adds bundle size, API surface, and abstraction that is not justified by the complexity.
- **Not Redux**: Grossly over-engineered for this scale. The project has no complex derived state, no time-travel debugging needs, and no middleware requirements.
- **Not MobX**: Adds observable magic that makes debugging harder without providing value over simple Context + useState.

**Session context pattern**: One new `SessionContext` provider at the app root that stores `sessionId` (from localStorage) and `bookmarkCount` (for badge display). All other state stays component-local.

**Confidence**: HIGH. The current codebase already avoids global state. The PROJECT.md explicitly notes "frontend URL params as cross-page state" as a key decision.

**No new dependency** -- pure React.

---

### 8. No New HTTP Client Library -- Keep fetch API

**What**: Continue using the native `fetch` API for all backend communication, as currently implemented in `frontend/src/api/client.ts`.

**Why no library**:
- **Not axios**: The project has a working fetch-based client with error handling. axios adds ~13KB gzipped, brings its own interceptor pattern (which we do not need), and its request/response type system is less precise than fetch + TypeScript generics (which we already use).
- **Not ky / got (browser)**: These are fetch wrappers that add retry, timeout, and hooks. However, retry logic belongs on the backend (tenacity), not the frontend. Frontend retries on transient failures can be handled with a simple retry wrapper in `client.ts` (~20 lines) rather than a library.
- **Rationale**: The frontend is a thin client. It calls the backend API and displays results. There is no need for request deduplication, caching, or complex interceptor chains that would justify a library.

**Addition to client.ts**: A session header interceptor that adds `X-Session-Id` to every request. This is a 3-line addition to the existing `request()` function, not a new library.

**Confidence**: HIGH. fetch is sufficient and already working.

**No new dependency**.

---

### 9. No New CSS/UI Framework -- Keep Hand-Written CSS

**What**: Continue using the hand-written `styles.css` approach. Add new component styles in the same file or in co-located CSS files.

**Why no library**:
- **Not Tailwind CSS**: Would require a full migration of the existing styles, a build configuration change, and adds a utility-class paradigm that is inconsistent with the existing semantic-class CSS. Not worth the migration cost for v1 feature additions.
- **Not shadcn/ui or Radix**: Adds a component library with its own design system that would clash with the existing custom UI. The project already has lucide-react for icons and a consistent visual language.
- **Not styled-components / emotion**: CSS-in-JS adds runtime overhead and a paradigm shift for 4 existing components. Not justified.
- **Rationale**: The existing UI is small (4 components, 2 pages) and has a consistent style. New features (bookmarks panel, history drawer, comparison view, timeline chart) can follow the same pattern. If the UI grows significantly in v2, a CSS framework migration can be considered then.

**Confidence**: HIGH. Consistency with existing approach outweighs the marginal benefit of a CSS framework at this scale.

**No new dependency**.

---

## Library Choices by Feature

| Feature | New Library | Also Needed | Why |
|---------|------------|-------------|-----|
| Structured Logging | structlog >= 24.4.0 | -- | Context binding, JSON output, stdlib integration |
| API Retry | tenacity >= 8.5.0 | asyncio.Semaphore for concurrency | Exponential backoff with jitter, async-native |
| Circuit Breaker | None (inline) | -- | Too simple for a library; pybreaker is sync-only |
| Persistent Storage | aiosqlite >= 0.20.0 | Schema in schema.sql | Async SQLite for bookmarks, history, sessions, graph cache |
| Citation Export | None (inline) | PaperDetail schema extension | Three format templates; CSL processor is overkill |
| Paper Bookmarks | aiosqlite (shared) | Session middleware, BookmarkRepository | Server-side persistence via SQLite |
| Search History | aiosqlite (shared) | Session middleware, HistoryRepository | Server-side persistence via SQLite |
| Paper Comparison | @dnd-kit/core + sortable (tentative) | Comparison endpoint or frontend-only | Drag-and-drop for comparison slots; may use dropdowns instead |
| Smart Recommendations | None (uses existing RecallService + RankingService) | BookmarkRepository, HistoryRepository | Aggregation logic, no new library |
| Paper Timeline | None (ECharts bar/axis chart) | ECharts timeline configuration | ECharts already in stack; timeline is a chart config, not a new library |
| Citation Path Finding | None (uses existing NetworkX) | GraphCacheRepository, provider capability check | `nx.shortest_path()` on merged directed graph |
| Semantic Enhancement | None (sentence-transformers already lazy-imported) | Cache eviction, batch chunking, retry-on-fail | Guards around existing code, not a library change |
| Session Middleware | None (FastAPI middleware) | UUID generation (stdlib) | ~40 lines of middleware; no library needed |

---

## What NOT to Use (And Why)

| Library / Approach | Why Not |
|-------------------|---------|
| SQLAlchemy / Tortoise ORM | Schema is 4 trivial tables. ORM adds abstraction that obscures simple queries. Repository pattern provides the same decoupling without ORM overhead. |
| Redis | Project constraint: "no Redis." SQLite with WAL handles the workload. Redis is overkill for single-machine deployment with no pub/sub or streaming needs. |
| PostgreSQL | Zero-ops requirement. SQLite is file-based, needs no server process, and handles concurrent reads via WAL. Migration path exists if scale demands it later. |
| pybreaker | Sync-only API. Would need `asyncio.to_thread` wrapping. Inline implementation is simpler and async-native. |
| citeproc-py | Full CSL processor for three output formats. Adds 8000+ lines of style definitions for a use case that needs three fixed templates. |
| loguru | Weaker context binding than structlog. structlog's `bound_loggers` are the idiomatic per-request context pattern in ASGI middleware. |
| backoff | Valid alternative to tenacity but tenacity has better structlog integration via `before_sleep` hook and a more declarative configuration API. |
| axios | fetch is already working. axios adds bundle size without solving a problem we have. Session header injection is 3 lines on fetch. |
| Tailwind CSS | Full migration required. Inconsistent with existing semantic CSS. Not justified for v1 scale. |
| Zustand / Jotai / Redux | React Context + useState handles the state complexity. No derived state, no middleware, no time-travel needs. |
| react-beautiful-dnd | Deprecated and archived by Atlassian. No React 18 strict mode support. |
| celery / dramatiq | No background job requirements in v1. All features are request-response. If async processing is needed later, FastAPI's `BackgroundTasks` suffices. |
| Alembic | Schema is simple enough for manual SQL migrations with guard clauses. A migration framework adds configuration overhead without benefit at 4 tables. If schema grows complex in v2, Alembic can be added then. |

---

## Updated requirements.txt (Complete)

```
# Existing (unchanged)
fastapi==0.115.0
uvicorn[standard]==0.30.6
httpx==0.27.2
pydantic==2.9.2
pydantic-settings==2.5.2
networkx==3.4.1
pytest==8.3.3
pytest-asyncio==0.24.0

# New for v1
aiosqlite>=0.20.0         # Persistent storage (bookmarks, history, sessions, graph cache)
structlog>=24.4.0         # Structured logging with context binding
tenacity>=8.5.0           # API retry with exponential backoff and jitter
```

---

## Updated package.json Dependencies (Additions Only)

```json
{
  "dependencies": {
    "@dnd-kit/core": "^6.1.0",
    "@dnd-kit/sortable": "^8.0.0"
  }
}
```

Note: @dnd-kit is tentative. If the paper comparison UX settles on a dropdown-based selector instead of drag-and-drop, omit these packages.

---

## Cache Versioning (Not a Library -- A Pattern)

From PITFALLS.md P4: The pickle-based TTL cache will break when Pydantic schemas change. The fix is a `CACHE_VERSION` constant in `config.py` that is included in the cache key hash. When schemas change, bump the version to invalidate all stale entries.

This is a code change, not a library addition. Listed here because it affects the persistence architecture and must be implemented before any feature that modifies `PaperDetail` or adds new Pydantic models.

**Implementation**: Add `cache_version: int = 2` to `Settings`. In `TTLCache.set()`, prepend the version to the key before hashing. When v1 features extend schemas, bump to version 3.

---

## Confidence Summary

| Decision | Confidence | Risk | Mitigation |
|----------|-----------|------|------------|
| aiosqlite for persistence | HIGH | WAL mode write contention under high concurrency | Unlikely at project scale; migrate to Postgres if it occurs |
| structlog for logging | HIGH | Learning curve for structlog's configuration API | Well-documented; use recipe from structlog docs for FastAPI |
| tenacity for retry | HIGH | Retry amplification if not paired with concurrency limiter | Must ship with asyncio.Semaphore (see PITFALLS P12) |
| Inline circuit breaker | MEDIUM-HIGH | Hand-rolled concurrency primitive may have edge cases | Thorough unit tests for all three states; log every state change |
| Inline citation export | HIGH | Incomplete citation data for arXiv papers | Use arXiv-specific `@misc` format; test with reference managers |
| @dnd-kit for comparison | MEDIUM | UX design not finalized; may not need drag-and-drop | Drop the dependency if dropdowns are used instead |
| No state management library | HIGH | State complexity may grow beyond Context's comfort zone | Add Zustand in v2 if needed; Context is sufficient for v1 |
| No CSS framework | HIGH | New components may diverge in style | Code review for style consistency; consider Tailwind in v2 |
| No ORM | HIGH | SQL boilerplate in repositories | Repository pattern contains the SQL; migration to ORM is possible later |

---

*Last updated: 2026-04-20*
*Informed by: PROJECT.md, ARCHITECTURE.md, FEATURES.md, PITFALLS.md, and full codebase analysis*
