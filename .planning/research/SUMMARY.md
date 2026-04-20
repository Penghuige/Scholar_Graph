# Research Summary

## Stack Additions (v1)

| Library | Version | Purpose | Confidence |
|---------|---------|---------|------------|
| aiosqlite | ^0.20.0 | Async SQLite for bookmarks/history/sessions | High |
| structlog | ^24.4.0 | Structured JSON logging | High |
| tenacity | ^9.0.0 | Retry with exponential backoff for provider calls | High |
| pybtex | ^0.25.0 | BibTeX/APA/MLA citation formatting | Medium |

No new frontend dependencies needed beyond existing React/ECharts stack.

## Key Findings

**From Features Research:**
- Citation path finding is the strongest differentiator (no competitor does it) but requires OpenAlex data
- Bookmarks and search history are keystone features that gate smart recommendations
- API retry/circuit-breaker and structured logging are table stakes for production quality

**From Architecture Research:**
- SQLite via aiosqlite for persistence (zero external deps, single-file deployment)
- Anonymous sessions (UUID in localStorage → X-Session-Id header) — no full auth needed
- Session middleware injects session_id into request.state
- API caching stays on existing TTLCache/pickle (separate concern from user data)
- Build order: logging+DB+sessions → bookmarks+history+export → resilience+paths → recommendations+timeline+comparison

**From Pitfalls Research:**
- P0: Must add logging first (currently zero logging, multi-step features undebuggable)
- P1: Need user model (anonymous sessions) before bookmarks/history
- P2: arXiv has zero citation data — citation path finding only works with OpenAlex
- P3: Pickle cache breaks on schema changes — need versioning
- P4: Synchronous graph computation blocks event loop at scale
- P5: sentence-transformers can spike 500MB RAM — need capacity planning

## Priority Order

P0 (infrastructure: logging + retry) → P1 (user data: bookmarks, history, export) → P2 (enhancement + timeline) → P3 (comparison + recommendations) → P4 (citation path finding)
