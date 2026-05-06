import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { copyCitation, resolvePaper, searchPapers } from "../api/client";
import { BookmarkButton } from "../components/BookmarkButton";
import { PaperList } from "../components/PaperList";
import { SearchHistory } from "../components/SearchHistory";
import { Toast, useToast } from "../components/Toast";
import { buildPaperRefQuery, deriveGraphRef, parseFreeformPaperInput, readPaperRef } from "../lib/paperRef";
import type { PaperResolveResponse, SearchCandidate } from "../types";

export function DemoPaperPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const currentRef = readPaperRef(searchParams);
  const hasInputRef = Boolean(currentRef.paperId || currentRef.doi || currentRef.title);

  const [query, setQuery] = useState(currentRef.title || currentRef.paperId || currentRef.doi || "");
  const [resolveResult, setResolveResult] = useState<PaperResolveResponse | null>(null);
  const [fallbackCandidates, setFallbackCandidates] = useState<SearchCandidate[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [citationFormat, setCitationFormat] = useState<"bibtex" | "apa" | "mla">("bibtex");
  const [copyLoading, setCopyLoading] = useState(false);
  const { toastMessage, showToast, dismissToast } = useToast();

  useEffect(() => {
    setQuery(currentRef.title || currentRef.paperId || currentRef.doi || "");
  }, [currentRef.doi, currentRef.paperId, currentRef.title]);

  useEffect(() => {
    if (!hasInputRef) {
      setResolveResult(null);
      setFallbackCandidates([]);
      setError(null);
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);
    setFallbackCandidates([]);

    void resolvePaper(currentRef)
      .then((result) => {
        if (!active) {
          return;
        }
        setResolveResult(result);
      })
      .catch(async (loadError) => {
        if (!active) {
          return;
        }
        setResolveResult(null);

        if (currentRef.title) {
          try {
            const searchResult = await searchPapers(currentRef.title);
            if (!active) {
              return;
            }
            setFallbackCandidates([
              ...(searchResult.matchedPaper ? [searchResult.matchedPaper] : []),
              ...searchResult.similarPapers,
            ]);
            setError("未能直接识别目标论文，下面提供了相似题目候选。");
            return;
          } catch {
            // Fall through to the original error if fallback search also fails.
          }
        }

        setError(loadError instanceof Error ? loadError.message : "论文解析失败");
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [currentRef.doi, currentRef.paperId, currentRef.title, hasInputRef]);

  const resolvedPaper = resolveResult?.resolvedPaper ?? null;
  const graphRef = deriveGraphRef(resolvedPaper, currentRef);
  const candidatePapers = dedupeCandidates(resolveResult?.similarCandidates ?? [], fallbackCandidates);

  // Fallback: when resolved by paper_id (no title in URL), similarCandidates is empty.
  // Use the resolved paper's title to search for similar candidates.
  useEffect(() => {
    if (!resolvedPaper) return;
    if ((resolveResult?.similarCandidates ?? []).length > 0) return;
    const title = resolvedPaper.title;
    if (!title) return;

    let cancelled = false;
    setError(null);
    setFallbackCandidates([]);

    searchPapers(title)
      .then((searchResult) => {
        if (cancelled) return;
        const candidates = [
          ...(searchResult.matchedPaper ? [searchResult.matchedPaper] : []),
          ...searchResult.similarPapers,
        ];
        if (cancelled) return;
        if (candidates.length > 0) {
          setFallbackCandidates(candidates);
        }
      })
      .catch(() => {
        // Silent fallback failure — candidates stay empty
      });

    return () => {
      cancelled = true;
    };
  }, [resolvedPaper, resolveResult?.similarCandidates]);

  function handleSearch() {
    const parsed = parseFreeformPaperInput(query);
    if (!parsed.paperId && !parsed.doi && !parsed.title) {
      return;
    }
    navigate(`/demo/paper${buildPaperRefQuery(parsed)}`);
  }

  function handleSelectCandidate(paperId: string) {
    navigate(`/demo/paper?paper_id=${encodeURIComponent(paperId)}`);
  }

  function openGraphPage() {
    navigate(`/demo/graph${buildPaperRefQuery(graphRef)}`);
  }

  function handleCompareCandidate(candidateId: string) {
    if (!resolvedPaper) return;
    navigate(`/demo/compare?paperA=${encodeURIComponent(resolvedPaper.id)}&paperB=${encodeURIComponent(candidateId)}`);
  }

  async function handleCopyCitation() {
    if (!resolvedPaper) return;
    setCopyLoading(true);
    try {
      const result = await copyCitation(resolvedPaper.id, citationFormat);
      await navigator.clipboard.writeText(result.citation);
      showToast("已复制到剪贴板");
    } catch {
      showToast("复制引用失败，请重试");
    } finally {
      setCopyLoading(false);
    }
  }

  return (
    <div className="demo-page">
      <header className="demo-header">
        <div>
          <div className="demo-brand">ScholarNet Demo</div>
          <div className="demo-header-caption">模拟学者网论文详情页</div>
        </div>
        <div className="demo-header-actions">
          <Link to="/bookmarks" className="demo-chip" style={{ textDecoration: "none", cursor: "pointer" }}>我的收藏</Link>
          <span className="demo-chip">数据源 arXiv</span>
          <span className="demo-chip">详情页入口</span>
        </div>
      </header>

      <section className="demo-search-panel">
        <div className="demo-search-copy">
          <h1>论文详情页 Demo</h1>
          <p>这里模拟学者网论文详情页。后续接入真实学者网时，只需要在详情页加一个按钮并跳转到这里即可。</p>
        </div>
        <div className="demo-search-row">
          <input
            className="cp-search-input"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                handleSearch();
              }
            }}
            placeholder="输入 arXiv 标题、paper_id 或 DOI"
          />
          <button className="cp-search-button" onClick={handleSearch} disabled={loading} type="button">
            {loading ? "识别中..." : "识别论文"}
          </button>
        </div>
        <SearchHistory onReRun={(q) => {
          setQuery(q);
          const parsed = parseFreeformPaperInput(q);
          if (parsed.paperId || parsed.doi || parsed.title) {
            navigate(`/demo/paper${buildPaperRefQuery(parsed)}`);
          }
        }} />
      </section>

      {error ? <div className="cp-error">{error}</div> : null}

      <main className="demo-detail-layout">
        <section className="demo-paper-main">
          <div className="demo-section-head">
            <div>
              <strong>目标论文详情</strong>
              <span>
                {resolveResult
                  ? `解析方式：${labelForResolvedBy(resolveResult.resolvedBy)}`
                  : "输入标题后，这里会展示模拟学者网论文详情。"}
              </span>
            </div>
            {resolvedPaper ? (
              <button className="cp-search-button" onClick={openGraphPage} type="button">
                查看相关知识图谱
              </button>
            ) : null}
          </div>

          {loading ? (
            <div className="demo-empty-card">正在解析论文信息...</div>
          ) : resolvedPaper ? (
            <article className="demo-paper-card">
              <div className="demo-paper-badge">{labelForResolvedBy(resolveResult?.resolvedBy)}</div>
              <h2>{resolvedPaper.title}</h2>
              <p className="demo-paper-authors">{resolvedPaper.authors.join(", ") || "未知作者"}</p>
              <div className="demo-meta-grid">
                <div>
                  <span>年份</span>
                  <strong>{resolvedPaper.year ?? "--"}</strong>
                </div>
                <div>
                  <span>来源</span>
                  <strong>{resolvedPaper.venue ?? "arXiv"}</strong>
                </div>
                <div>
                  <span>DOI</span>
                  <strong>{resolvedPaper.doi ?? "暂无"}</strong>
                </div>
                <div>
                  <span>paper_id</span>
                  <strong>{resolvedPaper.id}</strong>
                </div>
              </div>

              <div className="cp-topic-list">
                {(resolvedPaper.topics || []).map((topic) => (
                  <span key={topic}>{topic}</span>
                ))}
              </div>

              <section className="demo-paper-section">
                <h3>摘要</h3>
                <p>{resolvedPaper.abstract || "当前论文暂无摘要。"}</p>
              </section>

              {candidatePapers.length ? (
                <section className="demo-paper-section">
                  <h3>相似题目候选</h3>
                  <p>如果标题输错或输入不完整，可以从右侧候选论文中快速切换到更准确的种子论文。</p>
                </section>
              ) : null}

              <div className="demo-paper-actions">
                <button className="cp-search-button" onClick={openGraphPage} type="button">
                  查看相关知识图谱
                </button>
                {resolvedPaper ? (
                  <BookmarkButton paperId={resolvedPaper.id} />
                ) : null}
                {resolvedPaper.sourceUrl ? (
                  <button
                    className="cp-open-link"
                    onClick={() => window.open(resolvedPaper.sourceUrl!, "_blank", "noopener,noreferrer")}
                    type="button"
                  >
                    打开 arXiv 页面
                  </button>
                ) : null}
                <div className="paper-action-row">
                  <button
                    className="citation-btn"
                    disabled={copyLoading}
                    onClick={handleCopyCitation}
                    type="button"
                  >
                    复制引用
                  </button>
                  <select
                    className="citation-format-select"
                    value={citationFormat}
                    onChange={(e) => setCitationFormat(e.target.value as "bibtex" | "apa" | "mla")}
                  >
                    <option value="bibtex">BibTeX</option>
                    <option value="apa">APA</option>
                    <option value="mla">MLA</option>
                  </select>
                </div>
              </div>
            </article>
          ) : (
            <div className="demo-empty-card">
              <p>先输入一篇论文标题、arXiv paper_id 或 DOI，系统会识别目标论文并展示模拟学者网详情页。</p>
              <p>示例：LLMRec: Large Language Models with Graph Augmentation for Recommendation</p>
            </div>
          )}
        </section>

        <PaperList
          title="相似题目候选"
          papers={candidatePapers}
          selectedPaperId={resolvedPaper?.id}
          onSelectPaper={handleSelectCandidate}
          onComparePaper={handleCompareCandidate}
          emptyMessage={
            hasInputRef
              ? "当前没有更多相似题目候选。"
              : "输入题目后，这里会展示相近标题候选，方便纠错和选择种子论文。"
          }
        />
      </main>
      {toastMessage && <Toast message={toastMessage} onDismiss={dismissToast} />}
    </div>
  );
}

function labelForResolvedBy(value?: string) {
  if (value === "paper_id") {
    return "paper_id 直达";
  }
  if (value === "doi") {
    return "DOI 解析";
  }
  if (value === "title") {
    return "标题匹配";
  }
  return "论文识别";
}

function dedupeCandidates(
  primary: SearchCandidate[],
  fallback: SearchCandidate[],
): SearchCandidate[] {
  const seen = new Set<string>();
  const merged: SearchCandidate[] = [];
  [...primary, ...fallback].forEach((candidate) => {
    if (seen.has(candidate.id)) {
      return;
    }
    seen.add(candidate.id);
    merged.push(candidate);
  });
  return merged;
}
