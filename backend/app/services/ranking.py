from __future__ import annotations

import math
from typing import Any

from app.services.semantic import SemanticScorer


def _normalized_overlap(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / math.sqrt(len(left) * len(right))


def _year_decay(seed_year: int | None, candidate_year: int | None) -> float:
    if seed_year is None or candidate_year is None:
        return 0.4
    distance = abs(seed_year - candidate_year)
    return max(0.0, math.exp(-distance / 8))


class RankingService:
    def __init__(self, provider: Any, semantic_scorer: SemanticScorer) -> None:
        self.provider = provider
        self.semantic_scorer = semantic_scorer

    def rank(
        self,
        seed_work: dict[str, Any],
        candidates: list[dict[str, Any]],
        limit: int = 40,
    ) -> list[dict[str, Any]]:
        seed_id = self.provider.compact_work_id(seed_work.get("id"))
        seed_text = self.provider.combined_text(seed_work)
        candidate_texts = [self.provider.combined_text(candidate) for candidate in candidates]
        semantic_scores = self.semantic_scorer.score_batch(seed_text, candidate_texts)

        seed_references = {self.provider.compact_work_id(item) for item in seed_work.get("referenced_works", [])}
        seed_related = {self.provider.compact_work_id(item) for item in seed_work.get("related_works", [])}
        seed_author_ids = {
            self.provider.compact_work_id(author.get("author", {}).get("id"))
            for author in seed_work.get("authorships", [])
            if author.get("author")
        }
        seed_topic_ids = {topic.id for topic in self.provider._extract_topics(seed_work)}
        seed_year = seed_work.get("publication_year")

        ranked: list[dict[str, Any]] = []
        for index, candidate in enumerate(candidates):
            candidate_id = self.provider.compact_work_id(candidate.get("id"))
            candidate_references = {self.provider.compact_work_id(item) for item in candidate.get("referenced_works", [])}
            candidate_related = {self.provider.compact_work_id(item) for item in candidate.get("related_works", [])}
            candidate_author_ids = {
                self.provider.compact_work_id(author.get("author", {}).get("id"))
                for author in candidate.get("authorships", [])
                if author.get("author")
            }
            candidate_topic_ids = {topic.id for topic in self.provider._extract_topics(candidate)}

            direct_citation = 1.0 if candidate_id in seed_references or seed_id in candidate_references else 0.0
            shared_references = _normalized_overlap(seed_references, candidate_references)
            shared_related = _normalized_overlap(seed_related, candidate_related | {candidate_id})
            citation_relation = min(1.0, 0.55 * direct_citation + 0.45 * shared_references)
            structural_similarity = min(1.0, 0.7 * shared_references + 0.3 * shared_related)
            topical_author_overlap = min(
                1.0,
                0.55 * _normalized_overlap(seed_topic_ids, candidate_topic_ids)
                + 0.45 * _normalized_overlap(seed_author_ids, candidate_author_ids),
            )
            recency_impact = min(
                1.0,
                0.6 * _year_decay(seed_year, candidate.get("publication_year"))
                + 0.4 * self.provider.citation_norm(candidate.get("cited_by_count", 0) or 0),
            )

            score_breakdown = {
                "semantic": semantic_scores[index],
                "citationRelation": citation_relation,
                "structuralSimilarity": structural_similarity,
                "topicalAuthorOverlap": topical_author_overlap,
                "recencyImpact": recency_impact,
            }
            total_score = (
                0.35 * score_breakdown["semantic"]
                + 0.25 * score_breakdown["citationRelation"]
                + 0.20 * score_breakdown["structuralSimilarity"]
                + 0.10 * score_breakdown["topicalAuthorOverlap"]
                + 0.10 * score_breakdown["recencyImpact"]
            )

            ranked.append(
                {
                    "work": candidate,
                    "score": round(total_score, 6),
                    "score_breakdown": {key: round(value, 6) for key, value in score_breakdown.items()},
                    "relation_summary": self._relation_summary(
                        candidate=candidate,
                        direct_citation=direct_citation,
                        shared_references=shared_references,
                        topical_author_overlap=topical_author_overlap,
                    ),
                }
            )

        ranked.sort(key=lambda item: (item["score"], item["work"].get("cited_by_count", 0)), reverse=True)
        return ranked[:limit]

    def _relation_summary(
        self,
        candidate: dict[str, Any],
        direct_citation: float,
        shared_references: float,
        topical_author_overlap: float,
    ) -> str:
        reasons: list[str] = []
        if direct_citation > 0:
            reasons.append("Direct citation link")
        if shared_references >= 0.15:
            reasons.append("Shared reference structure")
        if topical_author_overlap >= 0.2:
            reasons.append("Similar topic or author background")
        if "related" in candidate.get("recall_sources", []):
            reasons.append("Matched by related-work recall")
        return "; ".join(reasons) if reasons else "Recommended by content and structural similarity"
