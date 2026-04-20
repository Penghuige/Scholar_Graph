# Architecture

## System Overview

```
┌─────────────────────────────────────────────────┐
│                   Browser                        │
│  ┌─────────────────────────────────────────────┐ │
│  │        React SPA (Vite dev server)          │ │
│  │  DemoPaperPage  │  DemoGraphPage            │ │
│  │  SearchBar / PaperList / PaperDetail        │ │
│  │  GraphView (ECharts force-directed)         │ │
│  └──────────────────┬──────────────────────────┘ │
│                     │ fetch /api/*                │
│                     │ (Vite proxy :5173→:8000)    │
└─────────────────────┼───────────────────────────-┘
                      │
┌─────────────────────┼───────────────────────────-┐
│        FastAPI Backend (Uvicorn :8000)            │
│  ┌──────────────────┴──────────────────────────┐ │
│  │           API Routes (routes.py)             │ │
│  └──────────────────┬──────────────────────────┘ │
│  ┌──────────────────┴──────────────────────────┐ │
│  │      PaperGraphService (paper_graph.py)      │ │
│  │  Orchestrates: resolve → recall → rank →     │ │
│  │                graph build → cache            │ │
│  └──┬──────────┬──────────┬──────────┬─────────┘ │
│     │          │          │          │            │
│  ┌──┴───┐  ┌──┴───┐  ┌──┴───┐  ┌──┴──────┐     │
│  │Recall│  │Rank  │  │Graph │  │Seed     │     │
│  │Svc   │  │Svc   │  │Svc   │  │Search   │     │
│  └──┬───┘  └──┬───┘  └──────┘  └────┬────┘     │
│     │          │                      │           │
│  ┌──┴──────────┴──────────────────────┴──────┐   │
│  │         Provider (Factory pattern)         │   │
│  │  ┌──────────────┐  ┌───────────────────┐  │   │
│  │  │ ArxivProvider│  │ OpenAlexProvider  │  │   │
│  │  └──────┬───────┘  └────────┬──────────┘  │   │
│  └─────────┼───────────────────┼──────────────┘   │
│            │                   │                   │
│  ┌─────────┴───────────────────┴──────────────┐   │
│  │              TTLCache (in-mem + pickle)     │   │
│  └────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────┘
            │                   │
     ┌──────┴──────┐   ┌───────┴──────┐
     │  arXiv API  │   │ OpenAlex API │
     └─────────────┘   └──────────────┘
```

## Backend Architecture

### Layer Pattern

The backend follows a **service-layer architecture** with dependency injection:

1. **API Layer** (`api/routes.py`): Thin HTTP adapters. Maps requests to service calls, catches domain errors, returns HTTP responses.

2. **Service Layer** (`services/`): Business logic orchestration.
   - `PaperGraphService` — Main orchestrator; composes all sub-services
   - `SeedSearchService` — Title matching and search candidate ranking
   - `RecallService` — Multi-strategy related paper retrieval
   - `RankingService` — Multi-signal scoring with weighted breakdown
   - `GraphService` — Graph construction, edge building, sparsification, community detection

3. **Provider Layer** (`provider/`): Data access abstraction via **Factory pattern**.
   - `ArxivProvider` / `OpenAlexProvider` — Implement the same implicit interface
   - `factory.py` — Selects provider based on `SCHOLAR_PAPER_DATA_SOURCE`

4. **Core Layer** (`core/`): Cross-cutting infrastructure.
   - `config.py` — Pydantic settings with env support
   - `cache.py` — TTL cache with optional persistence

5. **Model Layer** (`models/schemas.py`): Pydantic v2 models for request/response validation.

### Dependency Injection

FastAPI's `Depends()` wires services to routes:
- `get_paper_graph_service()` — cached singleton via `@lru_cache`
- `PaperGraphService.__init__()` — wires all sub-services internally

### Error Handling

Route-level error mapping:
- `OpenAlexError` / `ArxivError` → HTTP 502 (Bad Gateway)
- `ValueError` → HTTP 400 (Bad Request)
- `KeyError` → HTTP 404 (Not Found)

## Frontend Architecture

### Component Hierarchy

```
App
├── DemoPaperPage (/demo/paper)
│   ├── SearchBar (standalone, used inline)
│   ├── PaperList (left sidebar — candidate papers)
│   └── PaperDetail (inline card — resolved paper details)
│
└── DemoGraphPage (/demo/graph)
    ├── PaperList (left sidebar — ranked papers)
    ├── GraphView (center — ECharts force-directed graph)
    └── PaperDetailPanel (right sidebar — selected paper details)
```

### State Management

No global state library. Each page manages its own state via `useState`:
- Search query, loading, error states
- Graph data (`GraphAnalysisResponse | null`)
- Selected paper ID
- Graph filter settings (node limit, min year, strong-only, community, sort)
- Expanding node state (for graph expansion)

URL search params serve as shared state between pages (`paper_id`, `doi`, `title` query params).

### Data Flow

1. User enters query → `parseFreeformPaperInput()` classifies as arXiv ID, DOI, or title
2. Navigate to URL with query params → `readPaperRef()` reads from URL
3. `useEffect` fires API call on param change → `resolvePaper()` or `getGraphAnalysis()`
4. Response updates local state → re-renders components
5. Graph expansion: double-click node → `expandGraph()` → merges into existing graph state

### Client-Side Graph Filtering

`applyGraphFilters()` (pure function) filters nodes/edges client-side:
- Node limit (top-N by score)
- Year filter
- Community filter (only same community as selected node)
- Edge strength filter (strong-only = weight >= 0.45)
- Sort options (score, year, citations)

## Data Flow

### Search → Paper Detail (DemoPaperPage)

```
User types query → parseFreeformPaperInput()
  → Navigate to /demo/paper?title=...|paper_id=...|doi=...
  → resolvePaper(currentRef) [API: /api/papers/resolve]
  → On failure + title: fallback to searchPapers() [API: /api/papers/search]
  → Display resolved paper + similar candidates
```

### Graph Analysis (DemoGraphPage)

```
URL params (paper_id/doi/title) → getGraphAnalysis(currentRef) [API: /api/graph-analysis]
  → Backend: resolve paper → recall related → rank → build graph
  → Client: applyGraphFilters() → render GraphView + PaperList + PaperDetailPanel
  → Double-click node → expandGraph(seedId, nodeId) [API: /api/graphs/{id}/expand]
  → Merge expanded graph into existing state
```

## Design Patterns

| Pattern | Where | Purpose |
|---------|-------|---------|
| Factory | `provider/factory.py` | Select data provider based on config |
| Service Layer | `services/paper_graph.py` | Orchestrate complex workflows |
| Singleton (cached) | `@lru_cache` on `get_settings()`, `get_paper_graph_service()` | Single instance per process |
| Dependency Injection | FastAPI `Depends()` | Wire services to routes |
| Strategy (implicit) | Provider interface | Same API, different data source implementations |
| Adapter | Provider `paper_from_work()` / `detail_from_work()` | Normalize raw API data to domain models |
| Fallback | `SeedSearchService._fallback_candidates()` | Graceful degradation when matching fails |
| Community Detection Fallback | `GraphService._communities()` | BFS when NetworkX unavailable |
