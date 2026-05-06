import { useState, useEffect } from "react";
import { listSearchHistory, clearSearchHistory } from "../api/client";
import type { SearchHistoryEntry } from "../types";

interface SearchHistoryProps {
  onReRun: (query: string) => void;
}

export function SearchHistory({ onReRun }: SearchHistoryProps) {
  const [history, setHistory] = useState<SearchHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState(true);

  useEffect(() => {
    loadHistory();
  }, []);

  async function loadHistory() {
    setLoading(true);
    try {
      const res = await listSearchHistory();
      setHistory(res.history);
    } catch {
      // Silently fail — history is non-essential
    } finally {
      setLoading(false);
    }
  }

  async function handleClear() {
    if (!confirm("确认清除所有搜索历史？")) return;
    try {
      await clearSearchHistory();
      setHistory([]);
    } catch {
      // Silently fail
    }
  }

  if (loading) {
    return (
      <div className="sh-widget sh-widget--loading">
        <div className="sh-loading-dots">
          <span></span><span></span><span></span>
        </div>
      </div>
    );
  }

  if (history.length === 0) {
    return (
      <div className="sh-widget sh-widget--empty">
        <span className="sh-empty-icon">◇</span>
        <span className="sh-empty-text">暂无搜索历史</span>
      </div>
    );
  }

  return (
    <div className="sh-widget">
      <div className="sh-header" onClick={() => setExpanded(!expanded)}>
        <div className="sh-header-left">
          <svg className="sh-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10"/>
            <polyline points="12,6 12,12 16,14"/>
          </svg>
          <span className="sh-title">搜索历史</span>
          <span className="sh-count">{history.length}</span>
        </div>
        <div className="sh-header-right">
          {expanded ? (
            <svg className="sh-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <polyline points="18,15 12,9 6,15"/>
            </svg>
          ) : (
            <svg className="sh-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <polyline points="6,9 12,15 18,9"/>
            </svg>
          )}
        </div>
      </div>

      {expanded && (
        <ul className="sh-list">
          {history.map((entry, index) => (
            <li
              key={entry.id}
              className="sh-item"
              onClick={() => onReRun(entry.query)}
              style={{ animationDelay: `${index * 30}ms` }}
            >
              <span className="sh-item-query">{entry.query}</span>
              <span className="sh-item-meta">
                <span className="sh-item-count">{entry.result_count}篇</span>
                <svg className="sh-item-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polyline points="9,18 15,12 9,6"/>
                </svg>
              </span>
            </li>
          ))}
        </ul>
      )}

      <div className="sh-footer">
        <button className="sh-clear-btn" onClick={handleClear}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="3,6 5,6 21,6"/>
            <path d="M19,6v14a2,2,0,0,1-2,2H7a2,2,0,0,1-2-2V6M8,6V4a2,2,0,0,1,2-2h4a2,2,0,0,1,2,2V6"/>
          </svg>
          清空历史
        </button>
      </div>
    </div>
  );
}
