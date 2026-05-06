from collections import deque

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.core.circuit_breaker import CircuitBreakerOpenError
from app.core.middleware import UUID_RE
from app.models.schemas import (
    BookmarkListResponse,
    BookmarkToggleResponse,
    CitationPathResponse,
    ClearHistoryResponse,
    GraphAnalysisResponse,
    GraphResponse,
    PaperDetail,
    PaperResolveResponse,
    PaperSearchResponse,
    RecommendationsResponse,
    SearchHistoryEntry,
    SearchHistoryResponse,
)
from app.provider.arxiv import ArxivError
from app.provider.openalex import OpenAlexError
from app.services.bookmark import BookmarkService, get_bookmark_service
from app.services.citation_formatter import CitationFormatter
from app.services.history import SearchHistoryService, get_search_history_service
from app.services.paper_graph import PaperGraphService, get_paper_graph_service


router = APIRouter()
DATA_PROVIDER_ERRORS = (OpenAlexError, ArxivError)


def _get_session_id(request: Request) -> str:
    session_id = request.headers.get("x-session-id", "")
    if not session_id or not UUID_RE.match(session_id):
        raise HTTPException(status_code=400, detail="有效的 X-Session-Id 请求头是必需的")
    return session_id


@router.get("/papers/search", response_model=PaperSearchResponse)
async def search_papers(
    q: str = Query(..., min_length=2, description="Paper title or keywords"),
    request: Request = None,
    service: PaperGraphService = Depends(get_paper_graph_service),
    history_service: SearchHistoryService = Depends(get_search_history_service),
) -> PaperSearchResponse:
    try:
        result = await service.search_papers(q)
        # Auto-record search history
        session_id = request.headers.get("x-session-id", "")
        if session_id and UUID_RE.match(session_id):
            result_count = len(result.similarPapers) + (1 if result.matchedPaper else 0)
            await history_service.record_search(session_id, q, result_count)
        return result
    except CircuitBreakerOpenError:
        raise HTTPException(status_code=503, detail="服务暂时不可用，请稍后重试") from None
    except DATA_PROVIDER_ERRORS as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/papers/resolve", response_model=PaperResolveResponse)
