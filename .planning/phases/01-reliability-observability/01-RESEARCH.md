# Phase 1: Reliability & Observability - Research

**Phase:** 01-reliability-observability
**Researched:** 2026-04-20

## Technical Landscape

### Structured Logging with structlog

**structlog** is the de-facto standard for structured logging in Python async applications. Key considerations:

- **Integration with FastAPI**: structlog can wrap standard `logging` via `structlog.stdlib.ProcessorFormatter`, enabling third-party libraries (uvicorn, httpx) to output structured JSON without modification.
- **Processors pipeline**: Configure a chain of processors for context injection, log level filtering, JSON rendering. Typical processors: `add_log_level`, `TimeStampRenderer`, `format_exc_info`, `JSONRenderer`.
- **Middleware approach**: Starlette/FastAPI middleware can log request/response details (method, path, status, duration) without touching route handlers. Access the request via `scope` and wrap `call_next` to capture timing and response status.
- **Session ID propagation**: Session ID from `X-Session-Id` header can be extracted in middleware and injected into structlog context via `structlog.contextvars.bind_contextvars()`, making it available in all downstream log entries.
- **Stdout output**: structlog writes to stdout by default — works with `docker logs`, `systemd journal`, or any log collector (Fluentd, Loki, Datadog).

**Current state**: Zero logging in the backend. No `logging` module usage, no request logging, no error logging.

### Retry with Exponential Backoff

**tenacity** is the most popular retry library for Python async applications. Key considerations:

- **Async support**: `@retry` decorator and `Retrying` context manager both support async functions natively.
- **Exponential backoff with jitter**: `wait_exponential(multiplier=1, min=1, max=10) + wait_random(0, 1)` prevents thundering herd.
- **Retry on specific exceptions**: `retry_if_exception_type(httpx.HTTPStatusError)` with predicate for 5xx status codes only. Also retry on `httpx.TimeoutException`.
- **Stop condition**: `stop_after_attempt(3)` limits to 3 total attempts.
- **Before/after callbacks**: Can log retry attempts for observability.
- **Wrapping strategy**: Can wrap individual provider methods or the HTTP call layer. Per CONTEXT decision D-07, retry wraps the entire provider call (all 3 attempts), and only the final failure counts toward circuit breaker.

**Alternative: Custom implementation**: Could implement retry manually with a simple async loop. Simpler but less robust (no jitter, no configurable stop/wait strategies, no before_sleep callbacks).

### Circuit Breaker Pattern

**Custom implementation** per CONTEXT decision D-06. Key design considerations:

- **State machine**: CLOSED → OPEN → HALF_OPEN → CLOSED. Three states with clear transitions.
- **Per-provider instances**: Separate breaker for arXiv and OpenAlex (D-05). Implemented as a `CircuitBreaker` class with provider-name identifier.
- **Failure counting**: 5 consecutive failures → OPEN (D-06 / INFRA-03). Only count final failures after retry exhaustion (D-07).
- **Cooldown**: 30 seconds before HALF_OPEN (INFRA-03). Use `asyncio` time or `time.monotonic()`.
- **Half-open probe**: Allow 1 request through. Success → CLOSED, failure → back to OPEN (D-08). No retry on probe requests.
- **Integration point**: Wrap provider HTTP calls. When breaker is OPEN, raise a specific error (e.g., `CircuitBreakerOpenError`) that routes can catch and return 503.
- **No external library**: CONTEXT explicitly chooses custom implementation over `pybreaker` or `aiobreaker`.

## Codebase Analysis

### Current Architecture

The backend follows a clean service-layer architecture:
1. **Routes** (`api/routes.py`) — thin HTTP adapters, error mapping
2. **Services** (`services/`) — business logic orchestration
3. **Providers** (`provider/`) — data access via factory pattern
4. **Core** (`core/`) — cross-cutting infrastructure (config, cache)

### Integration Points for Phase 1

