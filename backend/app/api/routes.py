from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.circuit_breaker import CircuitBreakerOpenError
from app.models.schemas import (
    GraphAnalysisResponse,
    GraphResponse,
    PaperDetail,
    PaperResolveResponse,
    PaperSearchResponse,
)
from app.provider.arxiv import ArxivError
from app.provider.openalex import OpenAlexError
from app.services.paper_graph import PaperGraphService, get_paper_graph_service


router = APIRouter()
DATA_PROVIDER_ERRORS = (OpenAlexError, ArxivError)


@router.get("/papers/search", response_model=PaperSearchResponse)
async def search_papers(
    q: str = Query(..., min_length=2, description="Paper title or keywords"),
    service: PaperGraphService = Depends(get_paper_graph_service),
) -> PaperSearchResponse:
    try:
        return await service.search_papers(q)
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