async def resolve_paper(
    paper_id: str | None = Query(default=None),
    doi: str | None = Query(default=None),
    title: str | None = Query(default=None),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> PaperResolveResponse:
    try:
        return await service.resolve_paper(paper_id=paper_id, doi=doi, title=title)
    except CircuitBreakerOpenError:
        raise HTTPException(status_code=503, detail="服务暂时不可用，请稍后重试") from None
    except DATA_PROVIDER_ERRORS as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/papers/{paper_id:path}/cite")
async def get_citation(
    paper_id: str,
    format: str = Query("bibtex", regex="^(bibtex|apa|mla)$"),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> dict:
    """Return a formatted citation for a paper in BibTeX, APA, or MLA style."""
    try:
        paper = await service.get_paper_detail(paper_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Paper not found")

    formatter = CitationFormatter()
    fmt_method = getattr(formatter, f"format_{format}")
    citation = fmt_method(paper)
    return {"citation": citation, "format": format}


@router.get("/papers/{paper_id:path}", response_model=PaperDetail)
async def get_paper(
    paper_id: str,
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> PaperDetail:
    try:
        return await service.get_paper_detail(paper_id)
    except CircuitBreakerOpenError:
        raise HTTPException(status_code=503, detail="服务暂时不可用，请稍后重试") from None
    except DATA_PROVIDER_ERRORS as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/graph-analysis", response_model=GraphAnalysisResponse)
async def graph_analysis(
    paper_id: str | None = Query(default=None),
    doi: str | None = Query(default=None),
    title: str | None = Query(default=None),
    k: int = Query(40, ge=10, le=80),
    min_edge_weight: float = Query(0.25, ge=0.0, le=1.0),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> GraphAnalysisResponse:
    try:
        return await service.graph_analysis(
            paper_id=paper_id,
            doi=doi,
            title=title,
            k=k,
            min_edge_weight=min_edge_weight,
        )
    except CircuitBreakerOpenError:
        raise HTTPException(status_code=503, detail="服务暂时不可用，请稍后重试") from None
    except DATA_PROVIDER_ERRORS as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/graphs/{paper_id:path}/expand", response_model=GraphResponse)
async def expand_graph(
    paper_id: str,
    node_id: str = Query(..., description="Node id to expand from"),
    k: int = Query(12, ge=5, le=30),
    min_edge_weight: float = Query(0.2, ge=0.0, le=1.0),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> GraphResponse:
    try:
        return await service.expand_graph(
            paper_id=paper_id,
            node_id=node_id,
            k=k,
            min_edge_weight=min_edge_weight,
        )
    except CircuitBreakerOpenError:
        raise HTTPException(status_code=503, detail="服务暂时不可用，请稍后重试") from None
    except DATA_PROVIDER_ERRORS as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/graphs/{paper_id:path}", response_model=GraphResponse)
async def get_graph(
    paper_id: str,
    k: int = Query(40, ge=10, le=80),
    min_edge_weight: float = Query(0.25, ge=0.0, le=1.0),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> GraphResponse:
    try:
        return await service.get_graph(paper_id=paper_id, k=k, min_edge_weight=min_edge_weight)
    except CircuitBreakerOpenError:
        raise HTTPException(status_code=503, detail="服务暂时不可用，请稍后重试") from None
    except DATA_PROVIDER_ERRORS as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc





@router.post("/bookmarks/{paper_id:path}", response_model=BookmarkToggleResponse)
async def toggle_bookmark(
    paper_id: str,
    request: Request,
    service: BookmarkService = Depends(get_bookmark_service),
) -> BookmarkToggleResponse:
    session_id = _get_session_id(request)
    is_bookmarked = await service.toggle_bookmark(session_id, paper_id)
    return BookmarkToggleResponse(paper_id=paper_id, is_bookmarked=is_bookmarked)


@router.get("/bookmarks", response_model=BookmarkListResponse)
async def list_bookmarks(
    request: Request,
    service: BookmarkService = Depends(get_bookmark_service),
) -> BookmarkListResponse:
    session_id = _get_session_id(request)
    paper_ids = await service.list_bookmarks(session_id)
    return BookmarkListResponse(session_id=session_id, paper_ids=paper_ids)


@router.get("/bookmarks/{paper_id:path}/status")
async def bookmark_status(
    paper_id: str,
    request: Request,
    service: BookmarkService = Depends(get_bookmark_service),
) -> dict:
    session_id = _get_session_id(request)
    is_bookmarked = await service.is_bookmarked(session_id, paper_id)
    return {"paper_id": paper_id, "is_bookmarked": is_bookmarked}


@router.get("/history", response_model=SearchHistoryResponse)
async def list_search_history(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    service: SearchHistoryService = Depends(get_search_history_service),
) -> SearchHistoryResponse:
    session_id = _get_session_id(request)
    rows = await service.list_history(session_id, limit=limit)
    entries = [SearchHistoryEntry(**row) for row in rows]
    return SearchHistoryResponse(session_id=session_id, history=entries)


@router.delete("/history", response_model=ClearHistoryResponse)
async def clear_search_history(
    request: Request,
    service: SearchHistoryService = Depends(get_search_history_service),
) -> ClearHistoryResponse:
    session_id = _get_session_id(request)
    await service.clear_history(session_id)
    return ClearHistoryResponse(session_id=session_id, cleared=True)


@router.get("/papers/citation-path", response_model=CitationPathResponse)
async def get_citation_path(
    paperA: str = Query(..., description="OpenAlex ID of source paper (e.g. W123456)"),
    paperB: str = Query(..., description="OpenAlex ID of target paper (e.g. W789012)"),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> CitationPathResponse:
    # Validate OpenAlex IDs
    if not paperA.startswith("W") or not paperB.startswith("W"):
        raise HTTPException(status_code=400, detail="Citation path requires OpenAlex paper IDs")
    if paperA == paperB:
        raise HTTPException(status_code=400, detail="Cannot find path from paper to itself")

    # BFS on directed citation graph (A -> B when A references B)
    visited: set[str] = {paperA}
    queue = deque([(paperA, [paperA])])

    while queue:
        current, path = queue.popleft()
        if len(path) > 10:
            # max depth cap
            continue

        # Get paper details for current (referenced_works + related_works edges)
        try:
            paper = await service.get_paper_detail(current)
        except Exception:
            continue

        # Explore neighbors (both references and related works)
        neighbors = (paper.referencedWorkIds or []) + (paper.relatedWorkIds or [])

        for neighbor in neighbors:
            if neighbor == paperB:
                full_path = path + [neighbor]
                return CitationPathResponse(
                    path=[{"id": pid} for pid in full_path],
                    hops=len(full_path) - 1,
                )
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))

    return CitationPathResponse(path=[], hops=0)


@router.get("/recommendations", response_model=RecommendationsResponse)
async def get_recommendations(
    limit: int = Query(10, ge=1, le=30),
    request: Request = None,
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> RecommendationsResponse:
    session_id = _get_session_id(request)
    return await service.get_recommendations(session_id, limit)
