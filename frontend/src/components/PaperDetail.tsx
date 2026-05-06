import { useState, useEffect } from "react";
import type { PaperCard, PaperDetail } from "../types";

type DetailPaper = PaperDetail | PaperCard | null;

type PaperDetailProps = {
  paper: DetailPaper;
  onOpenSource?: (url: string) => void;
  emptyMessage?: string;
  showBookmark?: boolean;
  /** Compare button: calls with (paperId) where paperId is this panel's paper */
  onCompare?: (paperId: string) => void;
  /** Build knowledge graph for the current paper */
  onBuildGraph?: (paperId: string) => void;
};

export function PaperDetailPanel({ paper, onOpenSource, emptyMessage, showBookmark, onCompare, onBuildGraph }: PaperDetailProps) {
  return (
    <aside className="cp-right">
      {paper ? (
        <div className="cp-detail">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
            <h2 style={{ margin: 0 }}>{paper.title}</h2>
            <div style={{ display: "flex", gap: "4px", flexShrink: 0 }}>
              {onCompare ? (
                <button
                  onClick={() => onCompare(paper.id)}
                  type="button"
                  title="对比"
                  style={{
                    background: "none",
                    border: "none",
                    cursor: "pointer",
                    fontSize: "1.1rem",
                    padding: "4px",
                    color: "#2aa9ba",
                  }}
                >
                  ⚖
                </button>
              ) : null}
              {showBookmark ? <BookmarkButtonInline paperId={paper.id} /> : null}
            </div>
          </div>
          <p className="cp-detail-authors">
            {(paper.authors || []).slice(0, 6).join(", ") || "Unknown authors"}
          </p>
          <p className="cp-detail-meta">
            {paper.year ?? "Unknown year"} | {paper.venue ?? "arXiv / unknown venue"}
          </p>
          <p className="cp-detail-meta">Citations: {paper.citedByCount}</p>

          {paper.relationSummary ? (
            <div className="cp-detail-summary">{paper.relationSummary}</div>
          ) : null}

          <div className="cp-topic-list">
            {(paper.topics || []).slice(0, 8).map((topic) => (
              <span key={topic}>{topic}</span>
            ))}
          </div>

          <div className="cp-abstract-block">
            <strong>Abstract</strong>
            <p>{paper.abstract || "No abstract is available for the current paper."}</p>
          </div>

          {"scoreBreakdown" in paper && paper.scoreBreakdown ? (
            <div className="cp-score-block">
              <strong>Score breakdown</strong>
              {Object.entries(paper.scoreBreakdown).map(([key, value]) => (
                <div key={key} className="cp-score-row">
                  <span>{key}</span>
                  <span>{value.toFixed(2)}</span>
                </div>
              ))}
            </div>
          ) : null}

          {paper ? (
            <div style={{ display: "flex", gap: "8px", marginTop: "12px" }}>
              {"sourceUrl" in paper && paper.sourceUrl ? (
                <button onClick={() => onOpenSource?.(paper.sourceUrl!)} type="button" style={{ height: "42px", padding: "0 18px", border: "0", borderRadius: "999px", background: "#2aa9ba", color: "#ffffff", fontSize: "14px", fontWeight: 400 }}>
                  打开原界面
                </button>
              ) : null}
              {onBuildGraph ? (
                <button
                  onClick={() => onBuildGraph(paper.id)}
                  type="button"
                  style={{ height: "42px", padding: "0 18px", border: "0", borderRadius: "999px", background: "#2aa9ba", color: "#ffffff", fontSize: "14px", fontWeight: 400 }}
                >
                  构建知识图谱
                </button>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : (
        <div className="cp-detail-empty">
          {emptyMessage || "先选择一篇论文，右侧会显示摘要、作者、主题和推荐说明。"}
        </div>
      )}
    </aside>
  );
}

function BookmarkButtonInline({ paperId }: { paperId: string }) {
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    import("../api/client").then(({ getBookmarkStatus, toggleBookmark }) => {
      getBookmarkStatus(paperId)
        .then((res) => setIsBookmarked(res.is_bookmarked))
        .catch(() => setIsBookmarked(false))
        .finally(() => setLoading(false));
    });
  }, [paperId]);

  async function handleClick() {
    setLoading(true);
    try {
      const { toggleBookmark: toggle } = await import("../api/client");
      const res = await toggle(paperId);
      setIsBookmarked(res.is_bookmarked);
    } catch {
      // silent fail
    } finally {
      setLoading(false);
    }
  }

  return (
    <button
      onClick={handleClick}
      disabled={loading}
      title={isBookmarked ? "取消收藏" : "收藏"}
      style={{
        background: "none",
        border: "none",
        cursor: loading ? "wait" : "pointer",
        fontSize: "1.2rem",
        padding: "4px",
        flexShrink: 0,
        color: isBookmarked ? "#2aa9ba" : "#9aa5b1",
      }}
    >
      {isBookmarked ? "★" : "☆"}
    </button>
  );
}
