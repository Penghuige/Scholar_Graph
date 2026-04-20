from __future__ import annotations

import asyncio
import time
from enum import Enum
from typing import Any, Callable, Awaitable

import structlog

logger = structlog.get_logger("scholar.circuit_breaker")


class BreakerState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpenError(RuntimeError):
    """Raised when the circuit breaker is open and the call is rejected."""
    pass


class CircuitBreaker:
    """Per-provider circuit breaker with CLOSED/OPEN/HALF_OPEN states.

    - CLOSED: Normal operation. Failures increment counter.
    - OPEN: All calls fail fast. After cooldown, transitions to HALF_OPEN.
    - HALF_OPEN: Allows one probe request. Success → CLOSED, failure → OPEN.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        cooldown_seconds: float = 30.0,
    ) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._state = BreakerState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float | None = None
        self._half_open_lock = asyncio.Lock()

    @property
    def state(self) -> BreakerState:
        """Current state, automatically transitions OPEN → HALF_OPEN after cooldown."""
        if self._state == BreakerState.OPEN and self._last_failure_time is not None:
            if time.monotonic() - self._last_failure_time >= self.cooldown_seconds:
                self._state = BreakerState.HALF_OPEN
        return self._state

    async def call(self, func: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
        """Execute func through the circuit breaker.

        - CLOSED: Execute normally, track failures.
        - OPEN: Fail fast with CircuitBreakerOpenError.
        - HALF_OPEN: Allow one probe (no retries). Success → CLOSED, failure → OPEN.
        """
        current_state = self.state

        if current_state == BreakerState.OPEN:
            logger.warning("circuit_breaker_open", breaker=self.name)
            raise CircuitBreakerOpenError(
                f"Circuit breaker '{self.name}' is open"
            )

        if current_state == BreakerState.HALF_OPEN:
            # Only one probe at a time; others fail fast
            if self._half_open_lock.locked():
                raise CircuitBreakerOpenError(
                    f"Circuit breaker '{self.name}' is open (probe in progress)"
                )
            async with self._half_open_lock:
                try:
                    result = await func(*args, **kwargs)
                    self._on_success()
                    logger.info("circuit_breaker_closed", breaker=self.name, via="half_open_probe")
                    return result
                except Exception as exc:
                    self._on_failure()
                    logger.warning("circuit_breaker_reopened", breaker=self.name)
                    raise

        # CLOSED state — normal execution
        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as exc:
            self._on_failure()
            raise

    def _on_success(self) -> None:
        self._failure_count = 0
        self._state = BreakerState.CLOSED

    def _on_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._state = BreakerState.OPEN
            self._last_failure_time = time.monotonic()
            logger.warning(
                "circuit_breaker_opened",
                breaker=self.name,
                failure_count=self._failure_count,
                threshold=self.failure_threshold,
            )

    def reset(self) -> None:
        """Manually reset the breaker to closed state."""
        self._failure_count = 0
        self._state = BreakerState.CLOSED
        self._last_failure_time = None
