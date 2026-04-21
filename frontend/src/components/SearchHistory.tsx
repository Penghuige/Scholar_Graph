import { useState, useEffect } from "react";
import { listSearchHistory, clearSearchHistory } from "../api/client";
import type { SearchHistoryEntry } from "../types";

interface SearchHistoryProps {
  onReRun: (query: string) => void;
}

export function SearchHistory({ onReRun }: SearchHistoryProps) {
  const [history, setHistory] = useState<SearchHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);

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

  if (loading) return <div>加载中...</div>;
  if (history.length === 0) return null;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3>搜索历史</h3>
        <button onClick={handleClear} style={{ fontSize: "0.8rem", color: "#666" }}>
          清除历史
        </button>
      </div>
      <ul style={{ listStyle: "none", padding: 0 }}>
        {history.map((entry) => (
          <li
            key={entry.id}
            onClick={() => onReRun(entry.query)}
            style={{
              padding: "8px",
              cursor: "pointer",
              borderBottom: "1px solid #eee",
            }}
          >
            <span>{entry.query}</span>
            <span style={{ fontSize: "0.8rem", color: "#999", marginLeft: "8px" }}>
              {entry.result_count} 个结果
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
