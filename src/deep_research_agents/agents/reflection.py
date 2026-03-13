"""Reflection Agent — gap analysis, conflict detection, dual-threshold scoring."""

from __future__ import annotations

import json
import logging

from deep_research_agents.config import ResearchConfig
from deep_research_agents.llm import complete_json
from deep_research_agents.models import ReflectionResult, SubQuery, WorkerResult

logger = logging.getLogger(__name__)

REFLECTION_SYSTEM = """You are a research quality assessment agent. Given the original query and all worker results, you must:

1. Score GOAL SATISFACTION (0.0-1.0): How well do the findings answer the original query?
   - 1.0 = comprehensive answer to all aspects
   - 0.5 = partial answer, missing key aspects
   - 0.0 = findings don't address the query

2. Score QUALITY (0.0-1.0): How reliable and well-sourced are the findings?
   - Weight: source agreement (30%), source quality/tier (25%), recency (15%), specificity (15%), internal consistency (15%)

3. Identify GAPS: What aspects of the query remain unanswered?

4. Identify CONFLICTS: Where do sources disagree?

5. Decide: If both scores >= 0.8, set should_continue=false. Otherwise, generate targeted follow-up sub-queries.

Respond with ONLY valid JSON:
{
  "satisfaction_score": 0.0-1.0,
  "quality_score": 0.0-1.0,
  "gaps": ["gap 1", "gap 2"],
  "conflicts": ["conflict description"],
  "should_continue": true/false,
  "follow_up_queries": [
    {"query": "targeted follow-up search", "scope": "what this addresses"}
  ],
  "reasoning": "explanation of assessment"
}"""


class ReflectionAgent:
    """Evaluates research quality and decides whether to iterate."""

    def __init__(self, config: ResearchConfig) -> None:
        self.config = config
        self.model = config.models.for_role("reflection")

    async def reflect(
        self,
        original_query: str,
        worker_results: list[WorkerResult],
        current_depth: int,
    ) -> ReflectionResult:
        """Analyze worker results and decide whether to continue researching."""
        # Build a summary of all findings for the LLM
        results_summary = self._build_results_summary(worker_results)

        messages = [
            {"role": "system", "content": REFLECTION_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Original query: {original_query}\n"
                    f"Current research depth: {current_depth}/{self.config.hard_max_depth}\n\n"
                    f"Worker Results:\n{results_summary}"
                ),
            },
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
            logger.warning("Reflection returned invalid JSON, defaulting to proceed")
            return ReflectionResult(
                satisfaction_score=0.7,
                quality_score=0.7,
                should_continue=False,
                reasoning="Reflection parsing failed, proceeding to synthesis",
            )

        satisfaction = min(max(data.get("satisfaction_score", 0.5), 0.0), 1.0)
        quality = min(max(data.get("quality_score", 0.5), 0.0), 1.0)

        # Hard cap: don't continue if at max depth
        at_max_depth = current_depth >= self.config.hard_max_depth
        meets_threshold = (
            satisfaction >= self.config.satisfaction_threshold
            and quality >= self.config.quality_threshold
        )
        should_continue = (
            data.get("should_continue", False)
            and not at_max_depth
            and not meets_threshold
        )

        follow_ups: list[SubQuery] = []
        if should_continue:
            for fq in data.get("follow_up_queries", [])[:3]:
                follow_ups.append(
                    SubQuery(
                        query=fq.get("query", ""),
                        scope=fq.get("scope", ""),
                        token_budget=self.config.worker_token_budget,
                    )
                )

        return ReflectionResult(
            satisfaction_score=satisfaction,
            quality_score=quality,
            gaps=data.get("gaps", []),
            conflicts=data.get("conflicts", []),
            should_continue=should_continue,
            follow_up_queries=follow_ups,
            reasoning=data.get("reasoning", ""),
        )

    def _build_results_summary(self, results: list[WorkerResult]) -> str:
        """Build a compact summary of all worker results for reflection."""
        parts: list[str] = []
        for i, wr in enumerate(results, 1):
            parts.append(f"--- Worker {i}: {wr.sub_query} ---")
            if wr.error:
                parts.append(f"ERROR: {wr.error}")
                continue
            parts.append(f"Sources searched: {wr.sources_searched}")
            parts.append(f"Findings ({len(wr.findings)}):")
            for f in wr.findings[:5]:  # Cap to avoid token explosion
                parts.append(
                    f"  - [{f.confidence:.1f}] {f.claim} "
                    f"(tier {f.source_tier}, {f.source_url[:60]})"
                )
            if wr.gaps:
                parts.append(f"Gaps: {', '.join(wr.gaps)}")
            if wr.conflicts:
                parts.append(f"Conflicts: {', '.join(wr.conflicts)}")
            parts.append(f"Summary: {wr.summary[:500]}")
            parts.append("")
        return "\n".join(parts)
