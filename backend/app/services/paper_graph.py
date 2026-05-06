from __future__ import annotations

from functools import lru_cache

from app.core.cache import TTLCache
from app.core.config import get_settings
from app.core.database import Database, get_database
from app.models.schemas import (
    GraphAnalysisResponse,
    GraphResponse,
    PaperDetail,
    PaperInputRef,
    PaperResolveResponse,
    PaperSearchResponse,
    SearchCandidate,
)
from app.provider.factory import build_paper_provider
from app.services.bookmark import BookmarkService
from app.services.graph import GraphService
from app.services.ranking import RankingService
from app.services.recall import RecallService
from app.services.seed_search import SeedSearchService
from app.services.semantic import SemanticScorer


class PaperGraphService:
    def __init__(self) -> None:
        settings = get_settings()
        cache = TTLCache(
            settings.cache_ttl_seconds,
            persist_dir=settings.persistent_cache_dir if settings.persistent_cache_enabled else None,
        )
        provider = build_paper_provider(settings=settings, cache=cache)
        db = get_database()
        semantic_scorer = SemanticScorer(
            settings.semantic_model_name,
            enabled=True,
        )

        self.settings = settings
        self.cache = cache
        self.provider = provider
        self._bookmark_service = BookmarkService(db)
        self.recall_service = RecallService(provider)
        self.ranking_service = RankingService(provider, semantic_scorer)
        self.graph_service = GraphService(provider, settings)
        self.seed_search_service = SeedSearchService(provider)

    async def search_papers(self, query: str) -> PaperSearchResponse:
        normalized = (query or "").strip()
        cache_key = f"seed-search::{normalized.lower()}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        result = await self.seed_search_service.search(normalized)
        await self.cache.set(cache_key, result, ttl_seconds=self.settings.cache_ttl_seconds)
        return result

    async def get_paper_detail(self, paper_id: str) -> PaperDetail:
        normalized = (paper_id or "").strip()
        cache_key = f"paper-detail::{normalized}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        work = await self.provider.get_work(paper_id)
        detail = self.provider.detail_from_work(work)
        await self.cache.set(cache_key, detail, ttl_seconds=self.settings.cache_ttl_seconds)
        return detail

    async def get_graph(self, paper_id: str, k: int = 40, min_edge_weight: float = 0.25) -> GraphResponse:
        normalized = (paper_id or "").strip()
        cache_key = f"graph::{normalized}::{k}::{min_edge_weight:.3f}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        seed_work = await self.provider.get_work(normalized)
        graph = await self._build_graph_from_work(seed_work=seed_work, k=k, min_edge_weight=min_edge_weight)
        await self.cache.set(cache_key, graph, ttl_seconds=self.settings.cache_ttl_seconds)
        return graph

    async def expand_graph(self, paper_id: str, node_id: str, k: int = 12, min_edge_weight: float = 0.2) -> GraphResponse:
        normalized_seed = (paper_id or "").strip()
        normalized_node = (node_id or "").strip()
        cache_key = f"graph-expand::{normalized_seed}::{normalized_node}::{k}::{min_edge_weight:.3f}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        seed_work = await self.provider.get_work(normalized_node)
        graph = await self._build_graph_from_work(seed_work=seed_work, k=k, min_edge_weight=min_edge_weight)
        graph.seed.relationSummary = f"Expanded around node {node_id}; original seed paper is {paper_id}."
        await self.cache.set(cache_key, graph, ttl_seconds=self.settings.cache_ttl_seconds)
        return graph

    async def resolve_paper(
        self,
        paper_id: str | None = None,
        doi: str | None = None,
        title: str | None = None,
    ) -> PaperResolveResponse:
        input_ref = self._build_input_ref(paper_id=paper_id, doi=doi, title=title)
        cache_key = (
            f"paper-resolve::{input_ref.paperId or ''}::{input_ref.doi or ''}::{(input_ref.title or '').lower()}"
        )
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        resolved_by, resolved_paper, similar_candidates, _ = await self._resolve_paper_internal(
            paper_id=paper_id,
            doi=doi,
            title=title,
        )
        result = PaperResolveResponse(
            inputRef=input_ref,
            resolvedBy=resolved_by,
            resolvedPaper=resolved_paper,
            similarCandidates=similar_candidates,
        )
        await self.cache.set(cache_key, result, ttl_seconds=self.settings.cache_ttl_seconds)
        return result

    async def graph_analysis(
        self,
        paper_id: str | None = None,
        doi: str | None = None,
        title: str | None = None,
        k: int = 40,
        min_edge_weight: float = 0.25,
    ) -> GraphAnalysisResponse:
        input_ref = self._build_input_ref(paper_id=paper_id, doi=doi, title=title)
        cache_key = (
            "graph-analysis::"
            f"{input_ref.paperId or ''}::{input_ref.doi or ''}::{(input_ref.title or '').lower()}::{k}::{min_edge_weight:.3f}"
        )
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        resolved_by, resolved_paper, _, resolved_work = await self._resolve_paper_internal(
            paper_id=paper_id,
            doi=doi,
            title=title,
        )
        if resolved_work is not None:
            graph = await self._build_graph_from_work(seed_work=resolved_work, k=k, min_edge_weight=min_edge_weight)
        else:
            graph = await self.get_graph(resolved_paper.id, k=k, min_edge_weight=min_edge_weight)
        result = GraphAnalysisResponse(
            inputRef=input_ref,
            resolvedBy=resolved_by,
            resolvedSeed=graph.seed,
            **graph.model_dump(),
        )
        await self.cache.set(cache_key, result, ttl_seconds=self.settings.cache_ttl_seconds)
        return result

    async def _build_graph_from_work(
        self,
        seed_work: dict,
        k: int,
        min_edge_weight: float,
    ) -> GraphResponse:
        seed_detail = self.provider.detail_from_work(seed_work, score=1.0)
        recalled = await self.recall_service.recall(seed_work)
        ranked_items = self.ranking_service.rank(seed_work, recalled, limit=k)
        return self.graph_service.build_graph(seed_detail, ranked_items, min_edge_weight=min_edge_weight)

    async def _resolve_paper_internal(
        self,
        paper_id: str | None = None,
        doi: str | None = None,
        title: str | None = None,
    ) -> tuple[str, PaperDetail, list[SearchCandidate], dict | None]:
        normalized_paper_id = (paper_id or "").strip()
        normalized_doi = (doi or "").strip()
        normalized_title = (title or "").strip()

        if normalized_paper_id:
            detail = await self.get_paper_detail(normalized_paper_id)
            detail.relationSummary = detail.relationSummary or "Resolved directly from paper_id."
            return "paper_id", detail, [], None

        if normalized_doi:
            detail = await self._resolve_by_doi(normalized_doi)
            if detail is not None:
                detail.relationSummary = detail.relationSummary or "Resolved from DOI lookup."
                return "doi", detail, [], None
            if normalized_title:
                resolved_by, resolved_paper, similar_candidates, matched_work = await self._resolve_by_title(normalized_title)
                resolved_paper.relationSummary = (
                    f'DOI "{normalized_doi}" was not found in arXiv; fell back to title matching.'
                )
                return resolved_by, resolved_paper, similar_candidates, matched_work
            raise KeyError(f'Unable to resolve DOI "{normalized_doi}" to an arXiv paper.')

        if normalized_title:
            return await self._resolve_by_title(normalized_title)

        raise ValueError("Provide at least one of paper_id, doi, or title.")

    async def _resolve_by_doi(self, doi: str) -> PaperDetail | None:
        if not hasattr(self.provider, "search_by_doi"):
            return None
        works = await self.provider.search_by_doi(doi, per_page=5)
        if not works:
            return None

        normalized_target = self._normalize_doi(doi)
        best_work = works[0]
        for work in works:
            candidate_doi = self._normalize_doi(work.get("doi"))
            if candidate_doi and candidate_doi == normalized_target:
                best_work = work
                break
        return self.provider.detail_from_work(best_work, score=1.0)

    async def _resolve_by_title(self, title: str) -> tuple[str, PaperDetail, list[SearchCandidate], dict | None]:
        search_result, matched_work = await self.seed_search_service.search_with_match_work(title)
        if search_result.matchedPaper is None:
            raise KeyError(f'Unable to resolve title "{title}" to an arXiv paper.')

        if matched_work is not None:
            detail = self.provider.detail_from_work(matched_work, score=1.0)
            detail.relationSummary = (
                search_result.matchedPaper.relationSummary or "Resolved from title matching."
            )
            return "title", detail, search_result.similarPapers, matched_work

        detail = await self.get_paper_detail(search_result.matchedPaper.id)
        detail.relationSummary = (
            search_result.matchedPaper.relationSummary or "Resolved from title matching."
        )
        return "title", detail, search_result.similarPapers, None

    def _build_input_ref(
        self,
        paper_id: str | None = None,
        doi: str | None = None,
        title: str | None = None,
    ) -> PaperInputRef:
        return PaperInputRef(
            paperId=(paper_id or "").strip() or None,
            doi=(doi or "").strip() or None,
            title=(title or "").strip() or None,
        )

    def _normalize_doi(self, value: str | None) -> str:
        return (value or "").strip().lower().removeprefix("https://doi.org/").removeprefix("http://doi.org/")

    async def get_recommendations(self, session_id: str, limit: int = 10):
        """Get paper recommendations based on bookmarked papers."""
        from app.services.recommendations import RecommendationsService

        svc = RecommendationsService(self)
        return await svc.get_recommendations(session_id, limit)


@lru_cache
def get_paper_graph_service() -> PaperGraphService:
    return PaperGraphService()
