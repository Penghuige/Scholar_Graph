# ScholarNet v1 Requirements

## v1 Requirements

### Infrastructure

- [ ] **INFRA-01**: Backend logs every API request with structured JSON fields (method, path, status, duration_ms, session_id) via structlog
- [ ] **INFRA-02**: Provider HTTP calls (arXiv, OpenAlex) retry up to 3 times with exponential backoff on transient failures (5xx, timeout)
- [ ] **INFRA-03**: Circuit breaker opens after 5 consecutive provider failures, half-opens after 30s cooldown
- [ ] **INFRA-04**: SQLite database initialized on startup with migrations for sessions, bookmarks, search_history tables
- [ ] **INFRA-05**: Anonymous session created on first frontend visit; session UUID stored in localStorage and sent as X-Session-Id header

### User Data

- [ ] **USER-01**: User can bookmark/unbookmark a paper; bookmarks persist across sessions via SQLite
- [ ] **USER-02**: User can view their bookmarked papers in a dedicated list
- [ ] **USER-03**: Search history recorded automatically; user can view and re-run past searches
- [ ] **USER-04**: User can clear their search history

### Citation & Export

- [ ] **USER-05**: User can export a paper's citation in BibTeX format
- [ ] **USER-06**: User can export a paper's citation in APA and MLA formats
- [ ] **USER-07**: User can select two papers and view a side-by-side comparison (abstract, topics overlap, shared references, shared authors)
- [ ] **USER-08**: User can find the shortest citation path between two papers (OpenAlex mode only; graceful message in arXiv mode)

### Search & Recommendations

- [ ] **SEARCH-01**: Semantic search enhancement enabled — sentence-transformers model loaded on demand, cosine similarity replaces token-based fallback
- [ ] **SEARCH-02**: Smart recommendations — based on bookmarked and recently viewed papers, system suggests up to 10 related papers not yet explored

### Visualization

- [ ] **VIZ-01**: Paper timeline — bar chart showing year distribution of papers in the current graph view, with click-to-filter

## v2 Requirements (Deferred)

- Batch search (multiple titles/DOIs at once)
- Graph export to PNG/SVG
- Layout switching (radial/hierarchical)
- Dark mode theme
- Mobile responsive layout
- Author graph (publication history + co-author network)

## Out of Scope

- Full-text search within papers — requires PDF parsing, out of scope for a metadata tool
- PDF hosting or viewer — legal and storage concerns
- Social features (comments, sharing) — no user accounts planned
- Real-time collaboration — single-user tool
- Literature review automation — AI-generated review text is out of scope
- Full authentication system — anonymous sessions are sufficient for personal bookmarks

## Traceability

| REQ-ID | Phase | Status |
|--------|-------|--------|
| INFRA-01 | 1 | — |
| INFRA-02 | 1 | — |
| INFRA-03 | 1 | — |
| INFRA-04 | 2 | — |
| INFRA-05 | 2 | — |
| USER-01 | 2 | — |
| USER-02 | 2 | — |
| USER-03 | 2 | — |
| USER-04 | 2 | — |
| USER-05 | 3 | — |
| USER-06 | 3 | — |
| USER-07 | 3 | — |
| USER-08 | 3 | — |
| SEARCH-01 | 4 | — |
| SEARCH-02 | 4 | — |
| VIZ-01 | 4 | — |
