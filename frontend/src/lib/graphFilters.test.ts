import { describe, expect, it } from "vitest";

import { applyGraphFilters } from "./graphFilters";
import type { GraphResponse } from "../types";

const graph: GraphResponse = {
  seed: {
    id: "W0",
    title: "seed",
    authors: [],
    citedByCount: 0,
    topics: [],
    relatedWorkIds: [],
    referencedWorkIds: []
  },
  nodes: [
    { id: "W0", label: "seed", size: 30, color: "#000", score: 1, isSeed: true, community: 0, citedByCount: 0 },
    { id: "W1", label: "A", size: 20, color: "#111", score: 0.8, isSeed: false, community: 0, citedByCount: 10, year: 2022 },
    { id: "W2", label: "B", size: 18, color: "#222", score: 0.6, isSeed: false, community: 1, citedByCount: 5, year: 2018 }
  ],
  edges: [
    { source: "W0", target: "W1", weight: 0.6, relationType: "direct-citation" },
    { source: "W0", target: "W2", weight: 0.3, relationType: "co-citation-proxy" }
  ],
  communities: { 0: ["W0", "W1"], 1: ["W2"] },
  rankedPapers: [
    { id: "W1", title: "A", authors: [], citedByCount: 10, topics: [], score: 0.8, year: 2022 },
    { id: "W2", title: "B", authors: [], citedByCount: 5, topics: [], score: 0.6, year: 2018 }
  ],
  stats: { nodeCount: 3, edgeCount: 2, maxScore: 1, minScore: 0.6 }
};

describe("applyGraphFilters", () => {
  it("filters weak edges when strong mode is enabled", () => {
    const filtered = applyGraphFilters(
      graph,
      { nodeLimit: 10, strongOnly: true, sameCommunityOnly: false, sortBy: "score" },
      "W0"
    );

    expect(filtered.edges).toHaveLength(1);
    expect(filtered.edges[0].target).toBe("W1");
  });

  it("keeps only the selected node community when community filter is enabled", () => {
    const filtered = applyGraphFilters(
      graph,
      { nodeLimit: 10, strongOnly: false, sameCommunityOnly: true, sortBy: "score" },
      "W1"
    );

    expect(filtered.nodes.map((node) => node.id)).toEqual(["W0", "W1"]);
  });
});
