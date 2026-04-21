from __future__ import annotations

from fastapi import Request

from app.core.database import Database


class SearchHistoryService:
    def __init__(self, db: Database):
        self._db = db

    async def record_search(self, session_id: str, query: str, result_count: int = 0) -> None:
        """Record a search query with dedup: max 1 entry per normalized query per day."""
        normalized = query.strip().lower()
        existing = await self._db.execute_fetchone(
            "SELECT id FROM search_history WHERE session_id = ? AND normalized_query = ? AND date(created_at) = date('now')",
            (session_id, normalized),
        )
        if existing:
            await self._db.execute(
                "UPDATE search_history SET result_count = ?, query = ? WHERE id = ?",
                (result_count, query, existing["id"]),
            )
        else:
            await self._db.execute(
                "INSERT INTO search_history (session_id, query, normalized_query, result_count) VALUES (?, ?, ?, ?)",
                (session_id, query, normalized, result_count),
            )

    async def list_history(self, session_id: str, limit: int = 50) -> list[dict]:
        """Return search history entries, newest first."""
        rows = await self._db.execute_fetchall(
            "SELECT id, query, result_count, created_at FROM search_history WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
            (session_id, limit),
        )
        return rows

    async def clear_history(self, session_id: str) -> int:
        """Clear all search history for a session. Returns number of deleted rows."""
        await self._db.execute(
            "DELETE FROM search_history WHERE session_id = ?",
            (session_id,),
        )
        return 0


def get_search_history_service(request: Request) -> SearchHistoryService:
    db: Database = request.app.state.db
    return SearchHistoryService(db)
