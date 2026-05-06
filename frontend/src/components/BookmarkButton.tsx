import { useState, useEffect } from "react";
import { toggleBookmark, getBookmarkStatus } from "../api/client";

interface BookmarkButtonProps {
  paperId: string;
}

export function BookmarkButton({ paperId }: BookmarkButtonProps) {
  const [isBookmarked, setIsBookmarked] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getBookmarkStatus(paperId)
      .then((res) => setIsBookmarked(res.is_bookmarked))
      .catch(() => setIsBookmarked(false))
      .finally(() => setLoading(false));
  }, [paperId]);

  const handleClick = async () => {
    setLoading(true);
    try {
      const res = await toggleBookmark(paperId);
      setIsBookmarked(res.is_bookmarked);
    } finally {
      setLoading(false);
    }
  };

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
        color: isBookmarked ? "#2aa9ba" : "#9aa5b1",
      }}
    >
      {isBookmarked ? "★" : "☆"}
    </button>
  );
}
