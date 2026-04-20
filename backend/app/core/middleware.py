from __future__ import annotations

import re
import time

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)

logger = structlog.get_logger("scholar.request")


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """Log every API request with method, path, status, duration_ms, session_id."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.monotonic()

        # Extract session_id from X-Session-Id header
        session_id = request.headers.get("x-session-id", "")
        if session_id and not UUID_RE.match(session_id):
            session_id = "invalid"

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(session_id=session_id)

        response = await call_next(request)

        duration_ms = round((time.monotonic() - start) * 1000, 2)

        logger.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
            session_id=session_id,
        )

        return response
