from __future__ import annotations

from fastapi import Request

from app.core.database import Database


class BookmarkService:
    def __init__(self, db: Database):
        self._db = db

    async def toggle_bookmark(self, session_id: str, paper_id: str) -> bool:
        """Toggle bookmark. Returns True if bookmarked, False if removed."""
        existing = await self._db.execute_fetchone(
            "SELECT 1 FROM bookmarks WHERE session_id = ? AND paper_id = ?",
            (session_id, paper_id),
        )
        if existing:
            await self._db.execute(
                "DELETE FROM bookmarks WHERE session_id = ? AND paper_id = ?",
                (session_id, paper_id),
            )
            return False
        else:
            await self._db.execute(
                "INSERT INTO bookmarks (session_id, paper_id) VALUES (?, ?)",
                (session_id, paper_id),
            )
            return True

    async def list_bookmarks(self, session_id: str) -> list[str]:
        """Return list of bookmarked paper_ids, newest first."""
        rows = await self._db.execute_fetchall(
            "SELECT paper_id FROM bookmarks WHERE session_id = ? ORDER BY created_at DESC",
            (session_id,),
        )
        return [row["paper_id"] for row in rows]

    async def is_bookmarked(self, session_id: str, paper_id: str) -> bool:
        """Check if a paper is bookmarked."""
        row = await self._db.execute_fetchone(
            "SELECT 1 FROM bookmarks WHERE session_id = ? AND paper_id = ?",
            (session_id, paper_id),
        )
        return row is not None


def get_bookmark_service(request: Request) -> BookmarkService:
    db: Database = request.app.state.db
    return BookmarkService(db)