| Component | File | Current State | Phase 1 Change |
|-----------|------|---------------|----------------|
| Logging middleware | `main.py:16-23` | Only CORS middleware | Add `StructuredLoggingMiddleware` |
| Config | `core/config.py` | Pydantic Settings with `SCHOLAR_` prefix | Add breaker/retry config fields |
| Provider HTTP calls | `arxiv.py:41-45` | Direct `self._client.get()` → raise on error | Wrap with retry + circuit breaker |
| Provider HTTP calls | `openalex.py:38-41` | Direct `self._client.get()` → raise on error | Wrap with retry + circuit breaker |
| Provider factory | `factory.py` | Returns bare provider | Attach circuit breaker to each provider |
| Route error handling | `routes.py` | Catches `OpenAlexError`, `ArxivError` → 502 | Add `CircuitBreakerOpenError` → 503 |
| Session ID | N/A | Not currently tracked | Extract from `X-Session-Id` header in middleware |

### Patterns to Follow

1. **Custom error classes**: `ArxivError(RuntimeError)`, `OpenAlexError(RuntimeError)` — circuit breaker errors should follow this pattern.
2. **`@lru_cache` singletons**: Breaker instances should be cached per provider via `@lru_cache` or stored as provider attributes.
3. **`httpx.AsyncClient`**: All HTTP calls use this client. Retry wraps around the call, not the client itself.
4. **Pydantic Settings**: All config via `SCHOLAR_` env prefix. New fields: `circuit_breaker_failure_threshold`, `circuit_breaker_cooldown_seconds`, `retry_max_attempts`, `retry_backoff_base`.
5. **Async throughout**: All I/O is async. Retry and breaker must be async-compatible.

### Key HTTP Call Sites

**arXiv provider** (`arxiv.py`):
- `_request_feed()` (line 35-49) — The only HTTP call method. All public methods (`search_structured`, `search_works`, `search_title_candidates`, `search_by_doi`, `get_work`, `search_by_author`, `search_by_topic`) delegate to this.
- Error handling: `httpx.HTTPError` → `ArxivError`

**OpenAlex provider** (`openalex.py`):
- `_request_json()` (line 28-46) — The only HTTP call method. All public methods delegate to this.
- Error handling: `httpx.HTTPError` → `OpenAlexError`

**Both providers** share the same pattern: one private HTTP method that all public methods call. This is the ideal single point for retry + breaker integration.

## Implementation Considerations

### Structlog Configuration

Recommended processor pipeline:
```python
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,  # session_id etc.
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
)
```

Then configure standard `logging` to use `ProcessorFormatter` with `JSONRenderer` for stdout.

### Middleware Design

The logging middleware should:
1. Extract `X-Session-Id` from request headers
2. Bind session_id to structlog context vars
3. Record start time
4. Call next middleware/route handler
5. Record end time, calculate duration_ms
6. Log: method, path, status_code, duration_ms, session_id
7. Clean up context vars in finally block

Must handle: health check endpoint (may want to skip or log at DEBUG), WebSocket (not applicable here), streaming responses (not applicable here).

### Retry Implementation

Using tenacity is recommended over custom implementation:
- Battle-tested async support
- Configurable wait strategies (exponential + jitter)
- Before/after sleep callbacks for logging
- Composable stop conditions

