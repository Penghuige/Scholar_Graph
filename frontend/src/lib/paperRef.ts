import type { PaperDetail, PaperInputRef } from "../types";

const ARXIV_ID_RE = /^(\d{4}\.\d{4,5}(v\d+)?|[a-z\-]+(\/)[\d.]+(v\d+)?)$/i;
const DOI_RE = /^10\.\d{4,9}\/\S+$/i;

export function readPaperRef(params: URLSearchParams): PaperInputRef {
  return {
    paperId: params.get("paper_id"),
    doi: params.get("doi"),
    title: params.get("title"),
  };
}

export function buildPaperRefQuery(input: PaperInputRef): string {
  const params = new URLSearchParams();
  if (input.paperId) {
    params.set("paper_id", input.paperId);
  } else if (input.doi) {
    params.set("doi", input.doi);
  } else if (input.title) {
    params.set("title", input.title);
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

export function deriveGraphRef(paper: PaperDetail | null, fallback: PaperInputRef): PaperInputRef {
  if (paper?.id) {
    return { paperId: paper.id };
  }
  if (paper?.doi) {
    return { doi: paper.doi };
  }
  if (paper?.title) {
    return { title: paper.title };
  }
  return fallback;
}

export function parseFreeformPaperInput(value: string): PaperInputRef {
  const trimmed = value.trim();
  if (!trimmed) {
    return {};
  }
  if (DOI_RE.test(trimmed)) {
    return { doi: trimmed };
  }
  if (ARXIV_ID_RE.test(trimmed)) {
    return { paperId: trimmed };
  }
  return { title: trimmed };
}
