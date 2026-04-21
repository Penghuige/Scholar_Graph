from __future__ import annotations

import pytest
import pytest_asyncio

from app.core.database import Database


@pytest_asyncio.fixture
async def db(tmp_path):
    database = Database(tmp_path / "test.db")
    await database.connect()
    yield database
    await database.close()


@pytest.mark.asyncio
async def test_database_creates_file_on_connect(tmp_path):
    db_path = tmp_path / "test.db"
    db = Database(db_path)
    assert not db_path.exists()
    await db.connect()
    assert db_path.exists()
    await db.close()


@pytest.mark.asyncio
async def test_database_creates_tables(db):
    rows = await db.execute_fetchall(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    table_names = {row["name"] for row in rows}
    assert "sessions" in table_names
    assert "bookmarks" in table_names
    assert "search_history" in table_names


@pytest.mark.asyncio
async def test_database_wal_mode(db):
    row = await db.execute_fetchone("PRAGMA journal_mode")
    assert row is not None
    assert row["journal_mode"] == "wal"


@pytest.mark.asyncio
async def test_migration_version_tracking(db):
    row = await db.execute_fetchone("SELECT MAX(version) as version FROM _schema_version")
    assert row is not None
    assert row["version"] == 1


@pytest.mark.asyncio
async def test_session_insert(db):
    session_id = "550e8400-e29b-41d4-a716-446655440000"
    await db.execute("INSERT INTO sessions (session_id) VALUES (?)", (session_id,))
    row = await db.execute_fetchone("SELECT session_id FROM sessions WHERE session_id = ?", (session_id,))
    assert row is not None
    assert row["session_id"] == session_id


@pytest.mark.asyncio
async def test_session_insert_or_ignore(db):
    session_id = "550e8400-e29b-41d4-a716-446655440001"
    await db.execute("INSERT OR IGNORE INTO sessions (session_id) VALUES (?)", (session_id,))
    await db.execute("INSERT OR IGNORE INTO sessions (session_id) VALUES (?)", (session_id,))
    rows = await db.execute_fetchall("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_bookmark_unique_constraint(db):
    session_id = "550e8400-e29b-41d4-a716-446655440002"
    paper_id = "arxiv:2301.00001"
    await db.execute("INSERT INTO sessions (session_id) VALUES (?)", (session_id,))
    await db.execute(
        "INSERT INTO bookmarks (session_id, paper_id) VALUES (?, ?)",
        (session_id, paper_id),
    )
    with pytest.raises(Exception):
        await db.execute(
            "INSERT INTO bookmarks (session_id, paper_id) VALUES (?, ?)",
            (session_id, paper_id),
        )
