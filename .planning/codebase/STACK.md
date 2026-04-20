# Tech Stack

## Runtime & Languages

| Layer | Language | Version |
|-------|----------|---------|
| Backend | Python | 3.10+ (uses `str \| None` union syntax) |
| Frontend | TypeScript | ^5.4.5 |

## Backend Stack

| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| Web Framework | FastAPI | 0.115.0 | REST API server |
| ASGI Server | Uvicorn | 0.30.6 | HTTP server with standard extras |
| HTTP Client | httpx | 0.27.2 | Async HTTP calls to arXiv/OpenAlex APIs |
| Data Validation | Pydantic | 2.9.2 | Schema models, settings |
| Settings | pydantic-settings | 2.5.2 | Environment-based configuration |
| Graph Algorithms | NetworkX | 3.4.1 | Louvain community detection |
| Testing | pytest | 8.3.3 | Test runner |
| Async Testing | pytest-asyncio | 0.24.0 | Async test support |

**Optional (runtime lazy-load):**
- `sentence-transformers` — semantic embedding model (disabled by default, controlled by `SCHOLAR_SEMANTIC_MODEL_ENABLED`)

## Frontend Stack

| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| UI Framework | React | ^18.3.1 | Component rendering |
| Router | react-router-dom | ^6.30.1 | Client-side routing |
| Charting | ECharts | ^5.5.1 | Force-directed graph visualization |
| ECharts React Wrapper | echarts-for-react | ^3.0.2 | React integration for ECharts |
| Icons | lucide-react | ^1.8.0 | Icon library |
| Build Tool | Vite | ^4.5.5 | Dev server + bundler |
| Testing | Vitest | ^0.34.6 | Unit test runner |
| Test Utilities | @testing-library/react | ^14.3.1 | Component testing |
| DOM Environment | jsdom | ^21.1.2 | DOM simulation for tests |

## Build & Dev Tools

| Tool | Purpose |
|------|---------|
| `pip` + `requirements.txt` | Backend dependency management |
| `npm` + `package-lock.json` | Frontend dependency management |
| `vite` | Frontend dev server with HMR and API proxy |
| `pytest` | Backend test runner |
| `vitest` | Frontend test runner |
| `.cmd`/`.ps1` scripts | Windows dev environment automation |

## Development Environment

- **Backend dev server**: `uvicorn app.main:app --reload` (port 8000)
- **Frontend dev server**: `vite` (port 5173, proxies `/api` to backend)
- **One-click start**: `start-dev.cmd` / `start-dev.ps1` (creates venv, installs deps, starts both servers)
- **One-click stop**: `stop-dev.cmd` / `stop-dev.ps1`

## Configuration

- Backend uses `pydantic-settings` with `SCHOLAR_` env prefix and `.env` file support
- Frontend uses `VITE_` env prefix (e.g., `VITE_API_BASE_URL`)
- Default data source: `arxiv` (switchable to `openalex` via `SCHOLAR_PAPER_DATA_SOURCE`)