Wrap `_request_feed` and `_request_json` individually rather than wrapping public methods, since:
- Single point of integration per provider
- Cache check happens before retry (don't retry cache hits)
- Error transformation (httpx → provider error) happens after retry exhaustion

### Circuit Breaker Implementation

Custom class design:
```python
class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 5, cooldown_seconds: float = 30.0):
        self.name = name
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._state = "closed"  # closed | open | half_open
        self._failure_count = 0
        self._last_failure_time: float | None = None

    async def call(self, func: Callable, *args, **kwargs):
        if self._state == "open":
            if time.monotonic() - self._last_failure_time >= self.cooldown_seconds:
                self._state = "half_open"
            else:
                raise CircuitBreakerOpenError(f"Circuit breaker '{self.name}' is open")

        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as exc:
            self._on_failure()
            raise

    def _on_success(self):
        self._failure_count = 0
        self._state = "closed"

    def _on_failure(self):
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._state = "open"
            self._last_failure_time = time.monotonic()
```

### Retry × Breaker Interaction (D-07)

The retry wraps the actual HTTP call. The circuit breaker wraps the retry. Only the final failure after all retries are exhausted counts as one failure for the breaker:

```python
async def resilient_request(self, ...):
    try:
        return await self._circuit_breaker.call(self._retry_wrapped_request, ...)
    except CircuitBreakerOpenError:
        raise
```

Where `_retry_wrapped_request` uses tenacity to retry the HTTP call up to 3 times. If all 3 fail, the exception propagates to the circuit breaker's `_on_failure()`.

### Half-Open Probe (D-08)

In half-open state, allow exactly 1 request through. No retries on the probe — if the single request succeeds, close the breaker; if it fails, re-open. This requires tracking whether a half-open probe is in-flight.

### User-Facing Error Behavior (D-09, D-10)

- When breaker is open: return HTTP 503 with Chinese message "服务暂时不可用，请稍后重试"
- Generic message — no provider name, no breaker state exposed
- Fail fast — no automatic fallback to other provider
- Route-level: catch `CircuitBreakerOpenError` alongside existing `DATA_PROVIDER_ERRORS`

## Dependency Analysis

### New Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| structlog | ^24.1.0 | Structured JSON logging |
| tenacity | ^8.2.0 | Async retry with exponential backoff |

Both are lightweight, well-maintained, and have no conflicting dependencies with the current stack (FastAPI 0.115, httpx 0.27, pydantic 2.9).

### Existing Dependencies (No Changes)

- `httpx` — already used for HTTP calls; retry wraps around it
- `fastapi` / `starlette` — middleware support built-in
- `pydantic-settings` — new config fields added to existing `Settings` class

## Risk Assessment

### Low Risk
- **structlog integration**: Well-documented, standard pattern. Low risk of breaking existing code.
- **Middleware addition**: Additive change — existing routes continue working unchanged.

### Medium Risk
- **Retry × breaker interaction**: Getting the nesting order wrong (retry inside breaker vs breaker inside retry) changes failure counting behavior. CONTEXT D-07 specifies: retry inside breaker (only final failure counts).
- **Cache + retry interaction**: Cached responses should NOT be retried. Current code checks cache before HTTP call — retry should only wrap the HTTP portion, not the cache check. Verified: both providers check cache first, then HTTP.

### Edge Cases
- **Timeout during retry**: `httpx.TimeoutException` is a subclass of `httpx.HTTPError`, so it's already caught by the existing error handling. Retry should also retry on timeouts.
- **4xx responses**: Should NOT be retried (client errors are not transient). Only retry on 5xx and timeouts.
- **Concurrent half-open probes**: If multiple requests arrive during half-open state, only 1 should be the probe. Others should fail-fast. Use `asyncio.Lock` for thread safety.
- **Breaker state persistence**: In-memory only. On restart, breaker starts closed. Acceptable for this phase.

## Validation Architecture

### INFRA-01: Structured Logging

**Test approach:**
- Unit test: Verify middleware logs correct fields (method, path, status, duration_ms, session_id)
- Unit test: Verify session_id from `X-Session-Id` header appears in log output
- Unit test: Verify JSON format output
- Integration test: Make API request, verify log entry in captured output

**Verification criteria:**
1. Every API request produces a JSON log line with all required fields
2. `session_id` field present when `X-Session-Id` header is sent
3. `duration_ms` is a positive number
4. `method` and `path` match the request
5. `status` matches the response status code

### INFRA-02: Retry with Backoff

**Test approach:**
- Unit test: Mock provider to fail 2 times then succeed → verify success after retries
- Unit test: Mock provider to fail 3 times → verify final error raised
- Unit test: Verify backoff timing (exponential with jitter)
- Unit test: Verify 4xx errors are NOT retried

**Verification criteria:**
1. Transient failures (5xx, timeout) are retried up to 3 times
2. Exponential backoff between retries (1s, 2s, 4s base with jitter)
3. Final failure after all retries raises the provider error
4. 4xx responses are not retried
5. Cached responses bypass retry entirely

### INFRA-03: Circuit Breaker

**Test approach:**
- Unit test: 5 consecutive failures → breaker opens
- Unit test: Open breaker raises `CircuitBreakerOpenError`
- Unit test: After cooldown, breaker enters half-open
- Unit test: Half-open success → breaker closes
- Unit test: Half-open failure → breaker re-opens
- Unit test: Only final failure (after retries) counts toward breaker

**Verification criteria:**
1. Breaker opens after 5 consecutive provider failures
2. Open breaker returns error immediately (fail-fast)
3. After 30s cooldown, breaker allows one probe request
4. Successful probe closes the breaker
5. Failed probe re-opens the breaker
6. Retry failures count as single failure for breaker

---

## RESEARCH COMPLETE
