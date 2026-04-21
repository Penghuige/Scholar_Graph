import type {
  BookmarkListResponse,
  BookmarkToggleResponse,
  ClearHistoryResponse,
  GraphAnalysisResponse,
  GraphResponse,
  PaperDetail,
  PaperInputRef,
  PaperResolveResponse,
  PaperSearchResponse,
  RecommendationsResponse,
  SearchHistoryResponse,
} from "../types";
import { getSessionId } from "../lib/session";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

type GraphAnalysisOptions = {
  k?: number;
  minEdgeWeight?: number;
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  const headers = new Headers(options?.headers);
  headers.set("X-Session-Id", getSessionId());

  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch {
    throw new Error("无法连接到后端服务，请确认开发服务已经启动。");
  }

  if (!response.ok) {
    const raw = await response.text();
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      throw new Error(parsed.detail || raw || "请求失败");
    } catch {
      throw new Error(raw || "请求失败");
    }
  }

  return response.json() as Promise<T>;
}

function buildRefQuery(
  input: PaperInputRef,
  extra: Record<string, string | number | undefined> = {},
): string {
  const params = new URLSearchParams();
  if (input.paperId) {
    params.set("paper_id", input.paperId);
  }
  if (input.doi) {
    params.set("doi", input.doi);
  }
  if (input.title) {
    params.set("title", input.title);
  }

  Object.entries(extra).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      params.set(key, String(value));
    }
  });

  const query = params.toString();
  return query ? `?${query}` : "";
}

export function searchPapers(query: string): Promise<PaperSearchResponse> {
  return request<PaperSearchResponse>(`/papers/search?q=${encodeURIComponent(query)}`);
}

export function resolvePaper(input: PaperInputRef): Promise<PaperResolveResponse> {
  return request<PaperResolveResponse>(`/papers/resolve${buildRefQuery(input)}`);
}

export function getPaperDetail(paperId: string): Promise<PaperDetail> {
  return request<PaperDetail>(`/papers/${encodeURIComponent(paperId)}`);
}

export function getGraph(paperId: string, nodeLimit: number): Promise<GraphResponse> {
  return request<GraphResponse>(`/graphs/${encodeURIComponent(paperId)}?k=${nodeLimit}`);
}

export function getGraphAnalysis(
  input: PaperInputRef,
  options: GraphAnalysisOptions = {},
): Promise<GraphAnalysisResponse> {
  return request<GraphAnalysisResponse>(
    `/graph-analysis${buildRefQuery(input, {
      k: options.k,
      min_edge_weight: options.minEdgeWeight,
    })}`,
  );
}

export function expandGraph(seedId: string, nodeId: string): Promise<GraphResponse> {
  return request<GraphResponse>(
    `/graphs/${encodeURIComponent(seedId)}/expand?node_id=${encodeURIComponent(nodeId)}`,
  );
}

export function toggleBookmark(paperId: string): Promise<BookmarkToggleResponse> {
  return request<BookmarkToggleResponse>(`/bookmarks/${encodeURIComponent(paperId)}`, {
    method: "POST",
  });
}

export function listBookmarks(): Promise<BookmarkListResponse> {
  return request<BookmarkListResponse>("/bookmarks");
}

export function getBookmarkStatus(paperId: string): Promise<{ paper_id: string; is_bookmarked: boolean }> {
  return request<{ paper_id: string; is_bookmarked: boolean }>(`/bookmarks/${encodeURIComponent(paperId)}/status`);
}

export function listSearchHistory(limit?: number): Promise<SearchHistoryResponse> {
  const params = limit ? `?limit=${limit}` : "";
  return request<SearchHistoryResponse>(`/history${params}`);
}

export function clearSearchHistory(): Promise<ClearHistoryResponse> {
  return request<ClearHistoryResponse>("/history", { method: "DELETE" });
}

export async function copyCitation(
  paperId: string,
  format: "bibtex" | "apa" | "mla" = "bibtex",
): Promise<{ citation: string; format: string }> {
  const response = await fetch(
    `${API_BASE}/papers/${encodeURIComponent(paperId)}/cite?format=${format}`,
  );
  if (!response.ok) {
    throw new Error("获取引用格式失败");
  }
  return response.json() as Promise<{ citation: string; format: string }>;
}

export type CitationPathResult = {
  path: Array<{ id: string }>;
  hops: number;
};

export async function fetchCitationPath(
  paperA: string,
  paperB: string,
): Promise<CitationPathResult> {
  const response = await fetch(
    `${API_BASE}/papers/citation-path?paperA=${encodeURIComponent(paperA)}&paperB=${encodeURIComponent(paperB)}`,
  );
  if (!response.ok) {
    const raw = await response.text();
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      throw new Error(parsed.detail || raw || "查找引用路径失败");
    } catch {
      throw new Error(raw || "查找引用路径失败");
    }
  }
  return response.json() as Promise<CitationPathResult>;
}

export async function getRecommendations(limit = 10): Promise<RecommendationsResponse> {
  const response = await fetch(`${API_BASE}/recommendations?limit=${limit}`);
  if (!response.ok) {
    const raw = await response.text();
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      throw new Error(parsed.detail || raw || "请求失败");
    } catch {
      throw new Error(raw || "请求失败");
    }
  }
  return response.json() as Promise<RecommendationsResponse>;
}
