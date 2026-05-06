import { useState, useEffect } from "react";
import { listBookmarks, resolvePaper } from "../api/client";
import type { PaperDetail } from "../types";
import { PaperList } from "../components/PaperList";
import { PaperDetailPanel } from "../components/PaperDetail";

export function BookmarksPage() {
  const [papers, setPapers] = useState<PaperDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    loadBookmarks();
  }, []);

  async function loadBookmarks() {
    setLoading(true);
    setError(null);
    try {
      const { paper_ids } = await listBookmarks();
      const details = await Promise.all(
        paper_ids.map(async (id) => {
          try {
            const res = await resolvePaper({ paperId: id });
            return res.resolvedPaper;
          } catch {
            return null;
          }
        }),
      );
      setPapers(details.filter((d): d is PaperDetail => d !== null));
    } catch {
      setError("加载收藏失败");
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <div className="demo-page">
        <header className="demo-header">
          <div>
            <div className="demo-brand">ScholarNet Demo</div>
            <div className="demo-header-caption">我的收藏</div>
          </div>
        </header>
        <div style={{ display: "grid", placeItems: "center", minHeight: "40vh" }}>
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "16px" }}>
            <div className="bp-loading-ring" />
            <span style={{ color: "#6d7c8d", fontSize: "0.9rem" }}>正在加载收藏论文...</span>
          </div>
        </div>
      </div>
    );
  }
  if (error) return <div className="demo-page"><div className="cp-error">{error}</div></div>;

  const selectedPaper = selectedId ? papers.find((p) => p.id === selectedId) ?? null : null;

  return (
    <div className="demo-page">
      <header className="demo-header">
        <div>
          <div className="demo-brand">ScholarNet Demo</div>
          <div className="demo-header-caption">我的收藏</div>
        </div>
      </header>

      {papers.length === 0 ? (
        <div className="demo-detail-layout">
          <div className="demo-empty-card">暂无收藏论文</div>
        </div>
      ) : (
        <main className="demo-detail-layout">
          <PaperList
            title="我的收藏"
            papers={papers}
            selectedPaperId={selectedId ?? undefined}
            onSelectPaper={setSelectedId}
            emptyMessage="暂无收藏论文"
          />
          <PaperDetailPanel paper={selectedPaper} />
        </main>
      )}
    </div>
  );
}
