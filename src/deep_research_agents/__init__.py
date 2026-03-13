"""deep-research-agents: Parallel multi-agent deep research engine."""

__version__ = "0.1.0"

from deep_research_agents.config import ResearchConfig
from deep_research_agents.models import (
    AgentEvent,
    Citation,
    Finding,
    Report,
    ResearchPlan,
    WorkerResult,
)
from deep_research_agents.researcher import Researcher

__all__ = [
    "AgentEvent",
    "Citation",
    "Finding",
    "Report",
    "ResearchConfig",
    "ResearchPlan",
    "Researcher",
    "WorkerResult",
]
