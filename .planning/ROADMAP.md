# ScholarNet Roadmap

## Project

ScholarNet — 论文知识图谱工具

## Granularity

Coarse (3-5 phases, 1-3 plans each)

---

## Phase 1: Reliability & Observability ✓

**Goal**: Make the existing system production-ready with structured logging, API retry, and circuit breaker. These are prerequisites for all subsequent feature work.

**Requirements**: INFRA-01, INFRA-02, INFRA-03

**Success Criteria**:
1. Every API request logged with method, path, status, duration_ms, session_id in JSON
2. Failed arXiv/OpenAlex calls retry up to 3 times with backoff before surfacing error to user
3. Circuit breaker prevents cascading failures when a provider is down

**Completed**: 2026-04-21 (3/3 plans)

---

## Phase 2: User Data Foundation ✓

**Goal**: Add persistence layer (SQLite), anonymous sessions, bookmarks, and search history. This establishes the user data model that later features depend on.

**Requirements**: INFRA-04, INFRA-05, USER-01, USER-02, USER-03, USER-04

**Success Criteria**:
1. SQLite database created on startup with sessions, bookmarks, search_history tables
2. First frontend visit creates anonymous session (UUID in localStorage → X-Session-Id)
3. User can bookmark/unbookmark papers and view bookmarked list
4. Search queries auto-recorded; user can view and re-run history

**Completed**: 2026-04-21 (3/3 plans)

---

## Phase 3: Citation & Comparison ✓

**Goal**: Add citation export (BibTeX/APA/MLA), paper comparison view, and citation path finding.

**Requirements**: USER-05, USER-06, USER-07, USER-08

**Success Criteria**:
1. User can copy/download citation in BibTeX, APA, MLA format
2. Side-by-side comparison shows abstracts, topic overlap, shared references/authors
3. Citation path finding works in OpenAlex mode; arXiv mode shows graceful "not available" message

**Completed**: 2026-04-21 (4/4 plans)

---

## Phase 4: Smart Features & Timeline

**Goal**: Enable semantic search, smart recommendations based on bookmarks/history, and paper timeline visualization.

**Requirements**: SEARCH-01, SEARCH-02, VIZ-01

**Success Criteria**:
1. Semantic similarity uses sentence-transformers embeddings instead of token cosine
2. Recommendations page suggests up to 10 papers related to bookmarks/history
3. Timeline bar chart shows year distribution with click-to-filter

---

*Last updated: 2026-04-21*
