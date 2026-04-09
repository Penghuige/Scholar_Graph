from app.core.config import get_settings
from app.models.schemas import PaperDetail
from app.services.graph import GraphService


class DummyProvider:
    def compact_work_id(self, value):
        if not value:
            return ""
        return value.split("/")[-1]

    def paper_from_work(self, work, score=None):
        from app.models.schemas import PaperCard

        return PaperCard(
            id=self.compact_work_id(work.get("id")),
            title=work.get("display_name"),
            year=work.get("publication_year"),
            authors=[],
            venue=None,
            citedByCount=work.get("cited_by_count", 0),
            abstract=self.restore_abstract(work.get("abstract_inverted_index")),
            topics=[topic.get("display_name") for topic in work.get("topics", [])],
            score=score,
        )

    def citation_norm(self, cited_by_count):
        return min(1.0, cited_by_count / 100)

    def restore_abstract(self, abstract_index):
        if not abstract_index:
            return None
        ordered = []
        for token, positions in abstract_index.items():
            for position in positions:
                ordered.append((position, token))
        return " ".join(token for _, token in sorted(ordered))

    def combined_text(self, work):
        return " ".join(
            filter(
                None,
                [
                    work.get("display_name", ""),
                    work.get("summary", "") or self.restore_abstract(work.get("abstract_inverted_index")) or "",
                    " ".join(topic.get("display_name", "") for topic in work.get("topics", [])),
                ],
            )
        )

    def _extract_topics(self, work):
        return [type("Topic", (), {"id": topic.get("id"), "name": topic.get("display_name")}) for topic in work.get("topics", [])]


def build_raw_work(work_id, refs=None, related=None, cited_by=0):
    return {
        "id": f"https://openalex.org/{work_id}",
        "display_name": work_id,
        "publication_year": 2022,
        "cited_by_count": cited_by,
        "referenced_works": [f"https://openalex.org/{item}" for item in (refs or [])],
        "related_works": [f"https://openalex.org/{item}" for item in (related or [])],
    }


def test_graph_edges_are_deduplicated_and_communities_present():
    provider = DummyProvider()
    service = GraphService(provider, get_settings())
    seed = PaperDetail(
        id="W0",
        title="seed",
        year=2022,
        authors=[],
        venue=None,
        citedByCount=5,
        abstract=None,
        topics=[],
        score=1.0,
        authorObjects=[],
        topicObjects=[],
        relatedWorkIds=["W2", "W3"],
        referencedWorkIds=["W1", "W2"],
    )
    ranked_items = [
        {"work": build_raw_work("W1", refs=["W0", "W2"], related=["W3"], cited_by=20), "score": 0.8, "score_breakdown": {}, "relation_summary": "direct"},
        {"work": build_raw_work("W2", refs=["W1"], related=["W0", "W3"], cited_by=15), "score": 0.7, "score_breakdown": {}, "relation_summary": "related"},
        {"work": build_raw_work("W3", refs=["W1"], related=["W0", "W2"], cited_by=12), "score": 0.5, "score_breakdown": {}, "relation_summary": "related"},
    ]

    graph = service.build_graph(seed, ranked_items, min_edge_weight=0.1)

    unique_pairs = {(min(edge.source, edge.target), max(edge.source, edge.target)) for edge in graph.edges}
    assert len(unique_pairs) == len(graph.edges)
    assert graph.communities
    assert graph.stats.nodeCount == 4


def test_graph_can_build_edges_from_metadata_without_citations():
    provider = DummyProvider()
    service = GraphService(provider, get_settings())
    seed = PaperDetail(
        id="W0",
        title="Graph learning methods",
        year=2022,
        authors=[],
        venue=None,
        citedByCount=0,
        abstract="graph neural networks for recommendation",
        topics=["cs.LG"],
        score=1.0,
        authorObjects=[],
        topicObjects=[],
        relatedWorkIds=[],
        referencedWorkIds=[],
    )
    ranked_items = [
        {
            "work": {
                "id": "https://openalex.org/W1",
                "display_name": "Recommendation with graph neural networks",
                "publication_year": 2023,
                "cited_by_count": 0,
                "referenced_works": [],
                "related_works": [],
                "authorships": [],
                "topics": [{"id": "cs.LG", "display_name": "cs.LG"}],
                "abstract_inverted_index": {"graph": [0], "neural": [1], "networks": [2], "recommendation": [3]},
            },
            "score": 0.8,
            "score_breakdown": {},
            "relation_summary": "metadata",
        }
    ]

    graph = service.build_graph(seed, ranked_items, min_edge_weight=0.1)

    assert graph.edges


def test_graph_sparsification_limits_dense_connections():
    provider = DummyProvider()
    settings = get_settings().model_copy(update={"graph_max_edges": 12, "graph_max_degree": 2, "graph_seed_max_degree": 4})
    service = GraphService(provider, settings)
    seed = PaperDetail(
        id="W0",
        title="seed",
        year=2022,
        authors=[],
        venue=None,
        citedByCount=0,
        abstract="dense graph seed",
        topics=["cs.LG"],
        score=1.0,
        authorObjects=[],
        topicObjects=[],
        relatedWorkIds=[],
        referencedWorkIds=[],
    )
    ranked_items = [
        {
            "work": {
                "id": f"https://openalex.org/W{i}",
                "display_name": f"W{i}",
                "publication_year": 2022,
                "cited_by_count": 5,
                "referenced_works": ["https://openalex.org/W0"],
                "related_works": [],
                "authorships": [],
                "topics": [{"id": "cs.LG", "display_name": "cs.LG"}],
                "summary": "dense graph seed shared content",
            },
            "score": 0.7,
            "score_breakdown": {},
            "relation_summary": "dense",
        }
        for i in range(1, 7)
    ]

    graph = service.build_graph(seed, ranked_items, min_edge_weight=0.1)

    degree_map: dict[str, int] = {}
    for edge in graph.edges:
        degree_map[edge.source] = degree_map.get(edge.source, 0) + 1
        degree_map[edge.target] = degree_map.get(edge.target, 0) + 1

    assert degree_map["W0"] <= 4
    assert all(degree_map[node.id] <= 2 for node in graph.nodes if not node.isSeed and node.id in degree_map)
