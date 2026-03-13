"""Orchestrator — main pipeline: planner → HITL → fan-out → reflection → synthesis → citation."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from deep_research_agents.agents.citation import CitationAgent
from deep_research_agents.agents.planner import PlannerAgent
from deep_research_agents.agents.reflection import ReflectionAgent
from deep_research_agents.agents.research_worker import ResearchWorkerAgent
from deep_research_agents.agents.synthesis import SynthesisAgent
from deep_research_agents.config import ResearchConfig
from deep_research_agents.llm import get_usage, reset_usage
from deep_research_agents.models import (
    AgentEvent,
    EventType,
    Finding,
    Report,
    ReportMetadata,
    WorkerResult,
)
from deep_research_agents.tools.search import create_search_backend

logger = logging.getLogger(__name__)


class Orchestrator:
    """Orchestrates the full research pipeline."""

    def __init__(self, config: ResearchConfig) -> None:
        self.config = config

        # Build search backend
        api_keys: dict[str, Any] = {
            "tavily_api_key": config.tavily_api_key,
            "brave_api_key": config.brave_api_key,
            "serper_api_key": config.serper_api_key,
        }
        self.search_backend = create_search_backend(config.search_backend, api_keys)

        # Initialize agents
        self.planner = PlannerAgent(config)
        self.worker = ResearchWorkerAgent(config, self.search_backend)
        self.reflection = ReflectionAgent(config)
        self.synthesis = SynthesisAgent(config)
        self.citation = CitationAgent(config)

    async def run(
        self,
        query: str,
        approve_plan: bool = False,
        plan_callback: Any | None = None,
    ) -> Report:
        """Execute the full research pipeline and return a report."""
        events: list[AgentEvent] = []
        async for event in self.run_stream(query, approve_plan, plan_callback):
            events.append(event)
            if event.type == EventType.REPORT:
                return Report.model_validate(event.data["report"])

        # Should not reach here, but safety fallback
        raise RuntimeError("Pipeline completed without producing a report")

    async def run_stream(
        self,
        query: str,
        approve_plan: bool = False,
        plan_callback: Any | None = None,
    ) -> AsyncIterator[AgentEvent]:
        """Execute the pipeline, yielding streaming events."""
        start_time = time.time()
        reset_usage()

        # --- Stage 1: Planning ---
        yield AgentEvent(
            type=EventType.PROGRESS, agent="planner", message="Decomposing query..."
        )

        plan = await self.planner.plan(query)
        yield self.planner.plan_event(plan)

        # HITL gate
        if approve_plan and plan_callback:
            approved_plan = await plan_callback(plan)
            if approved_plan:
                plan = approved_plan
            yield AgentEvent(
                type=EventType.PLAN_APPROVED,
                agent="planner",
                message="Plan approved",
            )

        # Cost estimate event
        yield AgentEvent(
            type=EventType.COST,
            agent="orchestrator",
            message=f"Estimated cost: ${plan.estimated_cost_usd:.4f}",
            data={"estimated_cost": plan.estimated_cost_usd},
        )

        # --- Stage 2: Research (fan-out) ---
        all_worker_results: list[WorkerResult] = []
        all_findings: list[Finding] = []
        current_depth = 0
        current_queries = plan.sub_queries

        while current_depth < plan.depth:
            current_depth += 1
            yield AgentEvent(
                type=EventType.PROGRESS,
                agent="orchestrator",
                message=f"Research round {current_depth}/{plan.depth} — "
                f"{len(current_queries)} queries",
            )

            # Fan-out with semaphore
            sem = asyncio.Semaphore(self.config.concurrency_limit)

            async def _research_with_sem(sq: Any) -> WorkerResult:
                async with sem:
                    return await self.worker.research(sq)

            tasks = [_research_with_sem(sq) for sq in current_queries]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            round_results: list[WorkerResult] = []
            for r in results:
                if isinstance(r, Exception):
                    logger.error("Worker failed: %s", r)
                    round_results.append(
                        WorkerResult(
                            sub_query="failed",
                            error=str(r),
                        )
                    )
                else:
                    round_results.append(r)

            all_worker_results.extend(round_results)
            for wr in round_results:
                all_findings.extend(wr.findings)
                if wr.findings:
                    yield AgentEvent(
                        type=EventType.FINDING,
                        agent="researcher",
                        message=f"Found {len(wr.findings)} findings for: {wr.sub_query[:80]}",
                        data={
                            "sub_query": wr.sub_query,
                            "finding_count": len(wr.findings),
                        },
                    )

            # --- Stage 3: Reflection ---
            if current_depth < self.config.hard_max_depth:
                yield AgentEvent(
                    type=EventType.PROGRESS,
                    agent="reflection",
                    message="Evaluating research quality...",
                )

                reflection = await self.reflection.reflect(
                    query, all_worker_results, current_depth
                )

                yield AgentEvent(
                    type=EventType.REFLECTION,
                    agent="reflection",
                    message=(
                        f"Satisfaction: {reflection.satisfaction_score:.1%}, "
                        f"Quality: {reflection.quality_score:.1%}"
                    ),
                    data={
                        "satisfaction": reflection.satisfaction_score,
                        "quality": reflection.quality_score,
                        "gaps": reflection.gaps,
                        "should_continue": reflection.should_continue,
                    },
                )

                if reflection.should_continue and reflection.follow_up_queries:
                    current_queries = reflection.follow_up_queries
                    continue
                else:
                    break
            else:
                break

        # --- Stage 4: Synthesis ---
        yield AgentEvent(
            type=EventType.PROGRESS, agent="synthesis", message="Synthesizing report..."
        )

        usage = get_usage()
        elapsed = time.time() - start_time
        metadata = ReportMetadata(
            sources_searched=sum(wr.sources_searched for wr in all_worker_results),
            search_backends=[self.config.search_backend],
            planner_model=self.config.models.for_role("planner"),
            researcher_model=self.config.models.for_role("researcher"),
            research_depth=current_depth,
            total_time_seconds=elapsed,
            total_cost_usd=usage["total_cost_usd"],
            total_tokens=usage["total_tokens"],
        )

        report = await self.synthesis.synthesize(query, all_worker_results, metadata)

        for section in report.sections:
            yield AgentEvent(
                type=EventType.SECTION,
                agent="synthesis",
                message=section.title,
                data={"title": section.title, "content": section.content[:200]},
            )

        # --- Stage 5: Citation verification ---
        yield AgentEvent(
            type=EventType.PROGRESS, agent="citation", message="Verifying citations..."
        )

        report = await self.citation.verify(report, all_findings)

        # Update final timing
        report.methodology.total_time_seconds = time.time() - start_time
        final_usage = get_usage()
        report.methodology.total_cost_usd = final_usage["total_cost_usd"]
        report.methodology.total_tokens = final_usage["total_tokens"]

        yield AgentEvent(
            type=EventType.REPORT,
            agent="orchestrator",
            message="Research complete",
            data={"report": report.model_dump()},
        )
