import type { SearchCandidate } from "../types";

type SearchBarProps = {
  query: string;
  onQueryChange: (value: string) => void;
  onSearch: () => void;
  loading: boolean;
  results: SearchCandidate[];
  hasSearched?: boolean;
  onSelectPaper: (paper: SearchCandidate) => void;
};

export function SearchBar({
  query,
  onQueryChange,
  onSearch,
  loading,
  results,
  hasSearched,
  onSelectPaper
}: SearchBarProps) {
  return (
    <section className="search-shell">
      <div className="search-row">
        <input
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder="Enter a full paper title or an approximate title"
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              onSearch();
            }
          }}
        />
        <button onClick={onSearch} disabled={loading}>
          {loading ? "Searching..." : "Search paper"}
        </button>
      </div>
      {results.length > 0 ? (
        <div className="search-results">
          {results.map((paper) => (
            <button key={paper.id} className="search-result-card" onClick={() => onSelectPaper(paper)}>
              <strong>{paper.title}</strong>
              <span>{paper.authors.slice(0, 3).join(", ") || "Unknown authors"}</span>
              <span>
                {paper.year ?? "Unknown year"} | {paper.venue ?? "arXiv"}
              </span>
            </button>
          ))}
        </div>
      ) : null}
      {hasSearched && !loading && results.length === 0 ? (
        <div className="search-empty-state">
          No results found yet. Try the full English paper title or a shorter approximate title.
        </div>
      ) : null}
    </section>
  );
}
