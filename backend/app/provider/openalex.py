from __future__ import annotations

import math
from typing import Any
from urllib.parse import quote

import httpx

from app.core.cache import TTLCache
from app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError
from app.core.config import Settings
from app.core.retry import make_retry_decorator
from app.models.schemas import Author, PaperCard, PaperDetail, Topic


class OpenAlexError(RuntimeError):
    pass


class OpenAlexProvider:
    def __init__(self, settings: Settings, cache: TTLCache) -> None:
        self.settings = settings
        self.cache = cache
        self._client = httpx.AsyncClient(
            base_url=settings.openalex_base_url,
            timeout=settings.openalex_timeout_seconds,
            headers={"User-Agent": "ScholarGraph/0.1"},
        )
        self._retry = make_retry_decorator(
            max_attempts=settings.retry_max_attempts,
            backoff_base=settings.retry_backoff_base,
            backoff_max=settings.retry_backoff_max,
        )
        self._circuit_breaker = CircuitBreaker(
            name="openalex",
            failure_threshold=settings.circuit_breaker_failure_threshold,
            cooldown_seconds=settings.circuit_breaker_cooldown_seconds,
        )

    async def _request_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        cache_key = f"{url}:{params}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        request_params = dict(params or {})
        if self.settings.openalex_mailto:
            request_params["mailto"] = self.settings.openalex_mailto

        @self._retry
        async def _do_request() -> httpx.Response:
            response = await self._client.get(url, params=request_params)
            response.raise_for_status()
            return response

        try:
            response = await self._circuit_breaker.call(_do_request)
        except CircuitBreakerOpenError:
            raise
        except httpx.HTTPError as exc:
            raise OpenAlexError(f"OpenAlex request failed for {url}: {exc}") from exc

        data = response.json()
        await self.cache.set(cache_key, data)
        return data

    async def search_works(self, query: str, per_page: int | None = None) -> list[dict[str, Any]]:
        data = await self._request_json(
            "/works",
            params={
                "search": query,
                "per-page": per_page or self.settings.openalex_per_page,
                "sort": "relevance_score:desc",
            },
        )
        return data.get("results", [])

    async def get_work(self, work_id: str) -> dict[str, Any]:
        normalized = self.normalize_work_id(work_id)
        return await self._request_json(f"/works/{quote(normalized, safe='')}")

    async def get_citing_works(self, work: dict[str, Any], limit: int = 20) -> list[dict[str, Any]]:
        cited_by_url = work.get("cited_by_api_url")
        if not cited_by_url:
            return []
        relative_url = cited_by_url.replace(self.settings.openalex_base_url, "")
        data = await self._request_json(relative_url, params={"per-page": limit})
        return data.get("results", [])

    async def search_by_author(self, author_id: str, limit: int = 12) -> list[dict[str, Any]]:
        if not author_id:
            return []
        data = await self._request_json(
            "/works",
            params={
                "filter": f"authorships.author.id:{author_id}",
                "per-page": limit,
                "sort": "cited_by_count:desc",
            },
        )
        return data.get("results", [])

    async def search_by_topic(self, topic_id: str, limit: int = 12) -> list[dict[str, Any]]:
        if not topic_id:
            return []
        data = await self._request_json(
            "/works",
            params={
                "filter": f"primary_topic.id:{topic_id}",
                "per-page": limit,
                "sort": "cited_by_count:desc",
            },
        )
        return data.get("results", [])

    def normalize_work_id(self, work_id: str) -> str:
        if work_id.startswith("https://openalex.org/"):
            return work_id
        if work_id.startswith("W"):
            return f"https://openalex.org/{work_id}"
        return work_id

    def compact_work_id(self, work_id: str | None) -> str:
        if not work_id:
            return ""
        return work_id.split("/")[-1]

    def restore_abstract(self, abstract_index: dict[str, list[int]] | None) -> str | None:
        if not abstract_index:
            return None
        positions: list[tuple[int, str]] = []
        for token, indexes in abstract_index.items():
            for index in indexes:
                positions.append((index, token))
        positions.sort(key=lambda item: item[0])
        return " ".join(token for _, token in positions)

    def paper_from_work(self, work: dict[str, Any], score: float | None = None) -> PaperCard:
        primary_location = work.get("primary_location") or {}
        source = primary_location.get("source") or {}
        return PaperCard(
            id=self.compact_work_id(work.get("id")),
            title=work.get("display_name") or "Untitled",
            year=work.get("publication_year"),
            authors=[author.get("author", {}).get("display_name", "") for author in work.get("authorships", []) if author.get("author")],
            venue=source.get("display_name"),
            citedByCount=work.get("cited_by_count", 0) or 0,
            abstract=self.restore_abstract(work.get("abstract_inverted_index")),
            topics=self._extract_topic_names(work),
            score=round(score, 4) if score is not None else None,
        )

    def detail_from_work(self, work: dict[str, Any], score: float | None = None) -> PaperDetail:
        card = self.paper_from_work(work, score=score)
        primary_location = work.get("primary_location") or {}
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
            sourceUrl=primary_location.get("landing_page_url"),
            relatedWorkIds=[self.compact_work_id(item) for item in work.get("related_works", [])],
            referencedWorkIds=[self.compact_work_id(item) for item in work.get("referenced_works", [])],
        )

    def _extract_topics(self, work: dict[str, Any]) -> list[Topic]:
        topics: list[Topic] = []
        seen: set[str] = set()
        primary_topic = work.get("primary_topic")
        if primary_topic:
            compact_id = self.compact_work_id(primary_topic.get("id"))
            topics.append(
                Topic(
                    id=compact_id,
                    name=primary_topic.get("display_name", ""),
                    score=primary_topic.get("score"),
                )
            )
            seen.add(compact_id)
        for topic in work.get("topics", [])[:5]:
            compact_id = self.compact_work_id(topic.get("id"))
            if compact_id in seen:
                continue
            topics.append(
                Topic(
                    id=compact_id,
                    name=topic.get("display_name", ""),
                    score=topic.get("score"),
                )
            )
            seen.add(compact_id)
        return topics

    def _extract_topic_names(self, work: dict[str, Any]) -> list[str]:
        return [topic.name for topic in self._extract_topics(work)]

    def combined_text(self, work: dict[str, Any]) -> str:
        parts = [
            work.get("display_name") or "",
            self.restore_abstract(work.get("abstract_inverted_index")) or "",
            " ".join(self._extract_topic_names(work)),
            " ".join(
                author.get("author", {}).get("display_name", "")
                for author in work.get("authorships", [])
                if author.get("author")
            ),
        ]
        return " ".join(part for part in parts if part).strip()

    def citation_norm(self, cited_by_count: int) -> float:
        return min(1.0, math.log1p(max(0, cited_by_count)) / math.log1p(5000))
