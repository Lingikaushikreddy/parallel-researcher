"""Planner Agent — query decomposition, complexity scoring, breadth/depth policy."""

from __future__ import annotations

import json
import logging

from deep_research_agents.config import ResearchConfig
from deep_research_agents.llm import complete_json, estimate_cost
from deep_research_agents.models import (
    AgentEvent,
    ComplexityLevel,
    EventType,
    ResearchPlan,
    SubQuery,
)

logger = logging.getLogger(__name__)

PLANNER_SYSTEM = """You are a research planning agent. Given a user query, you must:

1. Assess the query complexity: "simple" (single fact), "comparison" (2+ items), or "deep" (multi-faceted research).
2. Decompose the query into independent, non-overlapping sub-queries. Each sub-query should be answerable via web search.
3. Assign a search strategy per sub-query: "web", "academic", "news", or "local".
4. Set breadth (number of sub-queries): simple → 2-3, comparison → 3-4, deep → 4-6.

Respond with ONLY valid JSON matching this schema:
{
  "complexity": "simple"|"comparison"|"deep",
  "sub_queries": [
    {
      "query": "specific search query text",
      "scope": "what this sub-query covers",
      "search_strategy": "web"|"academic"|"news"|"local",
      "priority": 1
    }
  ],
  "breadth": <int>,
  "depth": <int 1-3>,
  "reasoning": "brief explanation of decomposition strategy",
  "estimated_time_seconds": <int>
}"""


class PlannerAgent:
    """Decomposes a user query into a structured research plan."""

    def __init__(self, config: ResearchConfig) -> None:
        self.config = config
        self.model = config.models.for_role("planner")

    async def plan(self, query: str) -> ResearchPlan:
        """Generate a research plan for the given query."""
        messages = [
            {"role": "system", "content": PLANNER_SYSTEM},
            {"role": "user", "content": f"Research query: {query}"},
        ]

        raw = await complete_json(
            messages=messages,
            model=self.model,
            config=self.config,
            max_tokens=2048,
        )

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Planner returned invalid JSON, using default plan")
            return self._default_plan(query)

        sub_queries = [
            SubQuery(
                query=sq.get("query", ""),
                scope=sq.get("scope", ""),
                search_strategy=sq.get("search_strategy", "web"),
                priority=sq.get("priority", 1),
                token_budget=self.config.worker_token_budget,
            )
            for sq in data.get("sub_queries", [])
        ]

        if not sub_queries:
            return self._default_plan(query)

        complexity = data.get("complexity", "deep")
        depth = min(data.get("depth", self.config.max_depth), self.config.hard_max_depth)
        breadth = len(sub_queries)

        # Estimate cost
        est_cost = self._estimate_total_cost(breadth, depth)

        return ResearchPlan(
            original_query=query,
            complexity=ComplexityLevel(complexity),
            sub_queries=sub_queries,
            breadth=breadth,
            depth=depth,
            estimated_cost_usd=est_cost,
            estimated_time_seconds=data.get("estimated_time_seconds", 60),
            reasoning=data.get("reasoning", ""),
        )

    def _default_plan(self, query: str) -> ResearchPlan:
        """Fallback plan if LLM fails."""
        return ResearchPlan(
            original_query=query,
            complexity=ComplexityLevel.DEEP,
            sub_queries=[
                SubQuery(query=query, scope="general overview"),
                SubQuery(query=f"{query} latest developments 2024-2025", scope="recent"),
                SubQuery(query=f"{query} expert analysis", scope="expert views"),
            ],
            breadth=3,
            depth=self.config.max_depth,
            reasoning="Default fallback plan",
        )

    def _estimate_total_cost(self, breadth: int, depth: int) -> float:
        """Rough cost estimate for the full pipeline."""
        # Planner: ~1K input, ~500 output
        planner_cost = estimate_cost(self.model, 1000, 500)
        # Workers: breadth * depth * (2K input, 1K output each)
        worker_model = self.config.models.for_role("researcher")
        worker_cost = breadth * depth * estimate_cost(worker_model, 2000, 1000)
        # Reflection: depth * (3K input, 500 output)
        reflection_cost = depth * estimate_cost(self.model, 3000, 500)
        # Synthesis: 4K input, 2K output
        synthesis_cost = estimate_cost(self.model, 4000, 2000)
        # Citation: 3K input, 1K output
        citation_cost = estimate_cost(self.model, 3000, 1000)

        return planner_cost + worker_cost + reflection_cost + synthesis_cost + citation_cost

    def plan_event(self, plan: ResearchPlan) -> AgentEvent:
        """Create a streaming event for the plan."""
        return AgentEvent(
            type=EventType.PLAN,
            agent="planner",
            message=f"Decomposed into {plan.breadth} sub-queries (depth={plan.depth})",
            data={
                "complexity": plan.complexity.value,
                "sub_queries": [sq.query for sq in plan.sub_queries],
                "estimated_cost": plan.estimated_cost_usd,
                "estimated_time": plan.estimated_time_seconds,
            },
        )
