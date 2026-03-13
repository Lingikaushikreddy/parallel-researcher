"""Public Researcher API — the user-facing interface."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from deep_research_agents.config import ResearchConfig
from deep_research_agents.models import AgentEvent, Report
from deep_research_agents.orchestrator import Orchestrator


class Researcher:
    """High-level async research interface.

    Usage:
        researcher = Researcher(model="openai/gpt-4o")
        report = await researcher.research("Your complex question here")
        print(report.executive_summary)

        # Or with streaming:
        async for event in researcher.research_stream("Your question"):
            print(event.type, event.message)
    """

    def __init__(
        self,
        model: str | None = None,
        search_backend: str = "tavily",
        max_depth: int = 2,
        max_breadth: int = 6,
        concurrency_limit: int = 5,
        config: ResearchConfig | None = None,
        **kwargs: Any,
    ) -> None:
        if config:
            self.config = config
        else:
            self.config = ResearchConfig(
                search_backend=search_backend,
                max_depth=max_depth,
                max_breadth=max_breadth,
                concurrency_limit=concurrency_limit,
            )
            if model:
                self.config.models.strong = model

        self.orchestrator = Orchestrator(self.config)

    async def research(
        self,
        query: str,
        approve_plan: bool = False,
        plan_callback: Any | None = None,
    ) -> Report:
        """Run a full research pipeline and return the final report.

        Args:
            query: The research question.
            approve_plan: If True, pauses for plan approval via plan_callback.
            plan_callback: Async callable that receives a ResearchPlan and returns
                          an approved (possibly modified) plan, or None to use as-is.
        """
        return await self.orchestrator.run(
            query=query,
            approve_plan=approve_plan,
            plan_callback=plan_callback,
        )

    async def research_stream(
        self,
        query: str,
        approve_plan: bool = False,
        plan_callback: Any | None = None,
    ) -> AsyncIterator[AgentEvent]:
        """Run research with streaming events.

        Yields AgentEvent objects as the pipeline progresses.
        """
        async for event in self.orchestrator.run_stream(
            query=query,
            approve_plan=approve_plan,
            plan_callback=plan_callback,
        ):
            yield event
