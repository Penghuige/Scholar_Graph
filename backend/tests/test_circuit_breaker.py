from __future__ import annotations

import asyncio
import time

import pytest

from app.core.circuit_breaker import BreakerState, CircuitBreaker, CircuitBreakerOpenError


@pytest.fixture
def breaker() -> CircuitBreaker:
    return CircuitBreaker(name="test", failure_threshold=3, cooldown_seconds=0.1)


def test_initial_state_is_closed(breaker: CircuitBreaker):
    assert breaker.state == BreakerState.CLOSED


@pytest.mark.asyncio
async def test_success_keeps_closed(breaker: CircuitBreaker):
    async def ok():
        return "result"

    result = await breaker.call(ok)
    assert result == "result"
    assert breaker.state == BreakerState.CLOSED


@pytest.mark.asyncio
async def test_failures_open_breaker(breaker: CircuitBreaker):
    async def fail():
        raise RuntimeError("boom")

    for _ in range(breaker.failure_threshold):
        with pytest.raises(RuntimeError):
            await breaker.call(fail)

    assert breaker.state == BreakerState.OPEN


@pytest.mark.asyncio
async def test_open_breaker_fails_fast(breaker: CircuitBreaker):
    async def fail():
        raise RuntimeError("boom")

    # Open the breaker
    for _ in range(breaker.failure_threshold):
        with pytest.raises(RuntimeError):
            await breaker.call(fail)

    # Next call should fail fast with CircuitBreakerOpenError
    with pytest.raises(CircuitBreakerOpenError):
        await breaker.call(fail)


@pytest.mark.asyncio
async def test_half_open_after_cooldown(breaker: CircuitBreaker):
    async def fail():
        raise RuntimeError("boom")

    # Open the breaker
    for _ in range(breaker.failure_threshold):
        with pytest.raises(RuntimeError):
            await breaker.call(fail)

    assert breaker.state == BreakerState.OPEN

    # Wait for cooldown
    await asyncio.sleep(0.15)

    assert breaker.state == BreakerState.HALF_OPEN


@pytest.mark.asyncio
async def test_half_open_success_closes_breaker(breaker: CircuitBreaker):
    call_count = 0

    async def flaky():
        nonlocal call_count
        call_count += 1
        if call_count <= breaker.failure_threshold:
            raise RuntimeError("boom")
        return "ok"

    # Open the breaker
    for _ in range(breaker.failure_threshold):
        with pytest.raises(RuntimeError):
            await breaker.call(flaky)

    # Wait for cooldown
    await asyncio.sleep(0.15)

    # Probe succeeds → closes breaker
    result = await breaker.call(flaky)
    assert result == "ok"
    assert breaker.state == BreakerState.CLOSED


@pytest.mark.asyncio
async def test_half_open_failure_reopens_breaker(breaker: CircuitBreaker):
    async def fail():
        raise RuntimeError("boom")

    # Open the breaker
    for _ in range(breaker.failure_threshold):
        with pytest.raises(RuntimeError):
            await breaker.call(fail)

    # Wait for cooldown
    await asyncio.sleep(0.15)

    # Probe fails → reopens breaker
    with pytest.raises(RuntimeError):
        await breaker.call(fail)

    assert breaker.state == BreakerState.OPEN


@pytest.mark.asyncio
async def test_success_resets_failure_count(breaker: CircuitBreaker):
    async def fail():
        raise RuntimeError("boom")

    async def ok():
        return "ok"

    # 2 failures (below threshold of 3)
    with pytest.raises(RuntimeError):
        await breaker.call(fail)
    with pytest.raises(RuntimeError):
        await breaker.call(fail)

    # Success resets count
    await breaker.call(ok)

    # 2 more failures should NOT open the breaker (count reset)
    with pytest.raises(RuntimeError):
        await breaker.call(fail)
    with pytest.raises(RuntimeError):
        await breaker.call(fail)

    assert breaker.state == BreakerState.CLOSED


@pytest.mark.asyncio
async def test_reset_method(breaker: CircuitBreaker):
    async def fail():
        raise RuntimeError("boom")

    for _ in range(breaker.failure_threshold):
        with pytest.raises(RuntimeError):
            await breaker.call(fail)

    assert breaker.state == BreakerState.OPEN

    breaker.reset()
    assert breaker.state == BreakerState.CLOSED
