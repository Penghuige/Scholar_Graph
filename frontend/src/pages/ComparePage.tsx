import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { copyCitation, fetchCitationPath, resolvePaper, searchPapers } from "../api/client";
import type { CitationPathResult } from "../api/client";
import { PaperList } from "../components/PaperList";
import { Toast, useToast } from "../components/Toast";
import { buildPaperRefQuery, parseFreeformPaperInput, readPaperRef } from "../lib/paperRef";
import type { PaperDetail, SearchCandidate } from "../types";

function buildComparisonRefQuery(paperA: PaperDetail | null, paperB: PaperDetail | null): string {
  const params = new URLSearchParams();
  if (paperA) params.set("paperA", paperA.id);
  if (paperB) params.set("paperB", paperB.id);
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export function ComparePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { toastMessage, showToast, dismissToast } = useToast();

  // Paper A state
  const [queryA, setQueryA] = useState("");
  const [paperA, setPaperA] = useState<PaperDetail | null>(null);
  const [candidatesA, setCandidatesA] = useState<SearchCandidate[]>([]);
  const [loadingA, setLoadingA] = useState(false);

  // Paper B state
  const [queryB, setQueryB] = useState("");
  const [paperB, setPaperB] = useState<PaperDetail | null>(null);
  const [candidatesB, setCandidatesB] = useState<SearchCandidate[]>([]);
  const [loadingB, setLoadingB] = useState(false);

  // Citation state
  const [citationFormat, setCitationFormat] = useState<"bibtex" | "apa" | "mla">("bibtex");
  const [copyLoadingA, setCopyLoadingA] = useState(false);
  const [copyLoadingB, setCopyLoadingB] = useState(false);

  // Citation path state
  const [pathLoading, setPathLoading] = useState(false);
  const [citationPathResult, setCitationPathResult] = useState<CitationPathResult | null>(null);

  // Read URL params to pre-populate papers — only depends on searchParams, not paperA/paperB
  useEffect(() => {
    let cancelled = false;
    const paperAId = searchParams.get("paperA");
    const paperBId = searchParams.get("paperB");

    async function loadPapers() {
      if (paperAId) {
        setLoadingA(true);
        try {
          const r = await resolvePaper({ paperId: paperAId });
          if (!cancelled && r.resolvedPaper) {
            setPaperA(r.resolvedPaper);
          }
        } catch {
          // silently fail — user sees empty panel A
        } finally {
          if (!cancelled) setLoadingA(false);
        }
      }
      if (paperBId) {
        setLoadingB(true);
        try {
          const r = await resolvePaper({ paperId: paperBId });
          if (!cancelled && r.resolvedPaper) {
            setPaperB(r.resolvedPaper);
          }
        } catch {
          // silently fail
        } finally {
          if (!cancelled) setLoadingB(false);
        }
      }
    }

    loadPapers();
    return () => { cancelled = true; };
  }, [searchParams]);

  // Derive URL params when papers change — only after initial load is complete
  // to avoid overwriting the original navigation URL while loading is in progress
  useEffect(() => {
    if (loadingA || loadingB) return;
    const ref = buildComparisonRefQuery(paperA, paperB);
    if (ref) {
      navigate(ref, { replace: true });
    }
  }, [paperA, paperB, loadingA, loadingB, navigate]);

  async function handleSearchA() {
    const parsed = parseFreeformPaperInput(queryA);
    if (!parsed.paperId && !parsed.doi && !parsed.title) return;

    setLoadingA(true);
    try {
      const result = await searchPapers(parsed.title || parsed.paperId || "");
      const matched = result.matchedPaper;
      const similar = result.similarPapers;
      setCandidatesA([
        ...(matched ? [matched] : []),
        ...similar,
      ]);
    } catch {
      setCandidatesA([]);
    } finally {
      setLoadingA(false);
    }
  }

  async function handleSearchB() {
    const parsed = parseFreeformPaperInput(queryB);
    if (!parsed.paperId && !parsed.doi && !parsed.title) return;

    setLoadingB(true);
    try {
      const result = await searchPapers(parsed.title || parsed.paperId || "");
      const matched = result.matchedPaper;
      const similar = result.similarPapers;
      setCandidatesB([
        ...(matched ? [matched] : []),
        ...similar,
      ]);
    } catch {
      setCandidatesB([]);
    } finally {
      setLoadingB(false);
    }
  }

  function handleSelectA(candidateId: string) {
    setLoadingA(true);
    resolvePaper({ paperId: candidateId })
      .then((r) => {
        setPaperA(r.resolvedPaper);
        setCandidatesA([]);
        setQueryA(r.resolvedPaper.title);
      })
      .catch(() => {})
      .finally(() => setLoadingA(false));
  }

  function handleSelectB(candidateId: string) {
    setLoadingB(true);
    resolvePaper({ paperId: candidateId })
      .then((r) => {
        setPaperB(r.resolvedPaper);
        setCandidatesB([]);
        setQueryB(r.resolvedPaper.title);
      })
      .catch(() => {})
      .finally(() => setLoadingB(false));
  }

  async function handleCopyCitationA() {
    if (!paperA) return;
    setCopyLoadingA(true);
    try {
      const result = await copyCitation(paperA.id, citationFormat);
      await navigator.clipboard.writeText(result.citation);
      showToast("已复制到剪贴板");
    } catch {
      showToast("复制引用失败，请重试");
    } finally {
      setCopyLoadingA(false);
    }
  }

  async function handleCopyCitationB() {
    if (!paperB) return;
    setCopyLoadingB(true);
    try {
      const result = await copyCitation(paperB.id, citationFormat);
      await navigator.clipboard.writeText(result.citation);
      showToast("已复制到剪贴板");
    } catch {
      showToast("复制引用失败，请重试");
    } finally {
      setCopyLoadingB(false);
    }
  }

  async function handleFindPath() {
    if (!paperA?.openAlexId || !paperB?.openAlexId) return;
    setPathLoading(true);
    setCitationPathResult(null);
    try {
      const result = await fetchCitationPath(paperA.openAlexId, paperB.openAlexId);
      setCitationPathResult(result);
    } catch {
      setCitationPathResult({ path: [], hops: 0 });
    } finally {
      setPathLoading(false);
    }
  }

  function handleShowInGraph() {
    if (!citationPathResult?.path.length) return;
    const pathIds = citationPathResult.path.map((p) => p.id).join(",");
    navigate(`/demo/graph?highlight_path=${encodeURIComponent(pathIds)}`);
  }

  // Shared topics: intersection by name
  const sharedTopics =
    paperA && paperB
      ? (paperA.topicObjects ?? [])
          .filter((tA) => (paperB!.topicObjects ?? []).some((tB) => tA.name === tB.name))
          .map((t) => t.name)
      : [];

  // Shared authors: intersection by name
  const sharedAuthors =
    paperA && paperB
      ? (paperA.authorObjects ?? [])
          .filter((aA) => (paperB!.authorObjects ?? []).some((aB) => aA.name === aB.name))
          .map((a) => a.name)
      : [];

  // Shared references: intersection of referencedWorkIds
  const sharedRefs =
    paperA && paperB
      ? (paperA.referencedWorkIds ?? []).filter((id) =>
          (paperB!.referencedWorkIds ?? []).includes(id),
        )
      : [];

  const hasA = paperA !== null;
  const hasB = paperB !== null;
  const hasBoth = hasA && hasB;

  // arXiv mode: referencedWorkIds will be empty since demo uses arXiv data
  const isArXivMode = !paperA?.openAlexId && !paperB?.openAlexId;

  return (
    <div className="demo-page">
      <header className="demo-header">
        <div>
          <div className="demo-brand">ScholarNet Demo</div>
          <div className="demo-header-caption">模拟学者网论文对比页</div>
        </div>
        <div className="demo-header-actions">
          <Link to="/bookmarks" className="demo-chip" style={{ textDecoration: "none", cursor: "pointer" }}>我的收藏</Link>
          <span className="demo-chip">数据源 arXiv</span>
          <span className="demo-chip">对比页入口</span>
        </div>
      </header>

      {isArXivMode && hasBoth && (
        <div className="cp-arxiv-banner">
          <span>引用路径需要 OpenAlex 数据源</span>
          <button
            className="cp-arxiv-banner-btn"
            onClick={() => navigate("/demo/paper")}
            type="button"
          >
            切换数据源
          </button>
        </div>
      )}

      <section className="demo-search-panel">
        <div className="demo-search-copy">
          <h1>论文对比页</h1>
          <p>选择两篇论文，查看它们在主题、作者和引用关系上的重叠情况。</p>
        </div>
      </section>

      <main className="compare-layout">
        {/* Paper A Panel */}
        <section className="compare-panel">
          <div className="compare-panel-header">
            <h2>论文 A</h2>
          </div>
          <div className="compare-search-row">
            <input
              className="cp-search-input"
              value={queryA}
              onChange={(e) => setQueryA(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") handleSearchA();
              }}
              placeholder="输入论文标题或 paper_id"
            />
            <button
              className="cp-search-button"
              onClick={handleSearchA}
              disabled={loadingA}
              type="button"
            >
              {loadingA ? "搜索中..." : "搜索"}
            </button>
          </div>
          {candidatesA.length > 0 && (
            <PaperList
              title="候选论文"
              papers={candidatesA}
              selectedPaperId={paperA?.id}
              onSelectPaper={handleSelectA}
              emptyMessage="无候选论文"
            />
          )}
          {paperA ? (
            <PaperDetailCard
              paper={paperA}
              citationFormat={citationFormat}
              setCitationFormat={setCitationFormat}
              onCopyCitation={handleCopyCitationA}
              copyLoading={copyLoadingA}
            />
          ) : (
            <div className="compare-empty-card">
              <p>选择两篇论文进行对比</p>
              <p>使用上方搜索栏查找并选择论文</p>
            </div>
          )}
        </section>

        {/* Paper B Panel */}
        <section className="compare-panel">
          <div className="compare-panel-header">
            <h2>论文 B</h2>
          </div>
          <div className="compare-search-row">
            <input
              className="cp-search-input"
              value={queryB}
              onChange={(e) => setQueryB(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") handleSearchB();
              }}
              placeholder="输入论文标题或 paper_id"
            />
            <button
              className="cp-search-button"
              onClick={handleSearchB}
              disabled={loadingB}
              type="button"
            >
              {loadingB ? "搜索中..." : "搜索"}
            </button>
          </div>
          {candidatesB.length > 0 && (
            <PaperList
              title="候选论文"
              papers={candidatesB}
              selectedPaperId={paperB?.id}
              onSelectPaper={handleSelectB}
              emptyMessage="无候选论文"
            />
          )}
          {paperB ? (
            <PaperDetailCard
              paper={paperB}
              citationFormat={citationFormat}
              setCitationFormat={setCitationFormat}
              onCopyCitation={handleCopyCitationB}
              copyLoading={copyLoadingB}
            />
          ) : (
            <div className="compare-empty-card">
              <p>选择两篇论文进行对比</p>
              <p>使用上方搜索栏查找并选择论文</p>
            </div>
          )}
        </section>
      </main>

      {/* Comparison Section */}
      {hasBoth && (
        <section className="compare-summary">
          <h3>对比结果</h3>
          <div className="compare-summary-grid">
            <div className="compare-summary-item">
              <span className="compare-summary-label">共同主题</span>
              <span className="compare-summary-count">共同 {sharedTopics.length} 个</span>
              <div className="compare-summary-tags">
                {sharedTopics.map((t) => (
                  <span key={t} className="cp-topic-tag">{t}</span>
                ))}
              </div>
            </div>
            <div className="compare-summary-item">
              <span className="compare-summary-label">共同作者</span>
              <span className="compare-summary-count">共同 {sharedAuthors.length} 个</span>
              <div className="compare-summary-tags">
                {sharedAuthors.map((a) => (
                  <span key={a} className="cp-topic-tag">{a}</span>
                ))}
              </div>
            </div>
            <div className="compare-summary-item">
              <span className="compare-summary-label">共同引用</span>
              {sharedRefs.length === 0 ? (
                <span className="compare-summary-unavailable">暂无共同引用</span>
              ) : (
                <>
                  <span className="compare-summary-count">共同 {sharedRefs.length} 篇</span>
                  <div className="compare-summary-tags">
                    {sharedRefs.map((id) => (
                      <span key={id} className="cp-topic-tag">{id}</span>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Citation Path Section */}
      {hasBoth && (
        <section className="compare-path-section">
          <div className="compare-path-row">
            {paperA?.openAlexId && paperB?.openAlexId ? (
              <button
                className="path-btn"
                onClick={handleFindPath}
                disabled={pathLoading}
                type="button"
              >
                {pathLoading ? "查找中..." : "查找引用路径"}
              </button>
            ) : (
              <button
                className="path-btn"
                disabled
                title="引用路径需要 OpenAlex 数据源"
                type="button"
              >
                查找引用路径
              </button>
            )}
          </div>

          {citationPathResult !== null && (
            <div className="compare-path-result">
              {citationPathResult.path.length > 0 ? (
                <>
                  <p className="path-chain">
                    {citationPathResult.path.map((p) => p.id).join(" → ")}
                  </p>
                  <p className="path-info">({citationPathResult.hops} 跳)</p>
                  <button
                    className="path-show-btn"
                    onClick={handleShowInGraph}
                    type="button"
                  >
                    在图谱中显示
                  </button>
                </>
              ) : (
                <p className="path-no-result">未找到引用路径</p>
              )}
            </div>
          )}
        </section>
      )}

      {toastMessage && <Toast message={toastMessage} onDismiss={dismissToast} />}
    </div>
  );
}

type PaperDetailCardProps = {
  paper: PaperDetail;
  citationFormat: "bibtex" | "apa" | "mla";
  setCitationFormat: (f: "bibtex" | "apa" | "mla") => void;
  onCopyCitation: () => void;
  copyLoading: boolean;
};

function PaperDetailCard({
  paper,
  citationFormat,
  setCitationFormat,
  onCopyCitation,
  copyLoading,
}: PaperDetailCardProps) {
  return (
    <article className="compare-detail-card">
      <div className="demo-paper-badge">论文详情</div>
      <h2>{paper.title}</h2>
      <p className="demo-paper-authors">{paper.authorObjects?.map((a) => a.name).join(", ") || paper.authors.join(", ") || "未知作者"}</p>
      <div className="demo-meta-grid">
        <div>
          <span>年份</span>
          <strong>{paper.year ?? "--"}</strong>
        </div>
        <div>
          <span>来源</span>
          <strong>{paper.venue ?? "arXiv"}</strong>
        </div>
        <div>
          <span>DOI</span>
          <strong>{paper.doi ?? "暂无"}</strong>
        </div>
        <div>
          <span>引用数</span>
          <strong>{paper.citedByCount ?? "--"}</strong>
        </div>
      </div>

      <div className="cp-topic-list">
        {(paper.topicObjects ?? paper.topics ?? []).map((topic) => (
          <span key={typeof topic === "string" ? topic : topic.name}>
            {typeof topic === "string" ? topic : topic.name}
          </span>
        ))}
      </div>

      <section className="demo-paper-section">
        <h3>摘要</h3>
        <p className="compare-abstract">
          {paper.abstract || "当前论文暂无摘要。"}
        </p>
      </section>

      <div className="demo-paper-actions">
        <div className="paper-action-row">
          <button
            className="citation-btn"
            disabled={copyLoading}
            onClick={onCopyCitation}
            type="button"
          >
            复制引用 ▾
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
  );
}