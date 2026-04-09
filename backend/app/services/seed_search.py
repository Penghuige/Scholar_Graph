from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

from app.models.schemas import PaperSearchResponse, SearchCandidate


NON_WORD_RE = re.compile(r"[^a-z0-9]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "from",
    "in",
    "of",
    "on",
    "the",
    "to",
    "with",
}


def normalize_title(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "").lower()
    normalized = NON_WORD_RE.sub(" ", normalized).strip()
    return " ".join(normalized.split())


def significant_tokens(value: str) -> list[str]:
    return [token for token in normalize_title(value).split() if len(token) > 2 and token not in STOPWORDS]


def title_similarity(query: str, candidate: str) -> float:
    normalized_query = normalize_title(query)
    normalized_candidate = normalize_title(candidate)
    if not normalized_query or not normalized_candidate:
        return 0.0
    if normalized_query == normalized_candidate:
        return 1.0

    sequence_score = SequenceMatcher(None, normalized_query, normalized_candidate).ratio()
    query_tokens = set(significant_tokens(normalized_query))
    candidate_tokens = set(significant_tokens(normalized_candidate))
    token_overlap = len(query_tokens & candidate_tokens) / max(1, len(query_tokens | candidate_tokens))
    containment_bonus = 0.0
    if normalized_query in normalized_candidate or normalized_candidate in normalized_query:
        containment_bonus = 0.1
    return min(1.0, 0.6 * sequence_score + 0.35 * token_overlap + containment_bonus)


class SeedSearchService:
    def __init__(self, provider: Any) -> None:
        self.provider = provider

    async def search(self, query: str) -> PaperSearchResponse:
        response, _ = await self.search_with_match_work(query)
        return response

    async def search_with_match_work(self, query: str) -> tuple[PaperSearchResponse, dict[str, Any] | None]:
        works = await self.provider.search_title_candidates(query, per_page=20)

        candidates: list[SearchCandidate] = []
        work_by_id: dict[str, dict[str, Any]] = {}
        for work in works:
            similarity = title_similarity(query, work.get("display_name", ""))
            if similarity < 0.3:
                continue
            match_type = self._match_type(query, work.get("display_name", ""), similarity)
            paper = self.provider.paper_from_work(work, score=similarity)
            paper.relationSummary = self._relation_summary(match_type, similarity)
            work_id = paper.id
            if work_id:
                work_by_id[work_id] = work
            candidates.append(
                SearchCandidate(
                    **paper.model_dump(),
                    titleSimilarity=round(similarity, 4),
                    matchType=match_type,
                )
            )

        candidates.sort(key=lambda item: (item.titleSimilarity, item.year or 0), reverse=True)
        matched = candidates[0] if candidates and candidates[0].titleSimilarity >= 0.45 else None
        similar = candidates[1:9] if matched is not None else candidates[:8]

        if not candidates and works:
            fallback_candidates = self._fallback_candidates(works)
            matched = fallback_candidates[0] if fallback_candidates and fallback_candidates[0].titleSimilarity >= 0.65 else None
            similar = fallback_candidates[1:9] if matched is not None else fallback_candidates[:8]

        response = PaperSearchResponse(
            query=query,
            normalizedQuery=normalize_title(query),
            matchedPaper=matched,
            similarPapers=similar,
        )
        matched_work = work_by_id.get(matched.id) if matched is not None else None
        return response, matched_work

    def _match_type(self, query: str, candidate_title: str, similarity: float) -> str:
        if normalize_title(query) == normalize_title(candidate_title):
            return "exact"
        if similarity >= 0.88:
            return "high"
        return "similar"

    def _relation_summary(self, match_type: str, similarity: float) -> str:
        if match_type == "exact":
            return "Exact title match"
        if match_type == "high":
            return f"High title similarity ({similarity:.0%})"
        return f"Similar title suggestion ({similarity:.0%})"

    def _fallback_candidates(self, works: list[dict[str, Any]]) -> list[SearchCandidate]:
        candidates: list[SearchCandidate] = []
        for work in works[:8]:
            paper = self.provider.paper_from_work(work, score=0.0)
            paper.relationSummary = "Candidate recalled from arXiv search"
            candidates.append(
                SearchCandidate(
                    **paper.model_dump(),
                    titleSimilarity=0.0,
                    matchType="candidate",
                )
            )
        return candidates
