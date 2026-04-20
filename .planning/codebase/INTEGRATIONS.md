# Integrations

## External APIs

### arXiv API (Primary Data Source)

| Property | Value |
|----------|-------|
| Base URL | `https://export.arxiv.org/api` |
| Auth | None (public API) |
| Rate Limits | Undocumented; configurable timeout (default 20s) |
| Data Format | XML (Atom feed) |
| Config Key | `SCHOLAR_ARXIV_BASE_URL` |

**Endpoints used:**
- `GET /query?search_query=...&start=0&max_results=N&sortBy=relevance&sortOrder=descending` — Search papers by keyword, title, author, or category
- `GET /query?id_list=<arxiv_id>` — Fetch a specific paper by ID

**Search strategies in arXiv mode** (`ArxivProvider.search_title_candidates`):
1. Exact title phrase in `ti:` field
2. All-field exact phrase `all:`
3. Title AND with significant tokens
4. All-field AND with significant tokens
5. Short-focus AND (top 3 longest tokens)
6. Title OR with tokens

Results are merged with deduplication across multiple query strategies, with early termination if enough results are found.

**Limitations:**
- No citation data (arXiv doesn't provide citation counts or reference lists)
- `cited_by_count` always 0 in arXiv mode
- `related_works` and `referenced_works` always empty
- `get_citing_works()` returns empty list

### OpenAlex API (Alternative Data Source)

| Property | Value |
|----------|-------|
| Base URL | `https://api.openalex.org` |
| Auth | Polite pool via `mailto` parameter (optional) |
| Rate Limits | 10 req/s (polite pool: 100 req/s with mailto) |
| Data Format | JSON |
| Config Keys | `SCHOLAR_OPENALEX_BASE_URL`, `SCHOLAR_OPENALEX_MAILTO`, `SCHOLAR_OPENALEX_TIMEOUT_SECONDS` |

**Endpoints used:**
- `GET /works?search=...&per-page=N&sort=relevance_score:desc` — Search papers
- `GET /works/<id>` — Get specific work by OpenAlex ID
- `GET /works?filter=authorships.author.id:<id>&sort=cited_by_count:desc` — Search by author
- `GET /works?filter=primary_topic.id:<id>&sort=cited_by_count:desc` — Search by topic
- `GET <cited_by_api_url>?per-page=N` — Get citing works (from `cited_by_api_url` field)

**Features unavailable in arXiv mode:**
- Full citation network (referenced_works, related_works, cited_by_api_url)
- Citation counts
- Abstract reconstruction from inverted index
- Topic/author-based recall strategies

## Internal API Contract

All endpoints are prefixed with `/api`. The backend runs on FastAPI; the frontend communicates via `fetch()`.

### `GET /api/papers/search`

Search papers by title/keywords.

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `q` | string | Yes (min 2 chars) | Search query |

**Response:** `PaperSearchResponse`
```json
{
  "query": "attention is all you need",
  "normalizedQuery": "attention is all you need",
  "matchedPaper": { "id": "...", "title": "...", "titleSimilarity": 1.0, "matchType": "exact", ... },
  "similarPapers": [...]
}
```

### `GET /api/papers/resolve`

Resolve a paper by ID, DOI, or title (at least one required).

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `paper_id` | string | No | arXiv or OpenAlex paper ID |
| `doi` | string | No | DOI identifier |
| `title` | string | No | Paper title (fuzzy matched) |

**Response:** `PaperResolveResponse`
```json
{
  "inputRef": { "paperId": "...", "doi": "...", "title": "..." },
  "resolvedBy": "paper_id" | "doi" | "title",
  "resolvedPaper": { "id": "...", "title": "...", "doi": "...", ... },
  "similarCandidates": [...]
}
```

### `GET /api/papers/{paper_id}`

Get paper detail by ID.

**Response:** `PaperDetail` (extends `PaperCard` with author/topic objects, DOI, references)

### `GET /api/graph-analysis`

Resolve a paper and build its knowledge graph in one call.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `paper_id` | string | - | Paper ID |
| `doi` | string | - | DOI |
| `title` | string | - | Title |
| `k` | int | 40 (10-80) | Max nodes |
| `min_edge_weight` | float | 0.25 (0-1) | Minimum edge weight |

**Response:** `GraphAnalysisResponse` (extends `GraphResponse` with inputRef, resolvedBy, resolvedSeed)

### `GET /api/graphs/{paper_id}`

Get knowledge graph for a known paper ID.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `k` | int | 40 (10-80) | Max nodes |
| `min_edge_weight` | float | 0.25 (0-1) | Minimum edge weight |

**Response:** `GraphResponse`
```json
{
  "seed": { "id": "...", "title": "..." },
  "nodes": [{ "id": "...", "label": "...", "size": 30, "color": "#...", "score": 1.0, "isSeed": true, "community": 0, "citedByCount": 0 }],
  "edges": [{ "source": "...", "target": "...", "weight": 0.6, "relationType": "direct-citation / shared-topic" }],
  "communities": { "0": ["id1", "id2"], "1": ["id3"] },
  "rankedPapers": [...],
  "stats": { "nodeCount": 10, "edgeCount": 12, "maxScore": 1.0, "minScore": 0.3 }
}
```

### `GET /api/graphs/{paper_id}/expand`

Expand a knowledge graph around a specific node.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `node_id` | string | Required | Node to expand from |
| `k` | int | 12 (5-30) | Max new nodes |
| `min_edge_weight` | float | 0.2 (0-1) | Minimum edge weight |

### Health & Info

- `GET /` — Service info JSON
- `GET /health` — Health check (`{"status": "ok"}`)
- `GET /docs` — Auto-generated Swagger UI

## Third-Party Services

| Service | Purpose | When Used |
|---------|---------|-----------|
| NetworkX | Louvain community detection | Graph building (optional; falls back to BFS-based community detection) |
| sentence-transformers | Semantic similarity scoring | Optional; disabled by default (`SCHOLAR_SEMANTIC_MODEL_ENABLED=false`) |

## Data Sources

### Data Flow: Search → Graph

```
User Query (title/DOI/ID)
  ↓
API Route (routes.py)
  ↓
PaperGraphService (paper_graph.py)
  ↓
SeedSearchService (seed_search.py) — title matching via provider
  ↓
RecallService (recall.py) — gathers related papers from multiple strategies:
  - Keyword search on title + topics + authors
  - Related works (OpenAlex only)
  - Cited-by papers (OpenAlex only)
  - Referenced works (OpenAlex only)
  - First author's other works
  - Same topic papers
  ↓
RankingService (ranking.py) — multi-signal scoring:
  - Semantic similarity (35%)
  - Citation relation (25%)
  - Structural similarity (20%)
  - Topical/author overlap (10%)
  - Recency/impact (10%)
  ↓
GraphService (graph.py) — builds and prunes graph:
  - Edge construction (citation, bibliographic coupling, co-citation, shared author/topic, content similarity)
  - Edge sparsification (degree limits, max edges)
  - Community detection (Louvain or BFS fallback)
  - Node sizing and coloring
```

### Provider Selection

The active provider is determined by `SCHOLAR_PAPER_DATA_SOURCE` (default: `arxiv`):
- `arxiv` → `ArxivProvider` — no citation network, relies on content similarity
- `openalex` → `OpenAlexProvider` — full citation network, richer metadata

### Caching

All API responses are cached with a TTL (default 30 min):
- In-memory: `dict`-based `TTLCache` with `asyncio.Lock`
- Persistent: Pickle-serialized cache files in `backend/.cache/api-cache/` (SHA-256 key hashing)
