import type { PaperCard, PaperDetail } from "../types";

type DetailPaper = PaperDetail | PaperCard | null;

type PaperDetailProps = {
  paper: DetailPaper;
  onOpenSource?: (url: string) => void;
  emptyMessage?: string;
};

export function PaperDetailPanel({ paper, onOpenSource, emptyMessage }: PaperDetailProps) {
  return (
    <aside className="cp-right">
      {paper ? (
        <div className="cp-detail">
          <h2>{paper.title}</h2>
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

          {"sourceUrl" in paper && paper.sourceUrl ? (
            <button className="cp-open-link" onClick={() => onOpenSource?.(paper.sourceUrl!)} type="button">
              Open source page
            </button>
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
