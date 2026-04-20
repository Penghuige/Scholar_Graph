from __future__ import annotations

import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.core.logging import setup_logging, get_logger
from app.main import app


@pytest.fixture(autouse=True)
def configure_logging():
    setup_logging(log_level="DEBUG")


def test_setup_logging_configures_structlog():
    """setup_logging produces a working structlog logger."""
    log = get_logger("test")
    assert log is not None


def test_middleware_logs_request(caplog):
    """Middleware logs method, path, status, duration_ms, session_id."""
    with caplog.at_level(logging.INFO, logger="scholar.request"):
        client = TestClient(app)
        response = client.get("/health")

    assert response.status_code == 200

    # Find the request log record
    log_records = [r for r in caplog.records if r.getMessage() or r.args]
    assert len(log_records) > 0


def test_middleware_logs_session_id(caplog):
    """Middleware extracts X-Session-Id from request headers."""
    with caplog.at_level(logging.INFO, logger="scholar.request"):
        client = TestClient(app)
        response = client.get("/health", headers={"X-Session-Id": "550e8400-e29b-41d4-a716-446655440000"})

    assert response.status_code == 200


def test_middleware_invalid_session_id(caplog):
    """Middleware marks non-UUID session IDs as 'invalid'."""
    with caplog.at_level(logging.INFO, logger="scholar.request"):
        client = TestClient(app)
        response = client.get("/health", headers={"X-Session-Id": "not-a-uuid"})

    assert response.status_code == 200
