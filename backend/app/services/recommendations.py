from __future__ import annotations

from typing import TYPE_CHECKING

from app.models.schemas import RecommendationItem, RecommendationsResponse
from app.services.semantic import SemanticScorer

if TYPE_CHECKING:
    from app.services.paper_graph import PaperGraphService


class RecommendationsService:
    """Compute paper recommendations based on bookmarked papers.

    Algorithm (per D-03, D-04, D-05):
    1. Fetch all bookmarked papers for the session.
    2. Build a union text from all bookmark titles + abstracts.
    3. Retrieve candidate papers using multi-strategy recall around bookmarks.
    4. Score each candidate by semantic similarity to the union text.
    5. Sort by similarity descending, take top 10.
    6. Filter out papers already in bookmarks.
    """

    def __init__(self, paper_graph_service: PaperGraphService) -> None:
        self._pg = paper_graph_service
        self._semantic: SemanticScorer | None = None

    @property
    def semantic_scorer(self) -> SemanticScorer:
        """Lazy-load the semantic scorer (shares process-lifetime model)."""
        if self._semantic is None:
            self._semantic = SemanticScorer(self._pg.settings.semantic_model_name)
        return self._semantic

    async def get_recommendations(
        self, session_id: str, limit: int = 10
    ) -> RecommendationsResponse:
        """Return up to `limit` recommended papers for `session_id`."""
        # 1. Get bookmarked papers
        bookmarks = await self._pg._bookmark_service.list_bookmarks(session_id)
        bookmark_count = len(bookmarks)

        if bookmark_count == 0:
            return RecommendationsResponse(
                session_id=session_id,
                recommendations=[],
                bookmark_count=0,
            )

        # 2. Build union text from bookmarks and collect paper details
        union_texts: list[str] = []
        bookmark_ids: set[str] = set()
        for paper_id in bookmarks:
            bookmark_ids.add(paper_id)
            try:
                detail = await self._pg.get_paper_detail(paper_id)
                parts = []
                if detail.title:
                    parts.append(detail.title)
                if detail.abstract:
                    parts.append(detail.abstract)
                if parts:
                    union_texts.append(" ".join(parts))
            except Exception:
                continue

        union_text = " ".join(union_texts)

        # 3. Retrieve candidates using recall around bookmarks (multi-strategy)
        # Collect candidates from per-bookmark recall, dedupe by work ID
        candidate_works: dict[str, dict] = {}
        for paper_id in bookmarks:
            try:
                detail = await self._pg.get_paper_detail(paper_id)
                seed = {
                    "paper_id": detail.id,
                    "title": detail.title or "",
                    "abstract": detail.abstract or "",
                }
                recalled = await self._pg.recall_service.recall(seed, top_n=20)
                for w in recalled:
                    wid = w.get("paper_id") or w.get("id")
                    if wid and wid not in candidate_works:
                        candidate_works[wid] = w
            except Exception:
                continue

        # 4. Score candidates by semantic similarity to union
        scored: list[tuple[str, dict, float]] = []
        for wid, work in candidate_works.items():
            if wid in bookmark_ids:
                continue  # exclude papers already bookmarked

            text_parts = []
            if work.get("title"):
                text_parts.append(work["title"])
            if work.get("abstract"):
                text_parts.append(work["abstract"])
            candidate_text = " ".join(text_parts)

            try:
                sim = self.semantic_scorer.score(union_text, candidate_text)
            except Exception:
                sim = 0.0

            scored.append((wid, work, sim))

        # 5. Sort by similarity descending, take top `limit`
        scored.sort(key=lambda x: x[2], reverse=True)
        top = scored[:limit]

        # 6. Build RecommendationItem list
        recommendations: list[RecommendationItem] = []
        for wid, work, sim in top:
            from app.models.schemas import PaperCard
            card = PaperCard(
                id=wid,
                title=work.get("title", ""),
                authors=work.get("authors", []),
                year=work.get("year"),
                abstract=work.get("abstract", ""),
                topics=work.get("topics", []),
                score=sim,
                scoreBreakdown={},
            )
            recommendations.append(RecommendationItem(paper=card, similarity=sim))

        return RecommendationsResponse(
            session_id=session_id,
            recommendations=recommendations,
            bookmark_count=bookmark_count,
        )
