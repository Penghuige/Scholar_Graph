from app.core.cache import TTLCache
from app.core.config import get_settings
from app.provider.openalex import OpenAlexProvider


def test_paper_from_work_handles_missing_source_object():
    provider = OpenAlexProvider(settings=get_settings(), cache=TTLCache())
    work = {
        "id": "https://openalex.org/W123",
        "display_name": "Example Paper",
        "publication_year": 2024,
        "authorships": [],
        "primary_location": {"source": None, "landing_page_url": "https://example.org/paper"},
        "cited_by_count": 12,
        "abstract_inverted_index": None,
        "topics": [],
    }

    paper = provider.paper_from_work(work)
    detail = provider.detail_from_work(work)

    assert paper.venue is None
    assert detail.sourceUrl == "https://example.org/paper"
