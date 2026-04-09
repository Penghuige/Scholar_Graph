from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

from app.provider.openalex import OpenAlexProvider


class RecallService:
    def __init__(self, provider: OpenAlexProvider) -> None:
        self.provider = provider

    async def recall(self, seed_work: dict[str, Any]) -> list[dict[str, Any]]:
        seed_id = self.provider.compact_work_id(seed_work.get("id"))
        merged: dict[str, dict[str, Any]] = {}
        source_tags: dict[str, set[str]] = defaultdict(set)

        async def merge_results(results: list[dict[str, Any]], source: str) -> None:
            for work in results:
                work_id = self.provider.compact_work_id(work.get("id"))
                if not work_id or work_id == seed_id:
                    continue
                if work_id not in merged:
                    merged[work_id] = work
                source_tags[work_id].add(source)

        keyword_queries = self._keyword_queries(seed_work)
        keyword_tasks = [self.provider.search_works(query, per_page=12) for query in keyword_queries[:3]]
        for results in await asyncio.gather(*keyword_tasks):
            await merge_results(results, "keyword")

        related_ids = seed_work.get("related_works", [])[:20]
        related_results = await asyncio.gather(
            *(self.provider.get_work(item) for item in related_ids[:10]),
            return_exceptions=True,
        )
        related_results = [item for item in related_results if isinstance(item, dict)]
        await merge_results(related_results, "related")

        cited_by = await self.provider.get_citing_works(seed_work, limit=15)
        await merge_results(cited_by, "citation")

        referenced_ids = seed_work.get("referenced_works", [])[:10]
        referenced_results = await asyncio.gather(
            *(self.provider.get_work(item) for item in referenced_ids[:8]),
            return_exceptions=True,
        )
        referenced_results = [item for item in referenced_results if isinstance(item, dict)]
        await merge_results(referenced_results, "citation")

        first_author = ((seed_work.get("authorships") or [{}])[0].get("author") or {}).get("id")
        if first_author:
            await merge_results(await self.provider.search_by_author(first_author, limit=10), "author")

        primary_topic = (seed_work.get("primary_topic") or {}).get("id")
        if primary_topic:
            await merge_results(await self.provider.search_by_topic(primary_topic, limit=10), "topic")

        recalled = []
        for work_id, work in merged.items():
            work["recall_sources"] = sorted(source_tags[work_id])
            recalled.append(work)
        return recalled

    def _keyword_queries(self, seed_work: dict[str, Any]) -> list[str]:
        queries: list[str] = []
        title = seed_work.get("display_name") or ""
        if title:
            queries.append(title)

        topic_names = self.provider._extract_topic_names(seed_work)
        if topic_names:
            queries.append(" ".join(topic_names[:3]))

        author_names = [
            author.get("author", {}).get("display_name", "")
            for author in seed_work.get("authorships", [])[:2]
            if author.get("author")
        ]
        if title and author_names:
            queries.append(f"{title} {' '.join(author_names)}")

        return [query for query in queries if query]
