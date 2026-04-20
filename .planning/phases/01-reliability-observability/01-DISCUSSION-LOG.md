# Phase 1: Reliability & Observability - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-20
**Phase:** 1-Reliability & Observability
**Areas discussed:** Logging scope & granularity, Circuit breaker granularity, Retry x breaker interaction, User-facing error behavior

---

## Logging Scope & Granularity

| Option | Description | Selected |
|--------|-------------|----------|
| API requests only | Just INFRA-01 requirements. Provider/service details at debug level. | ✓ |
| API + provider calls | API requests plus every arXiv/OpenAlex HTTP call. | |
| API + provider + service layer | Full observability including cache, recall, ranking. | |

**User's choice:** API requests only
**Notes:** Minimal approach recommended and accepted. Covers the operational blind spot without excessive log volume.

### Log library

| Option | Description | Selected |
|--------|-------------|----------|
| structlog | Industry standard, first-class async, JSON renderer. INFRA-01 names it. | ✓ |
| Standard logging + JSON formatter | Fewer deps but less ergonomic. | |
| You decide | Claude's discretion. | |

**User's choice:** structlog

### Middleware approach

| Option | Description | Selected |
|--------|-------------|----------|
| Middleware | FastAPI/Starlette middleware, auto-logs every request. | ✓ |
| Decorator on each route | Explicit per-route, more control but manual. | |
| You decide | Claude's discretion. | |

**User's choice:** Middleware

### Log output

| Option | Description | Selected |
|--------|-------------|----------|
| stdout only | Works with docker logs, systemd, log collectors. | ✓ |
| stdout + rotating file | Also writes to file with rotation. | |
| You decide | Claude's discretion. | |

**User's choice:** stdout only

---

## Circuit Breaker Granularity

| Option | Description | Selected |
|--------|-------------|----------|
| Per-provider | Separate breaker for arXiv and OpenAlex. | ✓ |
| Shared single breaker | One breaker for all external calls. | |
| You decide | Claude's discretion. | |

**User's choice:** Per-provider
**Notes:** Matches the factory pattern — each provider is independent. If arXiv is down, OpenAlex still works.

### Implementation

| Option | Description | Selected |
|--------|-------------|----------|
| Custom implementation | Simple class, ~50 lines, no extra deps. | ✓ |
| pybreaker library | Well-tested but adds dependency. | |
| You decide | Claude's discretion. | |

**User's choice:** Custom implementation
**Notes:** INFRA-03 specs are clear enough. Minimalist approach fits the codebase.

---

## Retry × Breaker Interaction

### Failure counting

| Option | Description | Selected |
|--------|-------------|----------|
| No — only final failure counts | After all retries exhaust = 1 breaker failure. | ✓ |
| Yes — each attempt counts | Every failed retry increments breaker counter. | |
| You decide | Claude's discretion. | |

**User's choice:** No — only final failure counts
**Notes:** Standard pattern. Avoids inflating failure count on transient issues.

### Half-open behavior

| Option | Description | Selected |
|--------|-------------|----------|
| Half-open allows 1 probe | Single request through, no retries on probe. | ✓ |
| Half-open allows retry on probe | Probe request can retry up to 3x. | |
| You decide | Claude's discretion. | |

**User's choice:** Half-open allows 1 probe (no retries)

---

## User-Facing Error Behavior

### Error specificity

| Option | Description | Selected |
|--------|-------------|----------|
| Generic error | Simple "service unavailable" in Chinese. | ✓ |
| Provider-aware error | Tells which provider failed. | |
| You decide | Claude's discretion. | |

**User's choice:** Generic error
**Notes:** Don't expose internal architecture to users. Clean and user-friendly.

### Degraded mode

| Option | Description | Selected |
|--------|-------------|----------|
| Fail fast, no auto-switch | Return error, user can manually switch. | ✓ |
| Auto-fallback to other provider | Automatically try the other provider. | |
| You decide | Claude's discretion. | |

**User's choice:** Fail fast, no auto-switch
**Notes:** Providers have different data characteristics (arXiv has no citations). Auto-switching would confuse users.

---

## Claude's Discretion

- Exact structlog configuration (processors, renderers)
- Middleware implementation details
- Retry backoff formula
- Circuit breaker class API and state transitions
- How breaker state is exposed in route-level error handling
- Log field naming conventions

## Deferred Ideas

None — discussion stayed within phase scope.
