# Phase 2: User Data Foundation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-21
**Phase:** 02-user-data-foundation
**Areas discussed:** SQLite Setup, Session Model, Bookmark Design, Search History

---

## SQLite Setup & Migrations

| Option | Description | Selected |
|--------|-------------|----------|
| Raw SQL + init script | No ORM, sqlite3 + schema init on startup. Lighter, matches project style. | ✓ |
| SQLAlchemy + Alembic | Full ORM with migration tool. More structure but heavy for 3 tables. | |
| aiosqlite wrapper | Lightweight async SQLite. Simple models, no migration tool. | |

**User's choice:** Raw SQL + init script (recommended)
**Notes:** No ORM used anywhere in the project. Three tables don't justify SQLAlchemy complexity.

---

## Session & Auth Model

| Option | Description | Selected |
|--------|-------------|----------|
| Perpetual session | No expiry, lives until localStorage cleared. Simple, matches personal use case. | ✓ |
| Session expiry | Sessions expire after N days of inactivity. More complex for little benefit. | |

**User's choice:** Perpetual session (recommended)
**Notes:** No user accounts planned — sessions are just a bucket for bookmarks/history.

---

## Bookmark UX & API

| Option | Description | Selected |
|--------|-------------|----------|
| Store paper_id only | session_id + paper_id. Lookup paper data from provider on read. Lighter. | ✓ |
| Store paper snapshot | Store title, year, authors too. Fast list load but can go stale. | |

**User's choice:** Store paper_id only (recommended)
**Notes:** Paper metadata comes from provider APIs. No stale data risk.

---

## Search History Design

| Option | Description | Selected |
|--------|-------------|----------|
| Query text + metadata | Record query + timestamp + result_count. Dedup by normalized query per day. | ✓ |
| Full search parameters | Record data source, filters too. More detailed but complex. | |

**User's choice:** Query text + metadata (recommended)
**Notes:** Auto-record every search. Simple dedup via normalized query.

---

## Claude's Discretion

- Exact SQL schema (column types, indexes, constraints)
- Database initialization and connection lifecycle
- API endpoint paths and response formats
- Frontend component design for bookmark/history views
- History dedup normalization details
- Migration version tracking implementation

## Deferred Ideas

None — discussion stayed within phase scope.
