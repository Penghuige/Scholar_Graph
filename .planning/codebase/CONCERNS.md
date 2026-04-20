# Concerns & Risks

## Security

| Concern | Severity | Evidence |
|---------|----------|----------|
| Pickle deserialization in cache | Medium | `cache.py:69` — `pickle.loads(raw)` on data read from disk. If cache files are tampered with, this enables arbitrary code execution. |
| No input sanitization for XML parsing | Medium | `arxiv.py:230` — `ET.fromstring(xml_text)` parses raw API response. While the source is arXiv (trusted), a MITM attack could inject malicious XML (XXE). |
| CORS allows all methods and headers | Low | `main.py:21` — `allow_methods=["*"]`, `allow_headers=["*"]`. Acceptable for dev but overly permissive for production. |
| No rate limiting on API routes | Low | Any route can be called without rate limits. Could be abused to exhaust arXiv/OpenAlex API quotas. |
| API key in env vars | Low | `openalex_mailto` is the only "credential" — it's just an email for polite pool access, not a secret. |

## Performance

| Concern | Severity | Evidence |
|---------|----------|----------|
| Recall makes many sequential API calls | High | `recall.py:29-54` — Up to 6+ sequential async calls: 3 keyword searches, related works (up to 10 individual `get_work` calls), cited-by, referenced (up to 8 calls), author, topic. While individual groups use `asyncio.gather`, total latency can be 5-10+ seconds. |
| No request timeout on frontend | Medium | `client.ts:20` — `fetch()` has no timeout. If backend hangs, UI waits indefinitely. |
| Full graph rebuild on expansion | Medium | `DemoGraphPage.tsx:287-328` — `mergeGraphAnalysis()` rebuilds all maps on every expansion. Fine for current scale but doesn't scale. |
| SemanticScorer in-memory cache unbounded | Low | `semantic.py:34` — `_score_cache` dict grows without bounds. No eviction policy. |
| No pagination for paper lists | Low | Backend returns all results at once. No cursor/offset pagination for large result sets. |

## Reliability

| Concern | Severity | Evidence |
|---------|----------|----------|
| No retry logic for external API calls | High | `openalex.py:38-41`, `arxiv.py:41-45` — Failed HTTP requests raise immediately. No retry with backoff for transient failures. |
| No circuit breaker for provider APIs | Medium | If arXiv/OpenAlex is down, every request will attempt the full call chain and timeout. No fast-fail mechanism. |
| RecallService only supports OpenAlexProvider | Medium | `recall.py:10` — `__init__` type hint is `OpenAlexProvider`, not generic. The recall strategies (cited-by, related works, referenced works) return empty in arXiv mode, making recall much weaker. |
| Cache persistence uses pickle | Medium | `cache.py:57` — Pickle is brittle across Python versions and model changes. Schema changes can make cached entries unparseable (silently caught, but data lost). |
| `active` flag pattern for cleanup | Low | `DemoPaperPage.tsx:49`, `DemoGraphPage.tsx:49` — Uses `let active = true` pattern instead of `AbortController`. Race conditions possible if responses arrive after unmount. |

## Scalability

| Concern | Severity | Evidence |
|---------|----------|----------|
| All graph computation is synchronous | High | `GraphService.build_graph()` and all its sub-methods are synchronous. For large graphs (80 nodes), this blocks the async event loop. |
| In-memory cache only | Medium | `cache.py:20` — `_store: dict[str, CacheEntry]` grows unbounded. No eviction beyond TTL; no LRU. Under high load, memory grows without limit. |
| Singleton service instance | Low | `paper_graph.py:251-253` — `@lru_cache` means single `PaperGraphService` instance per process. All requests share the same `TTLCache` (intended behavior, but no per-request isolation). |

## Technical Debt

| Concern | Severity | Evidence |
|---------|----------|----------|
| Duplicated DummyProvider across test files | Medium | Each test file defines its own `DummyProvider` with slightly different implementations. No shared test fixtures. |
| Provider interface is implicit | Medium | No abstract base class or protocol for providers. `ArxivProvider` and `OpenAlexProvider` share method names by convention only. Adding a new provider requires knowing the implicit contract. |
| RecallService hardcoded to OpenAlex | Medium | `recall.py:10` — `def __init__(self, provider: OpenAlexProvider)` — won't work correctly with `ArxivProvider` at the type level, though it does function since both have the same methods. |
| Type inconsistency in graph service | Low | `graph.py:102-108` — `_build_edge` accepts `dict \| PaperDetail` for `left_work`/`right_work` and uses `hasattr` checks. This is a code smell from mixing raw dicts with Pydantic models. |
| arXiv provider uses OpenAlex-style dict keys | Low | `arxiv.py:267-290` — `_parse_feed` returns dicts with OpenAlex-style keys (`authorships`, `display_name`, `cited_by_count`). This couples arXiv output to OpenAlex schema conventions. |
| No .env.example file | Low | No documentation of available environment variables beyond reading the code. |

## Dependency Risks

| Concern | Severity | Evidence |
|---------|----------|----------|
| sentence-transformers optional dep not pinned | Low | `semantic.py:43` — Lazy import without version pinning. If installed, version conflicts possible. |
| Vite 4.x is outdated | Low | Current Vite is 6.x; using ^4.5.5 may miss security patches and features. |
| Vitest 0.34.x is outdated | Low | Current Vitest is 3.x; may have compatibility issues with newer Node versions. |

## Operational

| Concern | Severity | Evidence |
|---------|----------|----------|
| No structured logging | High | No logging at all in the backend. No request logging, no error logging, no performance metrics. Failures are invisible in production. |
| No health check for dependencies | Medium | `/health` returns `{"status": "ok"}` without checking if arXiv/OpenAlex are reachable. |
| No monitoring or alerting | Medium | No metrics, no tracing, no observability. |
| Cache directory not auto-cleaned | Low | `backend/.cache/api-cache/` files are only deleted on TTL expiry during `get()`. Stale files accumulate. |

## Summary (Top 5 Priorities)

1. **No retry/backoff for external API calls** — Transient failures cause immediate user-facing errors
2. **No logging** — Operational blind spot; impossible to debug production issues
3. **Recall latency** — Multiple sequential API calls per request; 5-10s user-facing latency
4. **Synchronous graph computation** — Blocks event loop for large graphs
5. **Pickle deserialization** — Security risk if cache files can be tampered with
