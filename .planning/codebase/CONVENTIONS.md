# Conventions

## Code Style

### General

- Chinese UI text and comments (user-facing strings are in Chinese)
- English for code identifiers, variable names, and type names
- 4-space indentation (Python), 2-space indentation (TypeScript/React)
- No trailing semicolons in TypeScript

### Backend (Python)

- **Type hints everywhere**: All function signatures use type annotations, including `str | None` union syntax (Python 3.10+)
- **Pydantic v2 models**: Use `BaseModel`, `Field(default_factory=...)`, `model_dump()`, `model_copy(update={})`
- **`from __future__ import annotations`**: Used consistently in all service/provider modules for forward reference support
- **Async throughout**: All I/O operations are async; `httpx.AsyncClient` for HTTP calls
- **Private methods**: Prefixed with `_` (e.g., `_request_feed`, `_build_edge`, `_normalize_doi`)
- **Error classes**: Custom exceptions inherit from `RuntimeError` (e.g., `ArxivError`, `OpenAlexError`)
- **Settings singleton**: `@lru_cache` on getter functions (`get_settings()`, `get_paper_graph_service()`)

### Frontend (TypeScript/React)

- **Functional components only**: All components are function declarations with explicit type props
- **TypeScript strict types**: All component props defined as inline `type` aliases
- **Named exports**: Components use `export function ComponentName()` (no default exports except `App`)
- **No state management library**: Plain `useState` + `useEffect`; URL params for cross-page state
- **Event handlers**: Defined inline or as named functions within the component body
- **Optional chaining**: Used freely (`paper?.id`, `work.get("author")?.get("display_name")`)

## API Conventions

### Backend

- All routes prefixed with `/api` via `app.include_router(router, prefix="/api")`
- Query parameters for filters; path parameters for resource IDs
- `HTTPException` for error responses with `status_code` and `detail`
- Error mapping: provider errors → 502, validation → 400, not found → 404
- Dependency injection: `Depends(get_paper_graph_service)` for service instances

### Frontend

- `API_BASE` defaults to `/api` (relative, works with Vite proxy)
- Generic `request<T>()` helper for all API calls
- Error messages in Chinese for user-facing display
- URL search params (`paper_id`, `doi`, `title`) as the routing interface between pages

## Error Handling

### Backend

- **Provider errors**: Custom `ArxivError` / `OpenAlexError` wrap `httpx.HTTPError`
- **Route-level mapping**: Try/except blocks in each route handler map domain errors to HTTP status codes
- **Graceful degradation**: `RecallService` uses `return_exceptions=True` in `asyncio.gather()` to tolerate individual lookup failures
- **Cache failures**: Silently caught (pickle read/write errors → return `None` or skip)

### Frontend

- **API errors**: Parsed from response JSON `detail` field; fallback to raw text
- **Connection errors**: Chinese message "无法连接到后端服务"
- **Fallback strategies**: If `resolvePaper` fails with a title, falls back to `searchPapers`
- **Active request cancellation**: `let active = true` pattern in `useEffect` with cleanup

## Configuration

### Backend

- `pydantic-settings` `BaseSettings` with `SCHOLAR_` env prefix
- `.env` file support via `SettingsConfigDict(env_file=".env")`
- All defaults defined inline in the `Settings` class
- `model_post_init` for computed defaults (e.g., cache directory)

### Frontend

- `import.meta.env.VITE_*` for environment variables
- `VITE_API_BASE_URL` for backend URL override
- Vite dev proxy: `/api` → `http://127.0.0.1:8000`

## Import Conventions

### Backend

- Standard library → third-party → local (`from app.xxx import`)
- Relative imports not used; always absolute from `app.`
- `from __future__ import annotations` at top when needed

### Frontend

- React/external → local types → local components/lib
- Type-only imports use `import type { ... }` syntax
- Barrel imports from `"../types"` for shared types

## Naming Conventions

| Element | Backend | Frontend |
|---------|---------|----------|
| Models/Types | PascalCase (`PaperCard`, `GraphEdge`) | PascalCase (same names, mirroring backend) |
| Functions | snake_case (`search_papers`, `build_graph`) | camelCase (`searchPapers`, `buildGraph`) |
| Variables | snake_case (`seed_work`, `cache_key`) | camelCase (`seedWork`, `cacheKey`) |
| Constants | UPPER_SNAKE (`ATOM_NS`, `PALETTE`) | UPPER_SNAKE or camelCase |
| CSS classes | N/A | kebab-case (`cp-list-item`, `demo-paper-card`) |
| API params | snake_case (`paper_id`, `min_edge_weight`) | camelCase in client, snake_case in URL |
| Files | snake_case (`paper_graph.py`) | PascalCase (`DemoGraphPage.tsx`) |
