# Phase 2: User Data Foundation - Research

**Phase:** 02-user-data-foundation
**Date:** 2026-04-21

## Executive Summary

Phase 2 adds SQLite persistence, anonymous sessions, bookmarks, and search history to ScholarNet. The codebase is purely async (httpx AsyncClient, FastAPI async handlers) with no existing database layer. The natural fit is `aiosqlite` for async SQLite access, following the project's "no ORM" convention. Key integration points are the existing `StructuredLoggingMiddleware` (already extracts X-Session-Id) and `main.py` (needs lifespan event for DB init).

## Technical Landscape

### SQLite + aiosqlite in FastAPI

- **aiosqlite** wraps sqlite3 with async/await. Single dependency, no ORM overhead.
- Connection lifecycle: open on startup, close on shutdown via FastAPI `lifespan` context manager.
- SQLite is file-based — default path `.data/scholar.db` (consistent with `.cache/` pattern already in project).
- WAL mode recommended for concurrent reads while writes are serialized.

### Session Model

- Frontend generates UUID v4, stores in localStorage, sends as `X-Session-Id` header.
- Middleware already validates UUID format in `StructuredLoggingMiddleware` (line 24: `UUID_RE.match`).
- Backend creates session record on first request with unknown session_id — lazy creation pattern.
- No expiry, no auth — perpetual anonymous sessions.

### Schema Design

**sessions table:**
- `session_id TEXT PRIMARY KEY` — UUID string
- `created_at TEXT NOT NULL` — ISO 8601 timestamp
- No expiry column needed (perpetual sessions)

**bookmarks table:**
- `session_id TEXT NOT NULL` — FK to sessions
- `paper_id TEXT NOT NULL` — provider-specific paper ID
- `created_at TEXT NOT NULL` — when bookmarked
- `UNIQUE(session_id, paper_id)` — one bookmark per paper per session
- No paper metadata stored — looked up from provider on read (per D-06)

**search_history table:**
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `session_id TEXT NOT NULL` — FK to sessions
- `query TEXT NOT NULL` — original query text
- `normalized_query TEXT NOT NULL` — lowercase, trimmed for dedup
- `result_count INTEGER DEFAULT 0` — number of results
- `created_at TEXT NOT NULL` — ISO 8601 timestamp
- Index on `(session_id, normalized_query, date(created_at))` for dedup lookup

### Migration Strategy

- Version table `_schema_version` tracks current version number.
- SQL migration scripts numbered sequentially: `001_init.sql`, `002_*.sql`.
- On startup, compare current version vs available scripts, run missing ones in transaction.
- No ORM migration tool needed — raw SQL scripts match project style.

### FastAPI Lifespan Pattern

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: init database
    db = await Database.connect(settings.database_path)
    app.state.db = db
    yield
    # Shutdown: close database
    await db.close()
```

### Async Database Service Pattern

Following existing service pattern (`PaperGraphService` with `@lru_cache` + `Depends()`):

```python
class Database:
    def __init__(self, db_path: Path):
        self._db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None: ...
    async def close(self) -> None: ...

class BookmarkService:
    def __init__(self, db: Database): ...

class SearchHistoryService:
    def __init__(self, db: Database): ...
```

### Frontend Integration

- **API client** (`frontend/src/api/client.ts`): Add session header to all requests, add bookmark/history API calls.
- **New pages/components**: Bookmark list page, search history component (could be sidebar or separate page).
- **Session init**: On first load, check localStorage for session UUID, generate if missing, attach to all fetch calls.
- **Bookmark toggle**: Icon button on PaperCard/PaperDetail, calls toggle API.
- **History**: Auto-record on every search, display in sidebar or dedicated page with re-run capability.

## Implementation Paths

### Path A: Database Layer First (Recommended)

1. Add `aiosqlite` dependency + Database class with connection lifecycle
2. Schema init + migration framework
3. Session creation in middleware
4. Bookmark service + API routes
5. Search history service + API routes
6. Frontend: session header, bookmark UI, history UI

**Pros:** Each step builds on the previous, testable incrementally. Database layer is foundation for everything else.
**Cons:** None significant — this is the natural dependency order.

### Path B: Backend + Frontend in Parallel

1. Backend: all database + services + routes
2. Frontend: all UI components

**Pros:** Clear backend/frontend separation.
**Cons:** Frontend can't be tested against real backend until backend is done. More integration risk.

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| SQLite write contention under concurrent requests | Low (single-user tool) | WAL mode, single writer |
| aiosqlite connection management in async context | Medium | Connection singleton via app.state, close on shutdown |
| Session creation race (two concurrent first requests) | Low | INSERT OR IGNORE on sessions table |
| Stale bookmarks if paper_id format changes between providers | Low | Store provider prefix in paper_id (already done — arXiv IDs vs OpenAlex IDs are distinct) |
| Search history dedup edge cases (Unicode normalization) | Low | Simple lowercase + strip normalization is sufficient for v1 |
| Frontend localStorage cleared → new session, old data orphaned | Low | Expected behavior for anonymous sessions. Could add cleanup cron later. |

## Integration Points

### Existing Code to Modify

| File | Change |
|------|--------|
| `backend/app/main.py` | Add lifespan context manager for DB init/shutdown |
| `backend/app/core/config.py` | Add `database_path` setting |
| `backend/app/core/middleware.py` | Add session creation trigger (inject DB dependency) |
| `backend/app/api/routes.py` | Add bookmark + history route handlers |
| `backend/app/models/schemas.py` | Add bookmark/history Pydantic response models |
| `backend/requirements.txt` | Add `aiosqlite` |
| `frontend/src/api/client.ts` | Add session header, bookmark/history API calls |
| `frontend/src/App.tsx` | Add routes for bookmark list / history pages |
| `frontend/src/types/index.ts` | Add TypeScript types for new API responses |

### New Files to Create

| File | Purpose |
|------|---------|
| `backend/app/core/database.py` | Database class: connect, close, migrations, query helpers |
| `backend/app/services/bookmark.py` | BookmarkService: toggle, list |
| `backend/app/services/history.py` | SearchHistoryService: record, list, clear |
| `backend/app/core/migrations/` | SQL migration scripts directory |
| `frontend/src/components/BookmarkButton.tsx` | Bookmark toggle icon |
| `frontend/src/pages/BookmarksPage.tsx` | Bookmarked papers list |
| `frontend/src/components/SearchHistory.tsx` | Search history list with re-run |
| `frontend/src/lib/session.ts` | Session UUID management (localStorage) |

## Recommended Approach

**Path A (Database Layer First)** with 3 plans:

1. **Plan 02-01: Database Foundation** — aiosqlite setup, Database class, schema init, migrations, config, lifespan. Session creation in middleware. (INFRA-04, INFRA-05)

2. **Plan 02-02: Bookmark Service & API** — BookmarkService, toggle endpoint, list endpoint, Pydantic schemas. Frontend: BookmarkButton component, BookmarksPage, session header in API client. (USER-01, USER-02)

3. **Plan 02-03: Search History Service & API** — SearchHistoryService, record on search, list endpoint, clear endpoint. Frontend: SearchHistory component with re-run, auto-record integration. (USER-03, USER-04)

This grouping keeps each plan focused on a vertical slice with clear verification criteria.

---

## RESEARCH COMPLETE
