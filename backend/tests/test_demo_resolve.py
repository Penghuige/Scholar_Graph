from __future__ import annotations

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.core.cache import TTLCache
from app.core.config import get_settings
from app.main import app
from app.models.schemas import (
    Author,
    GraphAnalysisResponse,
    GraphEdge,
    GraphNode,
    GraphStats,
    PaperCard,
    PaperDetail,
    Topic,
)
from app.services.paper_graph import PaperGraphService, get_paper_graph_service
from app.services.seed_search import SeedSearchService


class DummyProvider:
    def __init__(self) -> None:
        self.works = {
            "2401.00001v1": self._build_work(
                work_id="2401.00001v1",
                title="LLMRec: Large Language Models with Graph Augmentation for Recommendation",
                doi="10.48550/arXiv.2401.00001",
                year=2024,
                topics=["cs.IR", "cs.AI"],
            ),
            "2401.00002v1": self._build_work(
                work_id="2401.00002v1",
                title="Large Language Models for Recommendation",
                doi="10.48550/arXiv.2401.00002",
                year=2024,
                topics=["cs.IR"],
            ),
            "2401.00003v1": self._build_work(
                work_id="2401.00003v1",
                title="Graph-Augmented Recommendation with Large Language Models",
                doi="10.48550/arXiv.2401.00003",
                year=2023,
                topics=["cs.IR"],
            ),
        }

    async def get_work(self, work_id: str):
        normalized = self.compact_work_id(work_id)
        if normalized not in self.works:
            raise KeyError(f"Paper not found: {work_id}")
        return self.works[normalized]

    async def search_title_candidates(self, query: str, per_page: int | None = None):
        return list(self.works.values())

    async def search_by_doi(self, doi: str, per_page: int | None = None):
        target = (doi or "").strip().lower()
        return [work for work in self.works.values() if (work.get("doi") or "").lower() == target]

    def compact_work_id(self, work_id: str | None) -> str:
        if not work_id:
            return ""
        if "/abs/" in work_id:
            return work_id.rsplit("/abs/", 1)[-1]
        return work_id

    def paper_from_work(self, work, score=None):
        return PaperCard(
            id=self.compact_work_id(work["id"]),
            title=work["display_name"],
            year=work.get("publication_year"),
            authors=[author["author"]["display_name"] for author in work.get("authorships", [])],
            venue=(work.get("primary_location") or {}).get("source", {}).get("display_name"),
            citedByCount=work.get("cited_by_count", 0),
            abstract=work.get("summary"),
            topics=[category["term"] for category in work.get("categories", [])],
            score=score,
        )

    def detail_from_work(self, work, score=None):
        card = self.paper_from_work(work, score=score)
        return PaperDetail(
            **card.model_dump(),
            authorObjects=[
                Author(
                    id=author["author"]["id"],
                    name=author["author"]["display_name"],
                )
                for author in work.get("authorships", [])
            ],
            topicObjects=[Topic(id=category["term"], name=category["term"], score=1.0) for category in work.get("categories", [])],
            doi=work.get("doi"),
            openAlexId=work["id"],
            sourceUrl=(work.get("primary_location") or {}).get("landing_page_url"),
            relatedWorkIds=[],
            referencedWorkIds=[],
        )

    def _build_work(self, work_id: str, title: str, doi: str, year: int, topics: list[str]):
        return {
            "id": f"http://arxiv.org/abs/{work_id}",
            "display_name": title,
            "publication_year": year,
            "summary": f"Summary for {title}",
            "doi": doi,
            "cited_by_count": 0,
            "authorships": [{"author": {"id": "author-1", "display_name": "Author One"}}],
            "categories": [{"term": topic} for topic in topics],
            "primary_location": {
                "source": {"display_name": "arXiv"},
                "landing_page_url": f"https://arxiv.org/abs/{work_id}",
            },
        }


def build_service() -> PaperGraphService:
    provider = DummyProvider()
    service = object.__new__(PaperGraphService)
    service.settings = get_settings()
    service.cache = TTLCache()
    service.provider = provider
    service.seed_search_service = SeedSearchService(provider)
    service.recall_service = None
    service.ranking_service = None
    service.graph_service = None
    return service


