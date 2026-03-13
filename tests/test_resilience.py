"""Tests for the resilience layer."""

import pytest

from deep_research_agents.utils.resilience import (
    CircuitBreaker,
    CircuitState,
    FallbackChain,
    RetryPolicy,
    reset_all_breakers,
)


class TestRetryPolicy:
    @pytest.mark.asyncio
    async def test_success_on_first_try(self) -> None:
        policy = RetryPolicy(max_retries=3, base_delay=0.01)
        call_count = 0

        async def succeeds() -> str:
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await policy.execute(succeeds)
        assert result == "ok"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retries_on_failure(self) -> None:
        policy = RetryPolicy(max_retries=3, base_delay=0.01, jitter=0.0)
        call_count = 0

        async def fails_twice() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("transient error")
            return "ok"

        result = await policy.execute(fails_twice)
        assert result == "ok"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_exhausts_retries(self) -> None:
        policy = RetryPolicy(max_retries=2, base_delay=0.01, jitter=0.0)

        async def always_fails() -> str:
            raise ValueError("permanent error")

        with pytest.raises(RuntimeError, match="Failed after 2 retries"):
            await policy.execute(always_fails)


class TestFallbackChain:
    @pytest.mark.asyncio
    async def test_first_provider_succeeds(self) -> None:
        chain = FallbackChain(providers=["a", "b", "c"])
        calls: list[str] = []

        async def fn(provider: str) -> str:
            calls.append(provider)
            return f"result-{provider}"

        result = await chain.execute(fn)
        assert result == "result-a"
        assert calls == ["a"]

    @pytest.mark.asyncio
    async def test_fallback_to_second(self) -> None:
        chain = FallbackChain(providers=["a", "b"])

        async def fn(provider: str) -> str:
            if provider == "a":
                raise ValueError("a failed")
            return f"result-{provider}"

        result = await chain.execute(fn)
        assert result == "result-b"

    @pytest.mark.asyncio
    async def test_all_fail(self) -> None:
        chain = FallbackChain(providers=["a", "b"])

        async def fn(provider: str) -> str:
            raise ValueError(f"{provider} failed")

        with pytest.raises(RuntimeError, match="All 2 providers failed"):
            await chain.execute(fn)


class TestCircuitBreaker:
    def setup_method(self) -> None:
        reset_all_breakers()

    def test_starts_closed(self) -> None:
        cb = CircuitBreaker()
        assert cb.state == CircuitState.CLOSED
        assert cb.is_available()

    def test_opens_after_threshold(self) -> None:
        cb = CircuitBreaker(failure_threshold=3, failure_window=60.0)
        for _ in range(3):
            cb.record_failure()
        assert cb.state == CircuitState.OPEN
        assert not cb.is_available()

    def test_resets_on_success(self) -> None:
        cb = CircuitBreaker(failure_threshold=3)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()
        assert cb.state == CircuitState.CLOSED
        assert cb.is_available()

    @pytest.mark.asyncio
    async def test_execute_success(self) -> None:
        cb = CircuitBreaker()

        async def fn() -> str:
            return "ok"

        result = await cb.execute(fn)
        assert result == "ok"

    @pytest.mark.asyncio
    async def test_execute_records_failure(self) -> None:
        cb = CircuitBreaker(failure_threshold=2)

        async def fn() -> str:
            raise ValueError("fail")

        with pytest.raises(ValueError):
            await cb.execute(fn)

        with pytest.raises(ValueError):
            await cb.execute(fn)

        assert cb.state == CircuitState.OPEN

    @pytest.mark.asyncio
    async def test_rejects_when_open(self) -> None:
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout=9999)
        cb.record_failure()

        async def fn() -> str:
            return "ok"

        with pytest.raises(RuntimeError, match="Circuit breaker is OPEN"):
            await cb.execute(fn)
