from __future__ import annotations

import asyncio
import math
import re
from datetime import datetime
from typing import Any
from xml.etree import ElementTree as ET

import httpx

from app.core.cache import TTLCache
from app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError
from app.core.config import Settings
from app.core.retry import make_retry_decorator
from app.models.schemas import Author, PaperCard, PaperDetail, Topic


ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
WHITESPACE_RE = re.compile(r"\s+")


class ArxivError(RuntimeError):
    pass


class ArxivProvider:
    def __init__(self, settings: Settings, cache: TTLCache) -> None:
        self.settings = settings
        self.cache = cache
        self._client = httpx.AsyncClient(
            base_url=settings.arxiv_base_url,
            timeout=settings.openalex_timeout_seconds,
            headers={"User-Agent": "ScholarGraph/0.1"},
        )
        self._retry = make_retry_decorator(
            max_attempts=settings.retry_max_attempts,
            backoff_base=settings.retry_backoff_base,
            backoff_max=settings.retry_backoff_max,
        )
        self._circuit_breaker = CircuitBreaker(
            name="arxiv",
            failure_threshold=settings.circuit_breaker_failure_threshold,
            cooldown_seconds=settings.circuit_breaker_cooldown_seconds,
        )

    async def _request_feed(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        cache_key = f"arxiv:{params}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        @self._retry
        async def _do_request() -> httpx.Response:
            response = await self._client.get("/query", params=params)
            response.raise_for_status()
            return response

        try:
            response = await self._circuit_breaker.call(_do_request)
        except CircuitBreakerOpenError:
            raise
        except httpx.HTTPError as exc:
            raise ArxivError(f"arXiv request failed: {exc}") from exc

        entries = self._parse_feed(response.text)
        await self.cache.set(cache_key, entries)
        return entries

    async def search_structured(self, search_query: str, per_page: int | None = None) -> list[dict[str, Any]]:
        return await self._request_feed(
            {
                "search_query": search_query,
                "start": 0,
                "max_results": per_page or self.settings.arxiv_per_page,
                "sortBy": "relevance",
                "sortOrder": "descending",
            }
        )

    async def search_works(self, query: str, per_page: int | None = None) -> list[dict[str, Any]]:
        escaped = self._escape_query(query)
        return await self.search_structured(f'all:"{escaped}"', per_page=per_page)

    async def search_title_candidates(self, query: str, per_page: int | None = None) -> list[dict[str, Any]]:
        limit = per_page or max(self.settings.arxiv_per_page, 20)
        escaped = self._escape_query(query)
        merged: dict[str, dict[str, Any]] = {}
        search_queries = self._title_search_queries(query=query, escaped=escaped)

        primary_queries = search_queries[:2]
        fallback_queries = search_queries[2:]
        request_limit = min(limit, self.settings.arxiv_title_query_limit)

        for batch in (primary_queries, fallback_queries):
            if not batch:
                continue
            results = await asyncio.gather(
                *(self.search_structured(search_query, per_page=request_limit) for search_query in batch)
            )
            for works in results:
                for work in works:
                    work_id = self.compact_work_id(work.get("id"))
                    if work_id and work_id not in merged:
                        merged[work_id] = work
            if len(merged) >= min(limit, self.settings.arxiv_title_search_min_results):
                break

        return list(merged.values())

    async def search_by_doi(self, doi: str, per_page: int | None = None) -> list[dict[str, Any]]:
        escaped = self._escape_query(doi)
        if not escaped:
            return []
        return await self.search_structured(f'all:"{escaped}"', per_page=per_page or 5)

    async def get_work(self, work_id: str) -> dict[str, Any]:
        normalized = self.normalize_work_id(work_id)
        results = await self._request_feed({"id_list": normalized})
        if not results:
            raise KeyError(f"Paper not found: {work_id}")
        return results[0]

    async def get_citing_works(self, work: dict[str, Any], limit: int = 20) -> list[dict[str, Any]]:
        return []

    async def search_by_author(self, author_id: str, limit: int = 12) -> list[dict[str, Any]]:
        author_name = self.decode_author_id(author_id)
        if not author_name:
            return []
        return await self.search_structured(f'au:"{self._escape_query(author_name)}"', per_page=limit)

    async def search_by_topic(self, topic_id: str, limit: int = 12) -> list[dict[str, Any]]:
        if not topic_id:
            return []
        return await self.search_structured(f"cat:{topic_id}", per_page=limit)

    def normalize_work_id(self, work_id: str) -> str:
        if "/abs/" in work_id:
            return work_id.rsplit("/abs/", 1)[-1]
        return work_id.strip()

    def compact_work_id(self, work_id: str | None) -> str:
        if not work_id:
            return ""
        if "/abs/" in work_id:
            return work_id.rsplit("/abs/", 1)[-1]
        return work_id

    def restore_abstract(self, abstract_index: dict[str, list[int]] | None) -> str | None:
        return None

    def paper_from_work(self, work: dict[str, Any], score: float | None = None) -> PaperCard:
        return PaperCard(
            id=self.compact_work_id(work.get("id")),
            title=work.get("display_name") or "Untitled",
            year=work.get("publication_year"),
            authors=[author.get("author", {}).get("display_name", "") for author in work.get("authorships", []) if author.get("author")],
            venue=(work.get("primary_location") or {}).get("source", {}).get("display_name"),
            citedByCount=work.get("cited_by_count", 0) or 0,
            abstract=work.get("summary"),
            topics=self._extract_topic_names(work),
            score=round(score, 4) if score is not None else None,
        )

    def detail_from_work(self, work: dict[str, Any], score: float | None = None) -> PaperDetail:
        card = self.paper_from_work(work, score=score)
        return PaperDetail(
            **card.model_dump(),
            authorObjects=[
                Author(
                    id=self.compact_work_id(author.get("author", {}).get("id")),
                    name=author.get("author", {}).get("display_name", ""),
                )
                for author in work.get("authorships", [])
                if author.get("author")
            ],
            topicObjects=self._extract_topics(work),
            doi=work.get("doi"),
            openAlexId=work.get("id"),
            sourceUrl=(work.get("primary_location") or {}).get("landing_page_url"),
            relatedWorkIds=[],
            referencedWorkIds=[],
        )

    def _extract_topics(self, work: dict[str, Any]) -> list[Topic]:
        return [
            Topic(id=category["term"], name=category["term"], score=1.0)
            for category in work.get("categories", [])[:6]
        ]

    def _extract_topic_names(self, work: dict[str, Any]) -> list[str]:
        return [topic.name for topic in self._extract_topics(work)]

    def combined_text(self, work: dict[str, Any]) -> str:
        parts = [
            work.get("display_name") or "",
            work.get("summary") or "",
            " ".join(self._extract_topic_names(work)),
            " ".join(
                author.get("author", {}).get("display_name", "")
                for author in work.get("authorships", [])
                if author.get("author")
            ),
        ]
        return " ".join(part for part in parts if part).strip()

    def citation_norm(self, cited_by_count: int) -> float:
        return min(1.0, math.log1p(max(0, cited_by_count)) / math.log1p(100))

    def decode_author_id(self, author_id: str) -> str:
        return author_id.replace("arxiv-author:", "", 1).replace("_", " ").strip()

    def _escape_query(self, value: str) -> str:
        return value.replace('"', "").strip()

    def _significant_tokens(self, value: str) -> list[str]:
        return [token for token in re.findall(r"[a-z0-9]+", value.lower()) if len(token) > 2]

    def _title_search_queries(self, query: str, escaped: str) -> list[str]:
        tokens = self._significant_tokens(query)
        unique_tokens: list[str] = []
        for token in tokens:
            if token not in unique_tokens:
                unique_tokens.append(token)

        exact_phrase = [f'ti:"{escaped}"', f'all:"{escaped}"'] if escaped else []
        title_and = self._join_tokens("ti", unique_tokens[:6], "AND")
        title_or = self._join_tokens("ti", unique_tokens[:5], "OR")
        all_and = self._join_tokens("all", unique_tokens[:6], "AND")
        short_focus = self._join_tokens("all", sorted(unique_tokens, key=len, reverse=True)[:3], "AND")

        search_queries = [*exact_phrase, title_and, all_and, short_focus, title_or]
        ordered: list[str] = []
        for item in search_queries:
            if item and item not in ordered:
                ordered.append(item)
        return ordered

    def _join_tokens(self, field: str, tokens: list[str], operator: str) -> str:
        filtered = [token for token in tokens if token]
        if not filtered:
            return ""
        if len(filtered) == 1:
            return f"{field}:{filtered[0]}"
        joined = f" {operator} ".join(f"{field}:{token}" for token in filtered)
        return joined

    def _parse_feed(self, xml_text: str) -> list[dict[str, Any]]:
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            raise ArxivError(f"arXiv returned invalid XML: {exc}") from exc
        entries: list[dict[str, Any]] = []
        for entry in root.findall("atom:entry", ATOM_NS):
            entry_id = self._text(entry.find("atom:id", ATOM_NS))
            title = self._clean_text(self._text(entry.find("atom:title", ATOM_NS)))
            summary = self._clean_text(self._text(entry.find("atom:summary", ATOM_NS)))
            published = self._text(entry.find("atom:published", ATOM_NS))
            updated = self._text(entry.find("atom:updated", ATOM_NS))
            authors = []
            for author in entry.findall("atom:author", ATOM_NS):
                name = self._clean_text(self._text(author.find("atom:name", ATOM_NS)))
                if name:
                    authors.append(
                        {
                            "author": {
                                "id": f"arxiv-author:{name.replace(' ', '_')}",
                                "display_name": name,
                            }
                        }
                    )

            categories = []
            for category in entry.findall("atom:category", ATOM_NS):
                term = category.attrib.get("term")
                if term:
                    categories.append({"term": term})

            primary_category = entry.find("arxiv:primary_category", ATOM_NS)
            doi = self._text(entry.find("arxiv:doi", ATOM_NS))
            journal_ref = self._text(entry.find("arxiv:journal_ref", ATOM_NS))
            alternate_link = None
            for link in entry.findall("atom:link", ATOM_NS):
                if link.attrib.get("rel") == "alternate":
                    alternate_link = link.attrib.get("href")
                    break

            entries.append(
                {
                    "id": entry_id,
                    "display_name": title,
                    "summary": summary,
                    "publication_year": self._year_from_date(published),
                    "published": published,
                    "updated": updated,
                    "authorships": authors,
                    "categories": categories,
                    "primary_topic": {"id": primary_category.attrib.get("term"), "display_name": primary_category.attrib.get("term"), "score": 1.0}
                    if primary_category is not None
                    else None,
                    "topics": [{"id": category["term"], "display_name": category["term"], "score": 1.0} for category in categories],
                    "primary_location": {
                        "source": {"display_name": journal_ref or "arXiv"},
                        "landing_page_url": alternate_link or entry_id,
                    },
                    "doi": doi,
                    "cited_by_count": 0,
                    "related_works": [],
                    "referenced_works": [],
                }
            )
        return entries

    def _text(self, element: ET.Element | None) -> str:
        if element is None or element.text is None:
            return ""
        return element.text

    def _clean_text(self, value: str) -> str:
        return WHITESPACE_RE.sub(" ", value or "").strip()

    def _year_from_date(self, value: str) -> int | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).year
        except ValueError:
            return None