def build_graph_analysis(seed_id: str) -> GraphAnalysisResponse:
    paper = PaperDetail(
        id=seed_id,
        title="Resolved Seed Paper",
        year=2024,
        authors=["Author One"],
        venue="arXiv",
        citedByCount=0,
        abstract="Seed abstract",
        topics=["cs.IR"],
        score=1.0,
        authorObjects=[Author(id="author-1", name="Author One")],
        topicObjects=[Topic(id="cs.IR", name="cs.IR", score=1.0)],
        doi="10.48550/arXiv.2401.00001",
        openAlexId=f"http://arxiv.org/abs/{seed_id}",
        sourceUrl=f"https://arxiv.org/abs/{seed_id}",
        relatedWorkIds=[],
        referencedWorkIds=[],
    )
    return GraphAnalysisResponse(
        inputRef={"paperId": seed_id, "doi": None, "title": None},
        resolvedBy="paper_id",
        resolvedSeed=paper,
        seed=paper,
        nodes=[
            GraphNode(
                id=seed_id,
                label="Resolved Seed Paper",
                year=2024,
                size=30,
                color="#0F766E",
                score=1.0,
                isSeed=True,
                community=0,
                citedByCount=0,
            )
        ],
        edges=[GraphEdge(source=seed_id, target="2401.00002v1", weight=0.52, relationType="content-similarity")],
        communities={0: [seed_id]},
        rankedPapers=[
            PaperCard(
                id="2401.00002v1",
                title="Large Language Models for Recommendation",
                year=2024,
                authors=["Author One"],
                venue="arXiv",
                citedByCount=0,
                abstract="Candidate abstract",
                topics=["cs.IR"],
                score=0.77,
            )
        ],
        stats=GraphStats(nodeCount=1, edgeCount=1, maxScore=1.0, minScore=1.0),
    )


def test_resolve_prefers_paper_id_over_doi_and_title():
    service = build_service()

    result = run_async(
        service.resolve_paper(
            paper_id="2401.00001v1",
            doi="10.48550/arXiv.2401.99999",
            title="Large Language Models for Recommendation",
        )
    )

    assert result.resolvedBy == "paper_id"
    assert result.resolvedPaper.id == "2401.00001v1"
    assert result.similarCandidates == []


def test_resolve_falls_back_from_missing_doi_to_title_candidates():
    service = build_service()

    result = run_async(
        service.resolve_paper(
            doi="10.48550/arXiv.9999.99999",
            title="LLMRec: Large Language Models with Graph Augmentation for Recommendation",
        )
    )

    assert result.resolvedBy == "title"
    assert result.resolvedPaper.id == "2401.00001v1"
    assert result.similarCandidates
    assert "fell back to title matching" in (result.resolvedPaper.relationSummary or "")


def test_resolve_by_title_returns_best_match_and_similar_candidates():
    service = build_service()

    result = run_async(service.resolve_paper(title="Large Language Models Graph Recommendation"))

    assert result.resolvedBy == "title"
    assert result.resolvedPaper.id in {"2401.00001v1", "2401.00003v1", "2401.00002v1"}
    assert isinstance(result.similarCandidates, list)


def test_resolve_endpoint_surfaces_missing_doi_as_404():
    class FailingService:
        async def resolve_paper(self, paper_id=None, doi=None, title=None):
            raise KeyError('Unable to resolve DOI "10.1/not-found" to an arXiv paper.')

    app.dependency_overrides[get_paper_graph_service] = lambda: FailingService()
    client = TestClient(app)

    response = client.get("/api/papers/resolve", params={"doi": "10.1/not-found"})

    app.dependency_overrides.clear()
    assert response.status_code == 404
    assert "Unable to resolve DOI" in response.json()["detail"]


def test_graph_analysis_endpoint_returns_resolved_seed_and_graph_payload():
    class DemoService:
        async def graph_analysis(self, paper_id=None, doi=None, title=None, k=40, min_edge_weight=0.25):
            return build_graph_analysis(paper_id or "2401.00001v1")

    app.dependency_overrides[get_paper_graph_service] = lambda: DemoService()
    client = TestClient(app)

    response = client.get("/api/graph-analysis", params={"paper_id": "2401.00001v1"})

    app.dependency_overrides.clear()
    body = response.json()
    assert response.status_code == 200
    assert body["resolvedBy"] == "paper_id"
    assert body["resolvedSeed"]["id"] == "2401.00001v1"
    assert body["nodes"][0]["isSeed"] is True
    assert body["rankedPapers"][0]["id"] == "2401.00002v1"


def test_get_graph_reuses_cached_graph_result():
    service = build_service()
    service.provider.get_work = AsyncMock(
        return_value=service.provider.works["2401.00001v1"],
    )
    service._build_graph_from_work = AsyncMock(return_value=build_graph_analysis("2401.00001v1"))

    first = run_async(service.get_graph("2401.00001v1", k=40, min_edge_weight=0.25))
    second = run_async(service.get_graph("2401.00001v1", k=40, min_edge_weight=0.25))

    assert first.seed.id == "2401.00001v1"
    assert second.seed.id == "2401.00001v1"
    assert service.provider.get_work.await_count == 1
    assert service._build_graph_from_work.await_count == 1


def run_async(awaitable):
    import asyncio

    return asyncio.run(awaitable)
