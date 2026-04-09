from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from app.core.config import Settings
from app.models.schemas import GraphEdge, GraphNode, GraphResponse, GraphStats, PaperCard, PaperDetail
from app.services.semantic import cosine_from_tokens, tokenize

try:
    import networkx as nx
except Exception:  # pragma: no cover
    nx = None


PALETTE = [
    "#0F766E",
    "#2563EB",
    "#9333EA",
    "#DC2626",
    "#CA8A04",
    "#059669",
    "#7C3AED",
    "#DB2777",
]


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class GraphService:
    def __init__(self, provider: Any, settings: Settings) -> None:
        self.provider = provider
        self.settings = settings

    def build_graph(
        self,
        seed_detail: PaperDetail,
        ranked_items: list[dict[str, Any]],
        min_edge_weight: float = 0.25,
    ) -> GraphResponse:
        works_by_id = {seed_detail.id: seed_detail}
        raw_works: dict[str, dict[str, Any]] = {}
        for item in ranked_items:
            raw_work = item["work"]
            work_id = self.provider.compact_work_id(raw_work.get("id"))
            raw_works[work_id] = raw_work
            paper = self.provider.paper_from_work(raw_work, score=item["score"]).model_copy(
                update={
                    "relationSummary": item["relation_summary"],
                    "scoreBreakdown": item["score_breakdown"],
                }
            )
            works_by_id[paper.id] = paper

        edge_map: dict[tuple[str, str], dict[str, Any]] = {}
        work_ids = [seed_detail.id, *raw_works.keys()]
        for left_index, left_id in enumerate(work_ids):
            for right_id in work_ids[left_index + 1 :]:
                left_work = seed_detail if left_id == seed_detail.id else raw_works[left_id]
                right_work = seed_detail if right_id == seed_detail.id else raw_works[right_id]
                edge = self._build_edge(left_id, left_work, right_id, right_work)
                if edge and edge["weight"] >= min_edge_weight:
                    edge_map[(left_id, right_id)] = edge

        pruned_edges = self._sparsify_edges(seed_detail.id, work_ids, list(edge_map.values()))
        communities = self._communities(work_ids, pruned_edges)
        nodes = self._nodes(seed_detail, works_by_id, communities)
        edges = [
            GraphEdge(
                source=edge["source"],
                target=edge["target"],
                weight=round(edge["weight"], 4),
                relationType=" / ".join(sorted(edge["relation_types"])),
            )
            for edge in pruned_edges
        ]
        ranked_papers = [works_by_id[self.provider.compact_work_id(item["work"].get("id"))] for item in ranked_items]

        scores = [node.score for node in nodes]
        stats = GraphStats(
            nodeCount=len(nodes),
            edgeCount=len(edges),
            maxScore=max(scores) if scores else 0.0,
            minScore=min(scores) if scores else 0.0,
        )
        community_map = defaultdict(list)
        for node in nodes:
            community_map[node.community].append(node.id)

        return GraphResponse(
            seed=seed_detail,
            nodes=nodes,
            edges=edges,
            communities=dict(community_map),
            rankedPapers=ranked_papers,
            stats=stats,
        )

    def _build_edge(
        self,
        left_id: str,
        left_work: dict[str, Any] | PaperDetail,
        right_id: str,
        right_work: dict[str, Any] | PaperDetail,
    ) -> dict[str, Any] | None:
        left_refs = self._extract_linked_ids(left_work, "referencedWorkIds", "referenced_works")
        right_refs = self._extract_linked_ids(right_work, "referencedWorkIds", "referenced_works")
        left_related = self._extract_linked_ids(left_work, "relatedWorkIds", "related_works")
        right_related = self._extract_linked_ids(right_work, "relatedWorkIds", "related_works")
        left_authors = self._extract_author_ids(left_work)
        right_authors = self._extract_author_ids(right_work)
        left_topics = self._extract_topic_ids(left_work)
        right_topics = self._extract_topic_ids(right_work)
        left_text = self.provider.combined_text(self._to_work_dict(left_work))
        right_text = self.provider.combined_text(self._to_work_dict(right_work))

        relation_types: set[str] = set()
        direct = 1.0 if right_id in left_refs or left_id in right_refs else 0.0
        if direct:
            relation_types.add("direct-citation")
        coupling = self._normalized_overlap(left_refs, right_refs)
        if coupling >= 0.15:
            relation_types.add("bibliographic-coupling")
        related_similarity = self._normalized_overlap(left_related, right_related)
        if related_similarity >= 0.15:
            relation_types.add("co-citation-proxy")
        author_overlap = self._normalized_overlap(left_authors, right_authors)
        if author_overlap >= 0.2:
            relation_types.add("shared-author")
        topic_overlap = self._normalized_overlap(left_topics, right_topics)
        if topic_overlap >= 0.2:
            relation_types.add("shared-topic")
        content_similarity = cosine_from_tokens(tokenize(left_text), tokenize(right_text))
        if content_similarity >= 0.18:
            relation_types.add("content-similarity")

        citation_weight = 0.45 * direct + 0.35 * coupling + 0.20 * related_similarity
        metadata_weight = 0.45 * content_similarity + 0.30 * topic_overlap + 0.25 * author_overlap
        weight = clamp(max(citation_weight, metadata_weight), 0.0, 1.0)
        if not relation_types or weight <= 0:
            return None
        return {
            "source": left_id,
            "target": right_id,
            "weight": weight,
            "relation_types": relation_types,
        }

    def _sparsify_edges(
        self,
        seed_id: str,
        work_ids: list[str],
        edges: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        ranked_edges = sorted(edges, key=lambda item: item["weight"], reverse=True)
        adjacency: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for edge in ranked_edges:
            adjacency[edge["source"]].append(edge)
            adjacency[edge["target"]].append(edge)

        selected: list[dict[str, Any]] = []
        selected_keys: set[tuple[str, str]] = set()
        degrees = defaultdict(int)

        strongest_per_node: dict[str, dict[str, Any]] = {}
        for node_id in work_ids:
            best = next(iter(adjacency.get(node_id, [])), None)
            if best is not None:
                strongest_per_node[node_id] = best

        for required_edge in strongest_per_node.values():
            self._try_add_edge(
                edge=required_edge,
                seed_id=seed_id,
                degrees=degrees,
                selected=selected,
                selected_keys=selected_keys,
                ignore_degree_limit=True,
            )

        for edge in ranked_edges:
            if len(selected) >= self.settings.graph_max_edges:
                break
            self._try_add_edge(
                edge=edge,
                seed_id=seed_id,
                degrees=degrees,
                selected=selected,
                selected_keys=selected_keys,
                ignore_degree_limit=False,
            )

        return selected

    def _try_add_edge(
        self,
        edge: dict[str, Any],
        seed_id: str,
        degrees: dict[str, int],
        selected: list[dict[str, Any]],
        selected_keys: set[tuple[str, str]],
        ignore_degree_limit: bool,
    ) -> None:
        key = tuple(sorted((edge["source"], edge["target"])))
        if key in selected_keys:
            return

        left_limit = self.settings.graph_seed_max_degree if edge["source"] == seed_id else self.settings.graph_max_degree
        right_limit = self.settings.graph_seed_max_degree if edge["target"] == seed_id else self.settings.graph_max_degree

        if not ignore_degree_limit:
            if degrees[edge["source"]] >= left_limit or degrees[edge["target"]] >= right_limit:
                return
        else:
            if edge["source"] != seed_id and degrees[edge["source"]] >= left_limit:
                return
            if edge["target"] != seed_id and degrees[edge["target"]] >= right_limit:
                return

        selected.append(edge)
        selected_keys.add(key)
        degrees[edge["source"]] += 1
        degrees[edge["target"]] += 1

    def _communities(self, work_ids: list[str], edges: list[dict[str, Any]]) -> dict[str, int]:
        if nx is not None:
            graph = nx.Graph()
            graph.add_nodes_from(work_ids)
            graph.add_weighted_edges_from((edge["source"], edge["target"], edge["weight"]) for edge in edges)
            communities = list(nx.algorithms.community.louvain_communities(graph, weight="weight", seed=42))
            return {node_id: community_index for community_index, nodes in enumerate(communities) for node_id in nodes}

        adjacency = defaultdict(set)
        for edge in edges:
            adjacency[edge["source"]].add(edge["target"])
            adjacency[edge["target"]].add(edge["source"])

        communities: dict[str, int] = {}
        current = 0
        for node_id in work_ids:
            if node_id in communities:
                continue
            stack = [node_id]
            while stack:
                current_id = stack.pop()
                if current_id in communities:
                    continue
                communities[current_id] = current
                stack.extend(adjacency[current_id] - communities.keys())
            current += 1
        return communities

    def _nodes(
        self,
        seed_detail: PaperDetail,
        papers: dict[str, PaperCard | PaperDetail],
        communities: dict[str, int],
    ) -> list[GraphNode]:
        nodes: list[GraphNode] = []
        for paper_id, paper in papers.items():
            score = paper.score or (1.0 if paper_id == seed_detail.id else 0.0)
            size = 30 if paper_id == seed_detail.id else 12 + 22 * score + 6 * self.provider.citation_norm(paper.citedByCount)
            community = communities.get(paper_id, 0)
            nodes.append(
                GraphNode(
                    id=paper.id,
                    label=paper.title,
                    year=paper.year,
                    size=round(size, 2),
                    color=PALETTE[community % len(PALETTE)],
                    score=round(score, 4),
                    isSeed=paper_id == seed_detail.id,
                    community=community,
                    citedByCount=paper.citedByCount,
                )
            )
        return nodes

    def _extract_linked_ids(self, work: dict[str, Any] | PaperDetail, attr_name: str, key_name: str) -> set[str]:
        if hasattr(work, attr_name):
            values = getattr(work, attr_name) or []
            return {self.provider.compact_work_id(item) for item in values if item}
        return {self.provider.compact_work_id(item) for item in work.get(key_name, []) if item}

    def _extract_author_ids(self, work: dict[str, Any] | PaperDetail) -> set[str]:
        if hasattr(work, "authorObjects"):
            return {author.id for author in work.authorObjects if author.id}
        return {
            self.provider.compact_work_id(author.get("author", {}).get("id"))
            for author in work.get("authorships", [])
            if author.get("author", {}).get("id")
        }

    def _extract_topic_ids(self, work: dict[str, Any] | PaperDetail) -> set[str]:
        if hasattr(work, "topicObjects"):
            return {topic.id for topic in work.topicObjects if topic.id}
        return {topic.id for topic in self.provider._extract_topics(work)}

    def _to_work_dict(self, work: dict[str, Any] | PaperDetail) -> dict[str, Any]:
        if isinstance(work, dict):
            return work
        topic_objects = work.topicObjects
        return {
            "display_name": work.title,
            "summary": work.abstract or "",
            "authorships": [{"author": {"id": author.id, "display_name": author.name}} for author in work.authorObjects],
            "topics": [{"id": topic.id, "display_name": topic.name, "score": topic.score} for topic in topic_objects],
            "categories": [{"term": topic.id} for topic in topic_objects],
            "primary_topic": {
                "id": topic_objects[0].id,
                "display_name": topic_objects[0].name,
                "score": topic_objects[0].score,
            }
            if topic_objects
            else None,
            "referenced_works": work.referencedWorkIds,
            "related_works": work.relatedWorkIds,
        }

    def _normalized_overlap(self, left: set[str], right: set[str]) -> float:
        if not left or not right:
            return 0.0
        return len(left & right) / math.sqrt(len(left) * len(right))
