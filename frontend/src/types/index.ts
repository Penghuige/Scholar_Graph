export type Author = {
  id: string;
  name: string;
};

export type Topic = {
  id: string;
  name: string;
  score?: number | null;
};

export type PaperCard = {
  id: string;
  title: string;
  year?: number | null;
  authors: string[];
  venue?: string | null;
  citedByCount: number;
  abstract?: string | null;
  topics: string[];
  score?: number | null;
  relationSummary?: string | null;
  scoreBreakdown?: Record<string, number>;
};

export type PaperDetail = PaperCard & {
  authorObjects?: Author[];
  topicObjects?: Topic[];
  doi?: string | null;
  openAlexId?: string | null;
  sourceUrl?: string | null;
  relatedWorkIds: string[];
  referencedWorkIds: string[];
};

export type SearchCandidate = PaperCard & {
  titleSimilarity: number;
  matchType: "exact" | "high" | "similar" | string;
};

export type PaperSearchResponse = {
  query: string;
  normalizedQuery: string;
  matchedPaper?: SearchCandidate | null;
  similarPapers: SearchCandidate[];
};

export type PaperInputRef = {
  paperId?: string | null;
  doi?: string | null;
  title?: string | null;
};

export type PaperResolveResponse = {
  inputRef: PaperInputRef;
  resolvedBy: "paper_id" | "doi" | "title" | string;
  resolvedPaper: PaperDetail;
  similarCandidates: SearchCandidate[];
};

export type GraphNode = {
  id: string;
  label: string;
  year?: number | null;
  size: number;
  color: string;
  score: number;
  isSeed: boolean;
  community: number;
  citedByCount: number;
};

export type GraphEdge = {
  source: string;
  target: string;
  weight: number;
  relationType: string;
};

export type GraphStats = {
  nodeCount: number;
  edgeCount: number;
  maxScore: number;
  minScore: number;
};

export type GraphResponse = {
  seed: PaperDetail;
  nodes: GraphNode[];
  edges: GraphEdge[];
  communities: Record<number, string[]>;
  rankedPapers: PaperCard[];
  stats: GraphStats;
};

export type GraphAnalysisResponse = GraphResponse & {
  inputRef: PaperInputRef;
  resolvedBy: "paper_id" | "doi" | "title" | string;
  resolvedSeed: PaperDetail;
};

export type GraphFilters = {
  nodeLimit: number;
  minYear?: number;
  strongOnly: boolean;
  sameCommunityOnly: boolean;
  sortBy: "score" | "year" | "citedByCount";
  year?: number; // exact year filter from timeline
};

export interface BookmarkToggleResponse {
  paper_id: string;
  is_bookmarked: boolean;
}

export interface BookmarkListResponse {
  session_id: string;
  paper_ids: string[];
}

export interface SearchHistoryEntry {
  id: number;
  query: string;
  result_count: number;
  created_at: string;
}

export interface SearchHistoryResponse {
  session_id: string;
  history: SearchHistoryEntry[];
}

export interface ClearHistoryResponse {
  session_id: string;
  cleared: boolean;
}

export interface RecommendationItem {
  paper: PaperCard;
  similarity: number; // cosine similarity to bookmark union, 0.0–1.0
}

export interface RecommendationsResponse {
  session_id: string;
  recommendations: RecommendationItem[];
  bookmark_count: number;
}
