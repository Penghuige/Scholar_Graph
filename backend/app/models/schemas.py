from __future__ import annotations

from pydantic import BaseModel, Field


class Author(BaseModel):
    id: str
    name: str


class Topic(BaseModel):
    id: str
    name: str
    score: float | None = None


class PaperCard(BaseModel):
    id: str
    title: str
    year: int | None = None
    authors: list[str] = Field(default_factory=list)
    venue: str | None = None
    citedByCount: int = 0
    abstract: str | None = None
    topics: list[str] = Field(default_factory=list)
    score: float | None = None
    relationSummary: str | None = None
    scoreBreakdown: dict[str, float] = Field(default_factory=dict)


class PaperDetail(PaperCard):
    authorObjects: list[Author] = Field(default_factory=list)
    topicObjects: list[Topic] = Field(default_factory=list)
    doi: str | None = None
    openAlexId: str | None = None
    sourceUrl: str | None = None
    relatedWorkIds: list[str] = Field(default_factory=list)
    referencedWorkIds: list[str] = Field(default_factory=list)


class SearchCandidate(PaperCard):
    titleSimilarity: float
    matchType: str


class PaperSearchResponse(BaseModel):
    query: str
    normalizedQuery: str
    matchedPaper: SearchCandidate | None = None
    similarPapers: list[SearchCandidate] = Field(default_factory=list)


class PaperInputRef(BaseModel):
    paperId: str | None = None
    doi: str | None = None
    title: str | None = None


class PaperResolveResponse(BaseModel):
    inputRef: PaperInputRef
    resolvedBy: str
    resolvedPaper: PaperDetail
    similarCandidates: list[SearchCandidate] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    label: str
    year: int | None = None
    size: float
    color: str
    score: float
    isSeed: bool = False
    community: int = 0
    citedByCount: int = 0


class GraphEdge(BaseModel):
    source: str
    target: str
    weight: float
    relationType: str


class GraphStats(BaseModel):
    nodeCount: int
    edgeCount: int
    maxScore: float
    minScore: float


class GraphResponse(BaseModel):
    seed: PaperDetail
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    communities: dict[int, list[str]]
    rankedPapers: list[PaperCard]
    stats: GraphStats


class GraphAnalysisResponse(GraphResponse):
    inputRef: PaperInputRef
    resolvedBy: str
    resolvedSeed: PaperDetail


class BookmarkToggleResponse(BaseModel):
    paper_id: str
    is_bookmarked: bool


class BookmarkListResponse(BaseModel):
    session_id: str
    paper_ids: list[str]


class SearchHistoryEntry(BaseModel):
    id: int
    query: str
    result_count: int
    created_at: str


class SearchHistoryResponse(BaseModel):
    session_id: str
    history: list[SearchHistoryEntry]


class ClearHistoryResponse(BaseModel):
    session_id: str
    cleared: bool


class CitationPathEntry(BaseModel):
    id: str


class CitationPathResponse(BaseModel):
    path: list[CitationPathEntry]
    hops: int


class RecommendationItem(BaseModel):
    """A recommended paper with its similarity score to the bookmark union."""
    paper: PaperCard
    similarity: float  # cosine similarity to bookmark union, 0.0–1.0

    model_config = {"from_attributes": True}


class RecommendationsResponse(BaseModel):
    """Response for the recommendations endpoint."""
    session_id: str
    recommendations: list[RecommendationItem]
    bookmark_count: int  # how many bookmarks were used as the signal
