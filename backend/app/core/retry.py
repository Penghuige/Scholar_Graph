from __future__ import annotations

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
    wait_random,
    before_sleep_log,
)

import structlog

logger = structlog.get_logger("scholar.retry")


def _is_transient(exc: BaseException) -> bool:
    """Return True if the exception is a transient failure worth retrying."""
    if isinstance(exc, httpx.TimeoutException):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    # Provider errors wrapping httpx errors are also retryable
    if isinstance(exc, RuntimeError):
        cause = exc.__cause__
        if isinstance(cause, httpx.TimeoutException):
            return True
        if isinstance(cause, httpx.HTTPStatusError):
            return cause.response.status_code >= 500
    return False


def make_retry_decorator(
    max_attempts: int = 3,
    backoff_base: float = 1.0,
    backoff_max: float = 10.0,
):
    """Create a tenacity retry decorator with the given configuration.

    Retries on transient failures (5xx, timeout) with exponential backoff + jitter.
    """
    return retry(
        retry=retry_if_exception(_is_transient),
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=backoff_base, max=backoff_max) + wait_random(0, 1),
        before_sleep=before_sleep_log(logger, logging_level=30),  # WARNING level
        reraise=True,
    )
