from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import Database
from app.services.bookmark import BookmarkService


@pytest_asyncio.fixture
async def db(tmp_path):
    database = Database(tmp_path / "test.db")
    await database.connect()
    yield database
    await database.close()


@pytest_asyncio.fixture
async def bookmark_service(db):
    # Create session first so FK constraint on bookmarks is satisfied
    await db.execute("INSERT OR IGNORE INTO sessions (session_id) VALUES (?)", (SESSION_ID,))
    return BookmarkService(db)


SESSION_ID = "550e8400-e29b-41d4-a716-446655440000"


# --- Service tests ---

@pytest.mark.asyncio
async def test_toggle_bookmark_adds(bookmark_service, db):
    result = await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    assert result is True
    row = await db.execute_fetchone(
        "SELECT paper_id FROM bookmarks WHERE session_id = ? AND paper_id = ?",
        (SESSION_ID, "paper-1"),
    )
    assert row is not None


@pytest.mark.asyncio
async def test_toggle_bookmark_removes(bookmark_service, db):
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    result = await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    assert result is False
    row = await db.execute_fetchone(
        "SELECT paper_id FROM bookmarks WHERE session_id = ? AND paper_id = ?",
        (SESSION_ID, "paper-1"),
    )
    assert row is None


@pytest.mark.asyncio
async def test_toggle_bookmark_idempotent(bookmark_service):
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    assert await bookmark_service.is_bookmarked(SESSION_ID, "paper-1") is True
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    assert await bookmark_service.is_bookmarked(SESSION_ID, "paper-1") is False
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    assert await bookmark_service.is_bookmarked(SESSION_ID, "paper-1") is True


@pytest.mark.asyncio
async def test_list_bookmarks_empty(bookmark_service):
    result = await bookmark_service.list_bookmarks(SESSION_ID)
    assert result == []


@pytest.mark.asyncio
async def test_list_bookmarks_multiple(bookmark_service):
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-2")
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-3")
    result = await bookmark_service.list_bookmarks(SESSION_ID)
    assert len(result) == 3
    assert set(result) == {"paper-1", "paper-2", "paper-3"}


@pytest.mark.asyncio
async def test_is_bookmarked_true(bookmark_service):
    await bookmark_service.toggle_bookmark(SESSION_ID, "paper-1")
    assert await bookmark_service.is_bookmarked(SESSION_ID, "paper-1") is True


@pytest.mark.asyncio
async def test_is_bookmarked_false(bookmark_service):
    assert await bookmark_service.is_bookmarked(SESSION_ID, "paper-1") is False


# --- API endpoint tests ---

@pytest_asyncio.fixture
async def client(tmp_path):
    from app.main import app
    from app.core.database import Database
    from app.core.config import get_settings

    settings = get_settings()
    db = Database(tmp_path / "test.db")
    await db.connect()
    app.state.db = db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    await db.close()


@pytest.mark.asyncio
async def test_toggle_bookmark_endpoint(client):
    response = await client.post(
        "/api/bookmarks/test-paper-1",
        headers={"X-Session-Id": SESSION_ID},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_bookmarked"] is True


@pytest.mark.asyncio
async def test_list_bookmarks_endpoint(client):
    await client.post("/api/bookmarks/paper-a", headers={"X-Session-Id": SESSION_ID})
    response = await client.get("/api/bookmarks", headers={"X-Session-Id": SESSION_ID})
    assert response.status_code == 200
    data = response.json()
    assert "paper_ids" in data


@pytest.mark.asyncio
async def test_bookmark_status_endpoint(client):
    response = await client.get(
        "/api/bookmarks/test-paper-1/status",
        headers={"X-Session-Id": SESSION_ID},
    )
    assert response.status_code == 200
    data = response.json()
    assert "is_bookmarked" in data


@pytest.mark.asyncio
async def test_bookmark_without_session_returns_400(client):
    response = await client.post("/api/bookmarks/test-paper-1")
    assert response.status_code == 400
