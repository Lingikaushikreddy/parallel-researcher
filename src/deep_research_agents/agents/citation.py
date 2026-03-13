"""Citation Agent — verify attributions, confidence scoring, format references."""

from __future__ import annotations

import json
import logging

from deep_research_agents.config import ResearchConfig
from deep_research_agents.llm import complete_json
from deep_research_agents.models import Citation, Finding, Report

logger = logging.getLogger(__name__)

CITATION_SYSTEM = """You are a citation verification agent. Given a research report with findings and source information, you must:

1. VERIFY that each citation actually supports its claim (mark verified=true/false).
2. SCORE confidence for each claim using multi-factor scoring:
   - Source agreement (30%): Multiple independent sources corroborate
   - Source quality/tier (25%): Tier 1 (peer-reviewed) > Tier 5 (social media)
   - Recency (15%): More recent = higher weight
   - Specificity (15%): Specific, verifiable claims score higher
   - Internal consistency (15%): No contradiction with other findings
3. FORMAT references properly.
4. GENERATE 3-5 follow-up research questions based on gaps.

Respond with ONLY valid JSON:
{
  "citations": [
    {
      "ref_number": 1,
      "url": "source url",
      "title": "source title",
      "verified": true/false,
      "confidence": 0.0-1.0,
      "excerpt": "key supporting quote"
    }
  ],
  "adjusted_findings": [
    {
      "claim": "finding claim text",
      "confidence": 0.0-1.0
    }
  ],
  "overall_confidence": 0.0-1.0,
  "follow_up_questions": ["question 1", "question 2"]
}"""


class CitationAgent:
    """Verifies citations and scores confidence in the final report."""

    def __init__(self, config: ResearchConfig) -> None:
        self.config = config
        self.model = config.models.for_role("citation")

    async def verify(self, report: Report, all_findings: list[Finding]) -> Report:
        """Verify citations and update confidence scores in the report."""
        # Build citation context
        citation_context = self._build_context(report, all_findings)

        messages = [
            {"role": "system", "content": CITATION_SYSTEM},
            {"role": "user", "content": citation_context},
        ]

        raw = await complete_json(
            messages=messages,
            model=self.model,
            config=self.config,
            max_tokens=3000,
        )

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Citation agent returned invalid JSON, keeping original report")
            return report

        # Update citations
        citations: list[Citation] = []
        for c in data.get("citations", []):
            citations.append(
                Citation(
                    ref_number=c.get("ref_number", 0),
                    url=c.get("url", ""),
                    title=c.get("title", ""),
                    verified=c.get("verified", False),
                    confidence=c.get("confidence", 0.5),
                    excerpt=c.get("excerpt", ""),
                )
            )

        # Update finding confidence from adjusted_findings
        adjusted = {
            af.get("claim", ""): af.get("confidence", 0.5)
            for af in data.get("adjusted_findings", [])
        }
        for finding in report.key_findings:
            if finding.claim in adjusted:
                finding.confidence = adjusted[finding.claim]

        # Update report
        report.references = citations or report.references
        report.overall_confidence = data.get("overall_confidence", report.overall_confidence)

        follow_ups = data.get("follow_up_questions", [])
        if follow_ups:
            report.follow_up_questions = follow_ups

        return report

    def _build_context(self, report: Report, all_findings: list[Finding]) -> str:
        """Build context string for the citation verification prompt."""
        parts: list[str] = []
        parts.append(f"Report title: {report.title}")
        parts.append(f"Executive summary: {report.executive_summary}")
        parts.append("")

        parts.append("Key findings to verify:")
        for i, f in enumerate(report.key_findings, 1):
            parts.append(
                f"  {i}. [{f.confidence:.1f}] {f.claim}\n"
                f"     Source: {f.source_url}\n"
                f"     Tier: {f.source_tier}, Excerpt: {f.excerpt[:200]}"
            )
        parts.append("")

        # All unique sources
        seen_urls: set[str] = set()
        parts.append("All source URLs:")
        for f in all_findings:
            if f.source_url and f.source_url not in seen_urls:
                seen_urls.add(f.source_url)
                parts.append(f"  - {f.source_title}: {f.source_url}")

        parts.append("")
        parts.append("Sections:")
        for s in report.sections:
            parts.append(f"  ### {s.title}")
            parts.append(f"  {s.content[:500]}")

        return "\n".join(parts)
