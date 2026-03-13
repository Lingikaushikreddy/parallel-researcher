"""Research Worker Agent — Search → Read → Extract → Summarize pipeline."""

from __future__ import annotations

import json
import logging

from deep_research_agents.config import ResearchConfig
from deep_research_agents.llm import complete_json
from deep_research_agents.models import Finding, SubQuery, WorkerResult
from deep_research_agents.tools.extract import extract_from_url
from deep_research_agents.tools.search import SearchBackend

logger = logging.getLogger(__name__)

EXTRACT_SYSTEM = """You are a research extraction agent. Given a sub-query and source content, extract factual claims with citations.

Respond with ONLY valid JSON:
{
  "findings": [
    {
      "claim": "specific factual claim",
      "confidence": 0.0-1.0,
      "excerpt": "direct quote from source supporting this claim",
      "source_tier": 1-5
    }
  ],
  "summary": "300-500 word structured summary of findings",
  "gaps": ["things that could not be determined from this source"],
  "conflicts": ["any contradictory information found"]
}

Source tier guide:
1 = peer-reviewed / government data
2 = established news / reputable organizations
3 = industry publications / well-known blogs
4 = forums / personal blogs
5 = social media / unverified"""


class ResearchWorkerAgent:
    """Executes the Search → Read → Extract → Summarize pipeline for a sub-query."""

    def __init__(self, config: ResearchConfig, search_backend: SearchBackend) -> None:
        self.config = config
        self.model = config.models.for_role("researcher")
        self.search = search_backend

    async def research(self, sub_query: SubQuery) -> WorkerResult:
        """Run the full research pipeline for a single sub-query."""
        logger.info("Researching: %s", sub_query.query)

        # 1. Search
        results = await self.search.search(sub_query.query, max_results=5)
        if not results:
            return WorkerResult(
                sub_query=sub_query.query,
                sub_query_id=sub_query.id,
                error="No search results found",
                gaps=[f"No results for: {sub_query.query}"],
            )

        # 2. Extract content from top results
        source_texts: list[dict[str, str]] = []
        for r in results[:5]:
            content = r.raw_content
            if not content:
                content = await extract_from_url(r.url)
            if content:
                # Truncate to keep within token budget
                source_texts.append({
                    "url": r.url,
                    "title": r.title,
                    "content": content[:3000],
                })

        if not source_texts:
            return WorkerResult(
                sub_query=sub_query.query,
                sub_query_id=sub_query.id,
                sources_searched=len(results),
                error="Could not extract content from any results",
                gaps=[f"Content extraction failed for: {sub_query.query}"],
            )

        # 3. LLM extraction — extract claims and summarize
        sources_block = "\n\n---\n\n".join(
            f"Source: {s['title']}\nURL: {s['url']}\nContent:\n{s['content']}"
            for s in source_texts
        )

        messages = [
            {"role": "system", "content": EXTRACT_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Sub-query: {sub_query.query}\n"
                    f"Scope: {sub_query.scope}\n\n"
                    f"Sources:\n{sources_block}"
                ),
            },
        ]

        raw = await complete_json(
            messages=messages,
            model=self.model,
            config=self.config,
            max_tokens=sub_query.token_budget,
        )

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Worker returned invalid JSON for: %s", sub_query.query)
            return WorkerResult(
                sub_query=sub_query.query,
                sub_query_id=sub_query.id,
                sources_searched=len(results),
                summary=raw[:2000],
                error="Invalid JSON from extraction model",
            )

        # Build findings with source attribution
        findings: list[Finding] = []
        for i, f in enumerate(data.get("findings", [])):
            source = source_texts[min(i, len(source_texts) - 1)] if source_texts else {}
            findings.append(
                Finding(
                    claim=f.get("claim", ""),
                    source_url=source.get("url", ""),
                    source_title=source.get("title", ""),
                    source_tier=f.get("source_tier", 3),
                    confidence=f.get("confidence", 0.5),
                    excerpt=f.get("excerpt", ""),
                    sub_query_id=sub_query.id,
                )
            )

        return WorkerResult(
            sub_query=sub_query.query,
            sub_query_id=sub_query.id,
            findings=findings,
            summary=data.get("summary", ""),
            gaps=data.get("gaps", []),
            conflicts=data.get("conflicts", []),
            sources_searched=len(results),
        )
