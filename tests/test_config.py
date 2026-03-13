"""Tests for configuration."""

import os

from deep_research_agents.config import ModelConfig, ResearchConfig


class TestModelConfig:
    def test_defaults(self) -> None:
        mc = ModelConfig()
        assert mc.strong == "openai/gpt-4o"
        assert mc.cheap == "openai/gpt-4o-mini"

    def test_for_role_strong(self) -> None:
        mc = ModelConfig()
        assert mc.for_role("planner") == "openai/gpt-4o"
        assert mc.for_role("synthesis") == "openai/gpt-4o"
        assert mc.for_role("reflection") == "openai/gpt-4o"
        assert mc.for_role("citation") == "openai/gpt-4o"

    def test_for_role_cheap(self) -> None:
        mc = ModelConfig()
        assert mc.for_role("researcher") == "openai/gpt-4o-mini"

    def test_for_role_override(self) -> None:
        mc = ModelConfig(planner="anthropic/claude-sonnet-4")
        assert mc.for_role("planner") == "anthropic/claude-sonnet-4"
        assert mc.for_role("synthesis") == "openai/gpt-4o"  # Not overridden


class TestResearchConfig:
    def test_defaults(self) -> None:
        cfg = ResearchConfig()
        assert cfg.max_depth == 2
        assert cfg.default_breadth == 4
        assert cfg.concurrency_limit == 5
        assert cfg.satisfaction_threshold == 0.8
        assert cfg.quality_threshold == 0.8
        assert cfg.hard_max_depth == 3
        assert cfg.search_backend == "tavily"

    def test_env_loading(self, monkeypatch: object) -> None:
        os.environ["TAVILY_API_KEY"] = "test-key-123"
        cfg = ResearchConfig()
        assert cfg.tavily_api_key == "test-key-123"
        os.environ.pop("TAVILY_API_KEY", None)

    def test_from_model_string(self) -> None:
        cfg = ResearchConfig.from_model_string("anthropic/claude-sonnet-4")
        assert cfg.models.strong == "anthropic/claude-sonnet-4"

    def test_from_model_string_none(self) -> None:
        cfg = ResearchConfig.from_model_string(None)
        assert cfg.models.strong == "openai/gpt-4o"
