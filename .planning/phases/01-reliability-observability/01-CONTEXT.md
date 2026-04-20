# Phase 1: Reliability & Observability - Context

**Gathered:** 2026-04-20
**Status:** Ready for planning

<domain>
## Phase Boundary

Make the existing FastAPI backend production-ready with structured logging, API retry with exponential backoff, and circuit breaker for provider calls. These are infrastructure prerequisites for all subsequent feature work — no new user-facing capabilities, only resilience and observability.

**Requirements:** INFRA-01, INFRA-02, INFRA-03

</domain>

<decisions>
## Implementation Decisions

### Logging Scope & Granularity
- **D-01:** API request logging only — log method, path, status, duration_ms, session_id for every HTTP request. Provider call details, service internals, and cache events stay at debug level (not logged by default).
- **D-02:** Use `structlog` as the structured logging library (already named in INFRA-01). JSON renderer, stdout output, integrates with standard logging.
- **D-03:** Implement request logging as FastAPI/Starlette middleware — clean separation from route handlers, no per-route changes needed.
- **D-04:** Log output to stdout only — works with docker logs, systemd journal, or any log collector. No rotating file handler.

### Circuit Breaker Granularity
- **D-05:** Per-provider circuit breaker — separate breaker instance for arXiv and OpenAlex. If one provider is down, the other remains unaffected. Matches the factory pattern where each provider is independent.
- **D-06:** Custom implementation — simple class with CLOSED/OPEN/HALF_OPEN states. No external library dependency. INFRA-03 specs are clear: 5 consecutive failures → open, 30s cooldown → half-open.

### Retry × Breaker Interaction
- **D-07:** Only final failure counts toward circuit breaker — after all 3 retries are exhausted, that counts as ONE failure for the breaker counter. Avoids inflating the failure count on transient issues that retries handle.
- **D-08:** Half-open allows 1 probe request (no retries on probe) — after 30s cooldown, allow a single request through. If it succeeds, close the breaker; if it fails, stay open. Standard circuit breaker pattern.

### User-Facing Error Behavior
- **D-09:** Generic error messages — show a simple "service unavailable" message in Chinese. Don't expose provider names or breaker state to users.
- **D-10:** Fail fast, no auto-switch — when circuit breaker is open, return the error immediately. No automatic fallback to the other provider (arXiv and OpenAlex have different data characteristics; switching would confuse users).

### Claude's Discretion
- Exact structlog configuration (processors, renderers)
- Middleware implementation details (how to capture response body, timing)
- Retry backoff formula (exponential base, jitter)
- Circuit breaker class API and state transitions
- How breaker state is exposed in route-level error handling
- Log field naming conventions

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — INFRA-01, INFRA-02, INFRA-03 acceptance criteria
- `.planning/PROJECT.md` — Constraints (tech stack, data source limitations), Key Decisions (Provider Factory pattern)

### Architecture & Codebase
- `.planning/codebase/ARCHITECTURE.md` — Provider factory pattern, service layer, error handling flow
- `.planning/codebase/CONVENTIONS.md` — Async throughout, error classes pattern, pydantic-settings
- `.planning/codebase/CONCERNS.md` — Reliability concerns (no retry, no breaker, no logging) with file/line references
- `.planning/codebase/STRUCTURE.md` — Backend file layout for integration points

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/core/config.py` — Pydantic Settings with `SCHOLAR_` env prefix. Add breaker/retry config here (failure threshold, cooldown, retry count, backoff base).
- `backend/app/provider/factory.py` — Provider factory. Breaker instances can be attached to each provider at construction time.
- `backend/app/main.py` — FastAPI app factory. Middleware registration point for logging middleware.

### Established Patterns
- Custom error classes (`ArxivError`, `OpenAlexError` extending `RuntimeError`) — circuit breaker open errors should follow this pattern.
- `httpx.AsyncClient` for all provider HTTP calls — retry logic wraps around these calls.
- Route-level error mapping (provider errors → 502) — breaker-open errors should map similarly.
- `@lru_cache` singletons — breaker instances should be cached per provider.

### Integration Points
- `backend/app/provider/arxiv.py:41-45` — Entry point for arXiv HTTP calls. Wrap with retry + breaker.
- `backend/app/provider/openalex.py:38-41` — Entry point for OpenAlex HTTP calls. Wrap with retry + breaker.
- `backend/app/api/routes.py` — Route handlers that catch provider errors. Add breaker-open error handling.
- `backend/app/main.py:21` — App factory. Add logging middleware here.

</code_context>

<specifics>
## Specific Ideas

- Breaker and retry config values (5 failures, 30s cooldown, 3 retries) are defined in INFRA-02/03 and should be configurable via `SCHOLAR_` env vars for tuning.
- All user-facing error messages should remain in Chinese, consistent with existing frontend convention.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 01-reliability-observability*
*Context gathered: 2026-04-20*
