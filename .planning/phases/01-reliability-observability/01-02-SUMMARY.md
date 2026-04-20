---
phase: 01-reliability-observability
plan: "02"
subsystem: infra
tags: [tenacity, retry, exponential-backoff, httpx, async]

# Dependency graph
requires: []
provides:
  - Retry with exponential backoff for provider HTTP calls (arXiv, OpenAlex)
  - make_retry_decorator() for reuse in circuit breaker phase
  - _is_transient() for classifying retryable failures
affects: [reliability-observability]

# Tech tracking
tech-stack:
  added: [tenacity==8.5.0]
  patterns: [inner-function-retry-wrapper, transient-failure-classification]

key-files:
  created:
    - backend/app/core/retry.py
    - backend/tests/test_retry.py
  modified:
    - backend/requirements.txt
    - backend/app/core/config.py
    - backend/app/provider/arxiv.py
    - backend/app/provider/openalex.py

key-decisions:
  - "Used inner function pattern for retry decorator — allows per-instance decorator with settings"
  - "Used stdlib logging.Logger for tenacity before_sleep_log (structlog not compatible)"

patterns-established:
  - "Inner _do_request function wrapped with @self._retry for cache-bypass retry"
  - "Transient failure classification: 5xx, timeout, RuntimeError wrapping httpx errors"

requirements-completed: [INFRA-02]

# Metrics
duration: 8min
completed: 2026-04-21
---

# Plan 01-02: Retry with Exponential Backoff Summary

**Tenacity-based retry with exponential backoff + jitter for arXiv and OpenAlex provider HTTP calls**

## Performance

- **Duration:** 8 min
- **Started:** 2026-04-21
- **Completed:** 2026-04-21
- **Tasks:** 6
- **Files modified:** 6

## Accomplishments
- Provider HTTP calls retry up to 3 times on 5xx/timeout errors
- 4xx errors fail immediately (not retried)
- Exponential backoff with random jitter prevents thundering herd
- Cache hits completely bypass retry logic

## Task Commits

1. **Task 1-2: Add tenacity + config** - `eb91a0f` (feat)
2. **Task 3: Create retry module** - `bc8eb46` (feat)
3. **Task 4: Apply retry to arXiv** - `e49ab74` (feat)
4. **Task 5: Apply retry to OpenAlex** - `c9fff05` (feat)
5. **Task 6: Tests + auto-fix** - `78b5191` (test)

## Files Created/Modified
- `backend/requirements.txt` - Added tenacity==8.5.0
- `backend/app/core/config.py` - Added retry_max_attempts, retry_backoff_base, retry_backoff_max
- `backend/app/core/retry.py` - make_retry_decorator() and _is_transient()
- `backend/app/provider/arxiv.py` - Applied retry to _request_feed via inner _do_request
- `backend/app/provider/openalex.py` - Applied retry to _request_json via inner _do_request
- `backend/tests/test_retry.py` - 6 tests for transient detection and retry behavior

## Decisions Made
- Used stdlib logging.Logger for tenacity's before_sleep_log (structlog incompatible with positional arg)
- Inner function pattern lets self._retry be an instance attribute configured from settings

## Deviations from Plan

### Auto-fixed Issues

**1. before_sleep_log API mismatch**
- **Found during:** Task 6 (test execution)
- **Issue:** tenacity's before_sleep_log uses positional `log_level` arg, not keyword `logging_level`. Also requires stdlib `logging.Logger`, not structlog.
- **Fix:** Changed to `import logging; logger = logging.getLogger("scholar.retry")` and `before_sleep_log(logger, 30)`
- **Files modified:** backend/app/core/retry.py
- **Verification:** All 6 retry tests pass
- **Committed in:** 78b5191 (task 6 commit)

---
**Total deviations:** 1 auto-fixed (API compatibility)
**Impact on plan:** Minimal — logging works via structlog's stdlib integration anyway

## Issues Encountered
None beyond the auto-fix above

## User Setup Required
None

## Next Phase Readiness
- Retry layer ready for circuit breaker integration (Plan 01-03)
- make_retry_decorator and _is_transient available for reuse

---
*Phase: 01-reliability-observability*
*Completed: 2026-04-21*
