"""Tests for LLM wrapper."""

from deep_research_agents.llm import estimate_cost, get_usage, reset_usage


class TestUsageTracking:
    def test_reset_usage(self) -> None:
        reset_usage()
        usage = get_usage()
        assert usage["total_tokens"] == 0
        assert usage["total_cost_usd"] == 0.0


class TestEstimateCost:
    def test_fallback_pricing(self) -> None:
        # Unknown model should use fallback pricing
        cost = estimate_cost("unknown/model", 1000, 500)
        assert cost > 0
        assert cost == (1000 + 500) * 0.00001

    def test_zero_tokens(self) -> None:
        cost = estimate_cost("unknown/model", 0, 0)
        assert cost == 0.0
