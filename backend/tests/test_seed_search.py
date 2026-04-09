import pytest

from app.services.seed_search import SeedSearchService, normalize_title, title_similarity


class DummyProvider:
    def __init__(self, works):
        self.works = works

    async def search_title_candidates(self, query: str, per_page: int | None = None):
        return self.works

    def paper_from_work(self, work, score=None):
        from app.models.schemas import PaperCard

        return PaperCard(
            id=work["id"],
            title=work["display_name"],
            year=work.get("publication_year"),
            authors=[author.get("author", {}).get("display_name", "") for author in work.get("authorships", [])],
            venue="arXiv",
            citedByCount=0,
            abstract=work.get("summary"),
            topics=[topic.get("display_name", "") for topic in work.get("topics", [])],
            score=score,
        )


def build_work(work_id: str, title: str):
    return {
        "id": work_id,
        "display_name": title,
        "publication_year": 2024,
        "authorships": [{"author": {"display_name": "Author A"}}],
        "topics": [{"display_name": "cs.IR"}],
        "summary": "summary",
    }


def test_normalize_title_removes_case_and_punctuation():
    assert normalize_title("LLMRec: Large Language Models!") == "llmrec large language models"


def test_title_similarity_prefers_exact_titles():
    exact = title_similarity(
        "LLMRec: Large Language Models with Graph Augmentation for Recommendation",
        "LLMRec: Large Language Models with Graph Augmentation for Recommendation",
    )
    near = title_similarity(
        "LLMRec: Large Language Models with Graph Augmentation for Recommendation",
        "Large Language Models for Recommendation",
    )

    assert exact == 1.0
    assert near < exact


@pytest.mark.asyncio
async def test_seed_search_returns_best_match_and_similar_candidates():
    works = [
        build_work("1", "LLMRec: Large Language Models with Graph Augmentation for Recommendation"),
        build_work("2", "Large Language Models for Recommendation"),
        build_work("3", "Graph-Augmented Recommendation with Large Language Models"),
    ]
    service = SeedSearchService(DummyProvider(works))

    result = await service.search("LLMRec: Large Language Models with Graph Augmentation for Recommendation")

    assert result.matchedPaper is not None
    assert result.matchedPaper.id == "1"
    assert result.matchedPaper.matchType == "exact"
    assert result.similarPapers


@pytest.mark.asyncio
async def test_seed_search_returns_fallback_candidates_when_similarity_is_low():
    works = [
        build_work("10", "Graph Recommendation with Retrieval"),
        build_work("11", "Language Models for Knowledge Discovery"),
    ]
    service = SeedSearchService(DummyProvider(works))

    result = await service.search("A paper title that is not quite right")

    assert result.matchedPaper is None
    assert len(result.similarPapers) == 2
    assert result.similarPapers[0].matchType == "candidate"
