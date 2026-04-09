from __future__ import annotations

from app.core.cache import TTLCache
from app.core.config import Settings
from app.provider.arxiv import ArxivProvider
from app.provider.openalex import OpenAlexProvider


def build_paper_provider(settings: Settings, cache: TTLCache):
    if settings.paper_data_source.lower() == "openalex":
        return OpenAlexProvider(settings=settings, cache=cache)
    return ArxivProvider(settings=settings, cache=cache)
