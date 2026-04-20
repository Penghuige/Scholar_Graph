# Testing

## Framework & Setup

### Backend

| Tool | Version | Purpose |
|------|---------|---------|
| pytest | 8.3.3 | Test runner |
| pytest-asyncio | 0.24.0 | Async test support |

**Config**: No `pytest.ini` / `pyproject.toml` config — uses defaults.
**Conftest**: `conftest.py` adds `backend/` to `sys.path` for imports.

### Frontend

| Tool | Version | Purpose |
|------|---------|---------|
| Vitest | ^0.34.6 | Test runner |
| @testing-library/react | ^14.3.1 | Component testing |
| jsdom | ^21.1.2 | DOM simulation |

**Config**: `vite.config.ts` → `test: { environment: "jsdom" }`

## Backend Testing

### Test Structure

| File | Scope | Count | Type |
|------|-------|-------|------|
| `test_arxiv_provider.py` | ArxivProvider XML parsing | 2 | Unit |
| `test_openalex_provider.py` | OpenAlexProvider null handling | 1 | Unit |
| `test_seed_search.py` | SeedSearchService title matching | 4 | Unit |
| `test_ranking.py` | RankingService scoring logic | 2 | Unit |
| `test_graph.py` | GraphService edge building + sparsification | 3 | Unit |
| `test_demo_resolve.py` | Full resolve + graph analysis flow | 6 | Integration |

### Patterns

- **DummyProvider**: Each test file defines its own `DummyProvider` class that implements the provider interface with minimal logic. No shared mock fixtures across test files.
- **`build_work()` / `build_raw_work()`**: Helper factories create test work dicts.
- **`object.__new__()`**: Used in `test_demo_resolve.py` to bypass `PaperGraphService.__init__()` for partial mocking.
- **`run_async()`**: `asyncio.run()` wrapper for running async code in sync tests.
- **`AsyncMock`**: Used for verifying cache hit behavior (spy on method call counts).
- **FastAPI dependency override**: `app.dependency_overrides[get_paper_graph_service]` for endpoint integration tests.
- **`@pytest.mark.asyncio`**: Applied to async test functions.

### Coverage Analysis

**Well tested:**
- arXiv XML parsing and field extraction
- Title similarity and normalization
- Seed search matching logic
- Ranking order (direct citation > popular weak match)
- Graph edge deduplication
- Graph sparsification degree limits
- Paper resolve priority (paper_id > DOI > title)
- Fallback from DOI to title matching
- Cache hit verification
- Endpoint integration (404 on missing DOI)

**Not tested:**
- `RecallService` (multi-strategy recall)
- `SemanticScorer` (cosine scoring, sentence-transformers)
- `TTLCache` persistence (pickle read/write)
- Cache expiration/TTL behavior
- Error scenarios for graph building
- OpenAlex abstract inverted index reconstruction
- ArxivProvider multi-strategy search queries (`_title_search_queries`)
- Config override via environment variables
- CORS middleware behavior

## Frontend Testing

### Test Structure

| File | Scope | Count | Type |
|------|-------|-------|------|
| `App.test.tsx` | Route rendering | 3 | Component |
| `graphFilters.test.ts` | Graph filtering logic | 2 | Unit |

### Patterns

- **`MemoryRouter`**: Wraps `App` with controlled initial entries for route testing.
- **`@testing-library/react`**: `render()`, `screen.findByText()`, `screen.getByText()`, `screen.findAllByRole()`.
- **`afterEach(cleanup)`**: Explicit cleanup after each test.
- **`describe/it`** blocks with `vitest` globals.

### Coverage Analysis

**Well tested:**
- Route redirects (`/` → `/demo/paper`)
- Paper page rendering
- Graph page empty state
- Strong-only edge filtering
- Community-only node filtering

**Not tested:**
- `DemoPaperPage` (search, resolve, error handling)
- `DemoGraphPage` (graph loading, expansion, filter controls)
- `api/client.ts` (API calls, error parsing)
- `lib/paperRef.ts` (input classification, URL building)
- `SearchBar`, `PaperDetail`, `PaperList` components
- `GraphView` (ECharts rendering)
- Graph merge logic in `DemoGraphPage.mergeGraphAnalysis()`

## Running Tests

### Backend

```bash
cd backend
python -m pytest              # Run all tests
python -m pytest tests/test_graph.py  # Run specific file
python -m pytest -v           # Verbose output
```

### Frontend

```bash
cd frontend
npm test                      # vitest run (single run)
npx vitest                    # Watch mode
npx vitest run                # Single run
```

## Test Quality Summary

- Backend tests are more thorough than frontend tests (12 vs 5 test functions)
- Heavy use of manual mocks (DummyProvider) rather than mock frameworks
- No test for `RecallService`, which is the most API-call-heavy service
- No E2E tests; no test for the actual arXiv/OpenAlex HTTP calls
- Frontend tests cover routing and pure logic but skip all pages with API interactions
