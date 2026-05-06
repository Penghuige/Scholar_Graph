import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getRecommendations } from "../api/client";
import type { RecommendationItem } from "../types";

function navigateToCompare(navigate: (path: string) => void, paperB: string) {
  navigate(`/demo/compare?paperB=${encodeURIComponent(paperB)}`);
}

export default function RecommendationsPage() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [recommendations, setRecommendations] = useState<RecommendationItem[]>([]);
  const [bookmarkCount, setBookmarkCount] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    getRecommendations(10)
      .then((data) => {
        if (cancelled) return;
        setRecommendations(data.recommendations);
        setBookmarkCount(data.bookmark_count);
        setLoading(false);
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setError(err.message || "加载推荐失败");
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return (
      <div className="cp-recommend-page">
        <div className="cp-loading">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="cp-skeleton-card" />
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="cp-recommend-page">
        <div className="cp-error">错误: {error}</div>
      </div>
    );
  }

  if (recommendations.length === 0) {
    return (
      <div className="cp-recommend-page">
        <div className="cp-empty-state">
          <p>收藏一些论文后，我会为你推荐相关论文</p>
          <button onClick={() => navigate("/demo/paper")} type="button">
            去搜索论文
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="cp-recommend-page">
      <header className="cp-recommend-header">
        <h1>为你推荐</h1>
        <span className="cp-recommend-meta">
          基于 {bookmarkCount} 篇收藏论文
        </span>
      </header>

      <div className="cp-recommend-grid">
        {recommendations.map((item) => (
          <article
            key={item.paper.id}
            className="cp-recommend-card"
          >
            <div className="cp-card-header">
              <h2 className="cp-card-title">{item.paper.title}</h2>
              <button
                className="cp-card-compare"
                onClick={(e) => { e.stopPropagation(); navigateToCompare(navigate, item.paper.id); }}
                type="button"
                title="对比"
              >
                ⚖
              </button>
            </div>
            <div className="cp-card-meta">
              {item.paper.authors.slice(0, 3).join(", ")}
              {item.paper.authors.length > 3 && " 等"}
              {item.paper.year && ` · ${item.paper.year}`}
            </div>
            <p className="cp-card-abstract">
              {item.paper.abstract?.slice(0, 200)}
              {item.paper.abstract && item.paper.abstract.length > 200 && "…"}
            </p>
            <div className="cp-card-similarity">
              <span className="cp-similarity-label">相似度</span>
              <div className="cp-similarity-bar">
                <div
                  className="cp-similarity-fill"
                  style={{ width: `${Math.round(item.similarity * 100)}%` }}
                />
              </div>
              <span className="cp-similarity-value">{Math.round(item.similarity * 100)}%</span>
            </div>
            <div
              className="cp-card-overlay"
              onClick={() => navigate(`/demo/paper?paper_id=${item.paper.id}`)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  navigate(`/demo/paper?paper_id=${item.paper.id}`);
                }
              }}
            />
          </article>
        ))}
      </div>
    </div>
  );
}
