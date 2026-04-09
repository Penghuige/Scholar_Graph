from app.services.ranking import RankingService


class DummyProvider:
    def compact_work_id(self, value):
        if not value:
            return ""
        return value.split("/")[-1]

    def combined_text(self, work):
        return " ".join(
            filter(
                None,
                [
                    work.get("display_name", ""),
                    " ".join(topic.get("display_name", "") for topic in work.get("topics", [])),
                ],
            )
        )

    def _extract_topics(self, work):
        return [type("Topic", (), {"id": topic.get("id"), "name": topic.get("display_name")}) for topic in work.get("topics", [])]

    def citation_norm(self, cited_by_count):
        return min(1.0, cited_by_count / 100)


class DummySemanticScorer:
    def score_batch(self, seed_text, candidate_texts):
        scores = []
        for text in candidate_texts:
            if "direct" in text.lower():
                scores.append(0.7)
            elif "popular" in text.lower():
                scores.append(0.25)
            else:
                scores.append(0.3)
        return scores


def build_work(work_id, title, refs=None, cited_by=0, year=2020, topics=None):
    return {
        "id": f"https://openalex.org/{work_id}",
        "display_name": title,
        "referenced_works": [f"https://openalex.org/{item}" for item in (refs or [])],
        "related_works": [],
        "authorships": [],
        "topics": [{"id": topic, "display_name": topic} for topic in (topics or [])],
        "publication_year": year,
        "cited_by_count": cited_by,
    }


def test_directly_related_paper_ranks_above_popular_but_weak_match():
    provider = DummyProvider()
    scorer = DummySemanticScorer()
    service = RankingService(provider, scorer)

    seed = build_work("W0", "seed paper", refs=["W1", "W2"], topics=["topicA"])
    direct_match = build_work("W3", "direct method paper", refs=["W0", "W1"], cited_by=10, topics=["topicA"])
    popular_weak_match = build_work("W4", "popular survey", refs=["W9"], cited_by=99, topics=["topicZ"])

    ranked = service.rank(seed, [popular_weak_match, direct_match], limit=2)

    assert ranked[0]["work"]["id"].endswith("W3")
    assert ranked[0]["score"] > ranked[1]["score"]


def test_missing_fields_do_not_break_ranking():
    provider = DummyProvider()
    scorer = DummySemanticScorer()
    service = RankingService(provider, scorer)

    seed = build_work("W0", "seed paper", refs=[])
    candidate = {
        "id": "https://openalex.org/W9",
        "display_name": "candidate",
        "referenced_works": [],
        "related_works": [],
        "authorships": [],
        "topics": [],
        "publication_year": None,
        "cited_by_count": 0,
    }

    ranked = service.rank(seed, [candidate], limit=1)

    assert ranked[0]["score"] >= 0
    assert "semantic" in ranked[0]["score_breakdown"]
