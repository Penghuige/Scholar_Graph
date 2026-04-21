from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import aiosqlite

from app.core.config import get_settings


class Database:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self._db_path)
        self._connection.row_factory = aiosqlite.Row
        await self._connection.execute("PRAGMA journal_mode=WAL")
        await self._connection.execute("PRAGMA foreign_keys=ON")
        await self._run_migrations()

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()
            self._connection = None

    async def _run_migrations(self) -> None:
        assert self._connection is not None
        await self._connection.execute(
            "CREATE TABLE IF NOT EXISTS _schema_version (version INTEGER PRIMARY KEY)"
        )
        await self._connection.commit()

        cursor = await self._connection.execute("SELECT MAX(version) FROM _schema_version")
        row = await cursor.fetchone()
        current_version = row[0] if row[0] is not None else 0

        migrations_dir = Path(__file__).parent / "migrations"
        if not migrations_dir.exists():
            return

        sql_files = sorted(migrations_dir.glob("*.sql"))
        for sql_file in sql_files:
            try:
                version = int(sql_file.stem.split("_")[0])
            except (ValueError, IndexError):
                continue
            if version > current_version:
                sql = sql_file.read_text()
                await self._connection.executescript(sql)
                await self._connection.execute(
                    "INSERT INTO _schema_version (version) VALUES (?)",
                    (version,),
                )
                await self._connection.commit()

    async def execute(self, query: str, params: tuple = ()) -> aiosqlite.Cursor:
        assert self._connection is not None
        cursor = await self._connection.execute(query, params)
        await self._connection.commit()
        return cursor

    async def execute_fetchall(self, query: str, params: tuple = ()) -> list[dict]:
        assert self._connection is not None
        cursor = await self._connection.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def execute_fetchone(self, query: str, params: tuple = ()) -> dict | None:
        assert self._connection is not None
        cursor = await self._connection.execute(query, params)
        row = await cursor.fetchone()
        return dict(row) if row is not None else None


@lru_cache
def get_database() -> Database:
    settings = get_settings()
    db = Database(settings.database_path)
    return db
