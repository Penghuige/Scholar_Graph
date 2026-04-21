import type { GraphEdge, GraphFilters, GraphNode, GraphResponse, PaperCard } from "../types";

export type FilteredGraph = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  rankedPapers: PaperCard[];
};

export function applyGraphFilters(
  graph: GraphResponse,
  filters: GraphFilters,
  selectedPaperId?: string
): FilteredGraph {
  const paperById = new Map(graph.rankedPapers.map((paper) => [paper.id, paper]));
  const nodeById = new Map(graph.nodes.map((node) => [node.id, node]));
  const selectedNode = selectedPaperId ? nodeById.get(selectedPaperId) : undefined;

  let nodes = graph.nodes.filter((node) => {
    if (filters.minYear && node.year && node.year < filters.minYear) {
      return false;
    }
    if (filters.year !== undefined && node.year !== filters.year) {
      return false;
    }
    if (filters.sameCommunityOnly && selectedNode) {
      return node.community === selectedNode.community;
    }
    return true;
  });

  nodes = nodes
    .sort((left, right) => {
      if (left.isSeed) {
        return -1;
      }
      if (right.isSeed) {
        return 1;
      }
      return right.score - left.score;
    })
    .slice(0, Math.max(filters.nodeLimit, 1));

  const allowedIds = new Set(nodes.map((node) => node.id));
  const edges = graph.edges.filter((edge) => {
    if (!allowedIds.has(edge.source) || !allowedIds.has(edge.target)) {
      return false;
    }
    if (filters.strongOnly && edge.weight < 0.45) {
      return false;
    }
    return true;
  });

  const rankedPapers = graph.rankedPapers
    .filter((paper) => allowedIds.has(paper.id))
    .sort((left, right) => sortPapers(left, right, filters.sortBy, paperById));

  return { nodes, edges, rankedPapers };
}

function sortPapers(
  left: PaperCard,
  right: PaperCard,
  sortBy: GraphFilters["sortBy"],
  _paperById: Map<string, PaperCard>
): number {
  if (sortBy === "year") {
    return (right.year ?? 0) - (left.year ?? 0);
  }
  if (sortBy === "citedByCount") {
    return right.citedByCount - left.citedByCount;
  }
  return (right.score ?? 0) - (left.score ?? 0);
}
