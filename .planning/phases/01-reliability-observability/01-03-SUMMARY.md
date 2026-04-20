---
phase: 01-reliability-observability
plan: "03"
subsystem: infra
tags: [circuit-breaker, half-open, fail-fast, 503]

# Dependency graph
requires:
  - phase: 01-reliability-observability
    provides: retry layer (make_retry_decorator) from Plan 01-02
provides:
  - Per-provider circuit breaker with CLOSED/OPEN/HALF_OPEN states
  - CircuitBreakerOpenError for route-level 503 handling
  - Chinese user-facing error message "服务暂时不可用，请稍后重试"
affects: [user-data-foundation, citation-comparison, smart-features]

# Tech tracking
tech-stack:
  added: []
  patterns: [circuit-breaker-pattern, retry-inside-breaker, probe-in-half-open]

key-files:
  created:
    - backend/app/core/circuit_breaker.py
    - backend/tests/test_circuit_breaker.py
  modified:
    - backend/app/core/config.py
    - backend/app/provider/arxiv.py
    - backend/app/provider/openalex.py
    - backend/app/api/routes.py

key-decisions:
  - "Retry inside breaker — only final failures (after retry exhaustion) count toward breaker"
  - "Single probe in HALF_OPEN via asyncio.Lock — concurrent requests fail fast"

patterns-established:
  - "CircuitBreaker.call(func) wraps async call with state management"
  - "503 + Chinese message for breaker-open, 502 for provider errors"

requirements-completed: [INFRA-03]

# Metrics
duration: 10min
completed: 2026-04-21
---

# Plan 01-03: Circuit Breaker Summary

**Per-provider circuit breaker with 5-failure threshold, 30s cooldown, and HALF_OPEN probe pattern**

## Performance

- **Duration:** 10 min
- **Started:** 2026-04-21
- **Completed:** 2026-04-21
- **Tasks:** 6
- **Files modified:** 6

## Accomplishments
- Per-provider circuit breaker (arXiv and OpenAlex independent)
- Opens after 5 consecutive failures, half-opens after 30s cooldown
- Single probe request in HALF_OPEN via asyncio.Lock
- All 6 API routes return 503 with Chinese message when breaker is open
- Retry-inside-breaker pattern ensures only final failures count

## Task Commits

1. **Task 1: Config fields** - `c9942f8` (feat)
2. **Task 2: CircuitBreaker class** - `3b8de8f` (feat)
3. **Task 3: arXiv integration** - `99b60a1` (feat)
4. **Task 4: OpenAlex integration** - `14f2340` (feat)
5. **Task 5: Routes handling** - `68a5637` (feat)
6. **Task 6: Tests + retry fix** - `cdfa305` (test)

## Files Created/Modified
- `backend/app/core/config.py` - Added circuit_breaker_failure_threshold, circuit_breaker_cooldown_seconds
- `backend/app/core/circuit_breaker.py` - BreakerState, CircuitBreakerOpenError, CircuitBreaker class
- `backend/app/provider/arxiv.py` - Integrated breaker wrapping retry-wrapped _do_request
- `backend/app/provider/openalex.py` - Integrated breaker wrapping retry-wrapped _do_request
- `backend/app/api/routes.py` - CircuitBreakerOpenError → 503 with Chinese message in all 6 routes
- `backend/tests/test_circuit_breaker.py` - 9 tests covering all states and transitions
- `backend/tests/test_retry.py` - Fixed async tests to use @pytest.mark.asyncio

## Decisions Made
- Retry wraps inner _do_request, breaker wraps the retried function — only final failures count
- asyncio.Lock ensures single probe in HALF_OPEN — concurrent requests fail fast
- CircuitBreakerOpenError re-raised directly from providers (not wrapped in ArxivError/OpenAlexError)

## Deviations from Plan

### Auto-fixed Issues

**1. Retry async test compatibility**
- **Found during:** Full test suite run
- **Issue:** asyncio.get_event_loop().run_until_complete() deprecated in Python 3.11
- **Fix:** Changed to @pytest.mark.asyncio with await
- **Files modified:** backend/tests/test_retry.py
- **Verification:** All retry tests pass

---
**Total deviations:** 1 auto-fixed (Python 3.11 compatibility)
**Impact on plan:** None — test-only fix

## Issues Encountered
- Pre-existing arxiv/openalex provider test failures due to socks proxy config (not caused by our changes)

## User Setup Required
None

## Next Phase Readiness
- Full reliability stack complete: logging → retry → circuit breaker
- All provider calls protected with retry + breaker
- Phase 2 (User Data Foundation) can proceed safely

---
*Phase: 01-reliability-observability*
*Completed: 2026-04-21*
