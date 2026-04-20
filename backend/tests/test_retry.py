from __future__ import annotations

import pytest
import httpx

from app.core.retry import _is_transient, make_retry_decorator


def test_is_transient_timeout():
    """TimeoutException is retryable."""
    assert _is_transient(httpx.TimeoutException("timeout")) is True


def test_is_transient_5xx():
    """5xx HTTPStatusError is retryable."""
    request = httpx.Request("GET", "https://example.com")
    response = httpx.Response(500, request=request)
    exc = httpx.HTTPStatusError("500", request=request, response=response)
    assert _is_transient(exc) is True


def test_is_transient_4xx():
    """4xx HTTPStatusError is NOT retryable."""
    request = httpx.Request("GET", "https://example.com")
    response = httpx.Response(404, request=request)
    exc = httpx.HTTPStatusError("404", request=request, response=response)
    assert _is_transient(exc) is False


def test_is_transient_connection_error():
    """Non-timeout connection error is NOT retryable."""
    assert _is_transient(httpx.ConnectError("refused")) is False


def test_retry_succeeds_after_transient_failures():
    """Retry decorator succeeds after transient failures resolve."""
    attempts = 0

    @make_retry_decorator(max_attempts=3, backoff_base=0.01, backoff_max=0.1)
    async def flaky_call():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.TimeoutException("timeout")
        return "ok"

    import asyncio
    result = asyncio.get_event_loop().run_until_complete(flaky_call())
    assert result == "ok"
    assert attempts == 3


def test_retry_exhausts_attempts():
    """Retry decorator raises after max attempts exhausted."""
    @make_retry_decorator(max_attempts=2, backoff_base=0.01, backoff_max=0.1)
    async def always_fails():
        raise httpx.TimeoutException("timeout")

    import asyncio
    with pytest.raises(httpx.TimeoutException):
        asyncio.get_event_loop().run_until_complete(always_fails())
