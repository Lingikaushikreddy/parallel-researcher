"""3-layer resilience: Retry → Fallback → Circuit Breaker."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


# --- Layer 1: Retry with exponential backoff + jitter ---


@dataclass
class RetryPolicy:
    """Retry policy with exponential backoff and jitter."""

    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 30.0
    jitter: float = 0.5

    async def execute(
        self,
        fn: Callable[..., Awaitable[T]],
        *args: object,
        **kwargs: object,
    ) -> T:
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                return await fn(*args, **kwargs)
            except Exception as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    delay = min(
                        self.base_delay * (2**attempt),
                        self.max_delay,
                    )
                    delay += random.uniform(0, self.jitter)
                    logger.warning(
                        "Retry %d/%d after %.1fs: %s",
                        attempt + 1,
                        self.max_retries,
                        delay,
                        str(e)[:200],
                    )
                    await asyncio.sleep(delay)
        raise RuntimeError(f"Failed after {self.max_retries} retries: {last_error}")


# --- Layer 2: Fallback chain ---


@dataclass
class FallbackChain:
    """Try a chain of providers in order, falling back on failure."""

    providers: list[str] = field(default_factory=list)

    async def execute(
        self,
        fn: Callable[[str], Awaitable[T]],
    ) -> T:
        """Execute fn with each provider until one succeeds.

        Args:
            fn: Async function that takes a provider name and returns a result.
        """
        last_error: Exception | None = None
        for provider in self.providers:
            try:
                return await fn(provider)
            except Exception as e:
                last_error = e
                logger.warning(
                    "Provider '%s' failed: %s. Trying next...",
                    provider,
                    str(e)[:200],
                )
        raise RuntimeError(
            f"All {len(self.providers)} providers failed. Last error: {last_error}"
        )


# --- Layer 3: Circuit Breaker ---


class CircuitState:
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject calls
    HALF_OPEN = "half_open"  # Testing recovery


@dataclass
class CircuitBreaker:
    """Circuit breaker pattern for protecting external services.

    - CLOSED: Normal operation. Track failures.
    - OPEN: Provider fails 5+ times in 60s → reject calls immediately.
    - HALF_OPEN: After 30s cooldown, allow one test call.
    """

    failure_threshold: int = 5
    failure_window: float = 60.0
    recovery_timeout: float = 30.0

    _state: str = field(default=CircuitState.CLOSED, init=False)
    _failures: list[float] = field(default_factory=list, init=False)
    _last_failure_time: float = field(default=0.0, init=False)
    _last_success_time: float = field(default=0.0, init=False)

    @property
    def state(self) -> str:
        if self._state == CircuitState.OPEN:
            if time.time() - self._last_failure_time >= self.recovery_timeout:
                self._state = CircuitState.HALF_OPEN
        return self._state

    def record_success(self) -> None:
        self._last_success_time = time.time()
        self._failures.clear()
        self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        now = time.time()
        self._last_failure_time = now
        # Prune old failures outside the window
        self._failures = [
            t for t in self._failures if now - t < self.failure_window
        ]
        self._failures.append(now)

        if len(self._failures) >= self.failure_threshold:
            self._state = CircuitState.OPEN
            logger.warning(
                "Circuit breaker OPEN: %d failures in %.0fs",
                len(self._failures),
                self.failure_window,
            )

    def is_available(self) -> bool:
        state = self.state
        if state == CircuitState.CLOSED:
            return True
        if state == CircuitState.HALF_OPEN:
            return True  # Allow test request
        return False

    async def execute(
        self,
        fn: Callable[..., Awaitable[T]],
        *args: object,
        **kwargs: object,
    ) -> T:
        if not self.is_available():
            raise RuntimeError(
                f"Circuit breaker is OPEN. "
                f"Recovery in {self.recovery_timeout - (time.time() - self._last_failure_time):.0f}s"
            )
        try:
            result = await fn(*args, **kwargs)
            self.record_success()
            return result
        except Exception:
            self.record_failure()
            raise


# --- Composite resilient executor ---


@dataclass
class ResilientExecutor:
    """Combines retry + circuit breaker for a single provider."""

    retry: RetryPolicy = field(default_factory=RetryPolicy)
    circuit_breaker: CircuitBreaker = field(default_factory=CircuitBreaker)

    async def execute(
        self,
        fn: Callable[..., Awaitable[T]],
        *args: object,
        **kwargs: object,
    ) -> T:
        return await self.circuit_breaker.execute(
            self.retry.execute, fn, *args, **kwargs
        )


# --- Provider-level circuit breaker registry ---


_breakers: dict[str, CircuitBreaker] = {}


def get_circuit_breaker(provider: str) -> CircuitBreaker:
    """Get or create a circuit breaker for a named provider."""
    if provider not in _breakers:
        _breakers[provider] = CircuitBreaker()
    return _breakers[provider]


def reset_all_breakers() -> None:
    """Reset all circuit breakers (for testing)."""
    _breakers.clear()
