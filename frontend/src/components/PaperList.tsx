import type { PaperCard } from "../types";

type PaperListProps = {
  title: string;
  papers: PaperCard[];
  selectedPaperId?: string;
  onSelectPaper: (paperId: string) => void;
  onComparePaper?: (paperId: string) => void;
  emptyMessage: string;
};

export function PaperList({
  title,
  papers,
  selectedPaperId,
  onSelectPaper,
  onComparePaper,
  emptyMessage
}: PaperListProps) {
  return (
    <aside className="cp-left">
      <div className="cp-side-head">
        <h2>{title}</h2>
        <span>{papers.length}</span>
      </div>
      <div className="cp-list">
        {papers.length === 0 ? <div className="cp-list-empty">{emptyMessage}</div> : null}
        {papers.map((paper, index) => (
          <div
            key={paper.id}
            className={`cp-list-item ${selectedPaperId === paper.id ? "active" : ""}`}
          >
            <button
              className="cp-list-select"
              onClick={() => onSelectPaper(paper.id)}
              type="button"
            >
              <div className="cp-list-index">{index + 1}</div>
              <div className="cp-list-main">
                <strong>{paper.title}</strong>
                <span>{paper.authors.slice(0, 3).join(", ") || "Unknown authors"}</span>
                <span>{paper.relationSummary || paper.venue || "Click to explore this paper"}</span>
              </div>
              <div className="cp-list-meta">
                <span>{paper.year ?? "--"}</span>
                <span>{paper.score ? paper.score.toFixed(2) : ""}</span>
              </div>
            </button>
            {onComparePaper ? (
              <button
                className="cp-list-compare"
                onClick={(e) => { e.stopPropagation(); onComparePaper(paper.id); }}
                type="button"
                title="对比"
              >
                ⚖
              </button>
            ) : null}
          </div>
        ))}
      </div>
    </aside>
  );
}
