# Project Structure

## Root Layout

```
scholar-papers/
├── backend/              # Python FastAPI backend
├── frontend/             # TypeScript React frontend
├── scripts/              # Dev environment automation (PowerShell)
├── start-dev.cmd         # One-click start (Windows)
├── stop-dev.cmd          # One-click stop (Windows)
├── clean-workspace.cmd   # Clean build artifacts
├── README.md             # Project documentation (Chinese)
├── .gitignore
└── .planning/            # GSD planning documents
```

## Backend Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                   # FastAPI app factory, CORS, health check
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py             # REST endpoints: search, resolve, graph, expand
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py             # Pydantic Settings (SCHOLAR_ env prefix)
│   │   └── cache.py              # TTLCache with async lock + pickle persistence
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py            # Pydantic v2 models (PaperCard, PaperDetail, Graph*)
│   ├── provider/
│   │   ├── __init__.py
│   │   ├── arxiv.py              # ArxivProvider: XML feed parsing, search strategies
│   │   ├── openalex.py           # OpenAlexProvider: JSON API, citation network
│   │   └── factory.py            # build_paper_provider(): config-based selection
│   └── services/
│       ├── __init__.py
│       ├── paper_graph.py        # PaperGraphService: main orchestrator
│       ├── seed_search.py        # SeedSearchService: title matching + normalization
│       ├── recall.py             # RecallService: multi-strategy related paper retrieval
│       ├── ranking.py            # RankingService: weighted multi-signal scoring
│       ├── graph.py              # GraphService: edge construction, sparsification, communities
│       └── semantic.py           # SemanticScorer: TF cosine or sentence-transformers
├── tests/
│   ├── conftest.py               # sys.path setup
│   ├── test_demo_resolve.py      # Integration tests: resolve endpoint, caching, mock service
│   ├── test_graph.py             # Graph building, edge dedup, sparsification
│   ├── test_ranking.py           # Ranking order, missing field resilience
│   ├── test_seed_search.py       # Title similarity, search matching, fallbacks
│   ├── test_arxiv_provider.py    # arXiv XML parsing, metadata mapping
│   └── test_openalex_provider.py # OpenAlex null handling
├── .cache/                       # Runtime: persistent API cache (gitignored)
│   └── api-cache/
└── requirements.txt              # Python dependencies
```

## Frontend Structure

```
frontend/
├── src/
│   ├── main.tsx                  # React entry point
│   ├── App.tsx                   # Router: / → /demo/paper, /demo/graph
│   ├── vite-env.d.ts             # Vite type declarations
│   ├── styles.css                # Global styles
│   ├── api/
│   │   └── client.ts             # API client: searchPapers, resolvePaper, getGraph, etc.
│   ├── components/
│   │   ├── SearchBar.tsx         # Search input + result cards
│   │   ├── PaperList.tsx         # Sidebar list of papers with selection
│   │   ├── PaperDetail.tsx       # Paper detail panel (abstract, scores, topics)
│   │   └── GraphView.tsx         # ECharts force-directed graph visualization
│   ├── lib/
│   │   ├── paperRef.ts           # URL param helpers: parse, build, classify input
│   │   ├── graphFilters.ts       # Client-side graph filtering (year, community, strength)
│   │   └── graphFilters.test.ts  # Filter tests
│   ├── pages/
│   │   ├── DemoPaperPage.tsx     # Paper search + detail page
│   │   └── DemoGraphPage.tsx     # Knowledge graph analysis page
│   ├── types/
│   │   └── index.ts              # TypeScript type definitions (mirror Pydantic schemas)
│   └── App.test.tsx              # Route rendering tests
├── dist/                         # Build output (gitignored)
├── index.html                    # HTML entry point
├── package.json                  # Dependencies + scripts
├── package-lock.json             # Lockfile
├── tsconfig.json                 # TypeScript config
├── tsconfig.node.json            # TypeScript config for Node/Vite
└── vite.config.ts                # Vite config (proxy, test env)
```

## Key Files

| File | Why It Matters |
|------|---------------|
| `backend/app/services/paper_graph.py` | Central orchestrator — all API flows go through this service |
| `backend/app/services/graph.py` | Core graph algorithm — edge construction, sparsification, community detection |
| `backend/app/services/ranking.py` | Multi-signal scoring logic that determines paper relevance |
| `backend/app/provider/arxiv.py` | Most complex provider — multi-strategy search, XML parsing |
| `backend/app/api/routes.py` | All REST endpoints — the API contract surface |
| `frontend/src/pages/DemoGraphPage.tsx` | Most complex page — graph state, filters, expansion, merging |
| `frontend/src/types/index.ts` | Shared type contract — must stay in sync with backend schemas |
| `frontend/src/api/client.ts` | All backend communication — API client surface |

## Cross-Cutting Concerns

| Concern | Backend | Frontend |
|---------|---------|----------|
| Types/Models | `models/schemas.py` (Pydantic) | `types/index.ts` (TypeScript) |
| API Contract | `api/routes.py` | `api/client.ts` |
| Caching | `core/cache.py` (server-side) | Browser cache / Vite proxy |
| Error Handling | Route-level exception mapping | `client.ts` error parsing |
| Configuration | `core/config.py` (env vars) | `VITE_*` env vars |
