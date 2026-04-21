---
phase: "04"
plan: "01"
subsystem: backend
tags: [semantic-search, recommendations, backend-api]
requires: []
provides: [SEARCH-01, SEARCH-02]
affects: [recommendations-api, semantic-scorer]
tech-stack:
  added: [sentence-transformers, RecommendationsService]
  patterns: [lazy-loading, service-orchestration]
key-files:
  created: [backend/app/services/recommendations.py]
  modified: [backend/app/core/config.py, backend/app/services/semantic.py, backend/app/models/schemas.py, backend/app/services/paper_graph.py, backend/app/api/routes.py]
key-decisions:
  - SemanticScorer defaults to enabled=True, model lazy-loads on first call
  - TF cosine fallback preserved for error cases
  - Recommendations exclude bookmarked papers
  - Recommendations scored by semantic similarity to bookmark union text
requirements-completed: [SEARCH-01, SEARCH-02]
duration: ~3 min
completed: "2026-04-21T22:00:00.000Z"
---

# Phase 04 Plan 01: Semantic Search & Recommendations Backend

## What Was Built

**Sentence-transformers lazy loading enabled (SEARCH-01):** The `SemanticScorer` now defaults to `enabled=True`. The model loads on first semantic scoring call with clear logging: `[semantic] Loading model {name}...` and `[semantic] Model ready.` or `[semantic] Model unavailable, using TF cosine fallback.` on failure.

**Recommendations pipeline (SEARCH-02):** New `RecommendationsService` computes up to 10 paper recommendations based on bookmarked papers. Algorithm: fetch bookmarks → build union text from titles/abstracts → recall candidate papers around bookmarks → score by semantic similarity → sort and deduplicate → return top 10 excluding already-bookmarked papers.

**New endpoint:** `GET /api/recommendations?limit=10` with `X-Session-Id` header, returns `RecommendationsResponse` with `session_id`, `recommendations[]`, and `bookmark_count`.

## Files Changed

| File | Change |
|------|--------|
| `backend/app/core/config.py` | Removed `semantic_model_enabled` field |
| `backend/app/services/semantic.py` | `enabled=True` default, print logging in `_load_model()` |
| `backend/app/models/schemas.py` | Added `RecommendationItem` and `RecommendationsResponse` |
| `backend/app/services/recommendations.py` | New — full recommendations algorithm |
| `backend/app/services/paper_graph.py` | Added `_bookmark_service`, `get_recommendations()` method |
| `backend/app/api/routes.py` | Added `GET /recommendations` route |

## Verification

- `semantic_model_enabled` removed from config: ✓
- `SemanticScorer.__init__` signature has `enabled: bool = True`: ✓
- `[semantic] Loading model` and `[semantic] Model ready` present: ✓
- `RecommendationItem` and `RecommendationsResponse` schemas present: ✓
- `RecommendationsService` with `get_recommendations` method: ✓
- `GET /api/recommendations` route registered: ✓

## Next

Ready for **04-02** (Recommendations Frontend Page) and **04-03** (Timeline Visualization) — both depend on this backend work.
