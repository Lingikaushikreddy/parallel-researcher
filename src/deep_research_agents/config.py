"""Configuration for the research engine."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class ModelConfig:
    """Model assignments per agent role."""

    strong: str = "openai/gpt-4o"
    cheap: str = "openai/gpt-4o-mini"

    # Per-role overrides (fall back to strong/cheap)
    planner: str = ""
    researcher: str = ""
    reflection: str = ""
    synthesis: str = ""
    citation: str = ""

    _VALID_ROLES = frozenset({"planner", "researcher", "reflection", "synthesis", "citation"})

    def for_role(self, role: str) -> str:
        if role not in self._VALID_ROLES:
            return self.strong
        override = getattr(self, role, "")
        if override:
            return override
        if role == "researcher":
            return self.cheap
        return self.strong


@dataclass
class ResearchConfig:
    """Top-level configuration for the research engine."""

    # API keys (read from env if not set)
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    google_api_key: str = ""
    tavily_api_key: str = ""
    brave_api_key: str = ""
    serper_api_key: str = ""

    # Model config
    models: ModelConfig = field(default_factory=ModelConfig)

    # Search
    search_backend: str = "tavily"

    # Research parameters
    max_depth: int = 2
    default_breadth: int = 4
    max_breadth: int = 6
    concurrency_limit: int = 5
    worker_token_budget: int = 4000

    # Reflection thresholds
    satisfaction_threshold: float = 0.8
    quality_threshold: float = 0.8
    hard_max_depth: int = 3

    # Output
    output_format: str = "markdown"

    # Cost tracking
    track_costs: bool = True

    def __post_init__(self) -> None:
        """Load API keys from environment variables if not set."""
        env_map = {
            "openai_api_key": "OPENAI_API_KEY",
            "anthropic_api_key": "ANTHROPIC_API_KEY",
            "google_api_key": "GOOGLE_API_KEY",
            "tavily_api_key": "TAVILY_API_KEY",
            "brave_api_key": "BRAVE_API_KEY",
            "serper_api_key": "SERPER_API_KEY",
        }
        for attr, env_var in env_map.items():
            if not getattr(self, attr):
                setattr(self, attr, os.environ.get(env_var, ""))

    @classmethod
    def from_model_string(cls, model: str | None = None, **kwargs: object) -> ResearchConfig:
        """Create config, optionally overriding the strong model."""
        cfg = cls(**kwargs)  # type: ignore[arg-type]
        if model:
            cfg.models.strong = model
        return cfg
