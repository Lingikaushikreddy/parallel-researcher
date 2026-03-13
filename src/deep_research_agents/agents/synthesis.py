"""Synthesis Agent — semantic dedup, conflict resolution, report generation."""

from __future__ import annotations

import json
import logging

from deep_research_agents.config import ResearchConfig
from deep_research_agents.llm import complete
from deep_research_agents.models import (
    Finding,
    Report,
    ReportMetadata,
    ReportSection,
    WorkerResult,
)

logger = logging.getLogger(__name__)

SYNTHESIS_SYSTEM = """You are a research synthesis agent. Given worker results from multiple research threads, produce a structured research report.

Your tasks:
1. DEDUPLICATE: Merge semantically equivalent findings (same claim from different sources strengthens confidence).
2. RESOLVE CONFLICTS: Never silently drop conflicting evidence. State both views with explanation.
3. GENERATE REPORT: Structure findings into thematic sections with inline citations [N].

Respond with ONLY valid JSON:
{
  "title": "Research report title",
  "executive_summary": "2-3 sentence direct answer to the original query",
  "overall_confidence": 0.0-1.0,
  "key_findings": [
    {
      "claim": "key finding text",
      "confidence": 0.0-1.0,
      "source_urls": ["url1", "url2"]
    }
  ],
  "sections": [
    {
      "title": "Thematic section title",
      "content": "Detailed analysis with inline citations [1][2]...",
      "citation_refs": [1, 2]
    }
  ],
  "conflicts": ["Source A reports X while Source B reports Y. Explanation: ..."],
  "limitations": ["What could not be determined"],
  "follow_up_questions": ["Auto-generated from gaps"]
}"""


class SynthesisAgent:
    """Compiles worker findings into a coherent research report."""

    def __init__(self, config: ResearchConfig) -> None:
        self.config = config
        self.model = config.models.for_role("synthesis")

    async def synthesize(
        self,
        original_query: str,
        worker_results: list[WorkerResult],
        metadata: ReportMetadata | None = None,
    ) -> Report:
        """Synthesize all worker results into a final report."""
        # Collect all findings and build source index
        all_findings, source_index = self._collect_findings(worker_results)

        # Build context for the LLM
        findings_text = self._format_findings(all_findings, source_index)

        messages = [
            {"role": "system", "content": SYNTHESIS_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Original query: {original_query}\n\n"
                    f"All findings from {len(worker_results)} research workers:\n\n"
                    f"{findings_text}\n\n"
                    f"Source index:\n"
                    + "\n".join(
                        f"[{i}] {url}" for i, url in sorted(source_index.items())
                    )
                ),
            },
        ]

        raw = await complete(
            messages=messages,
            model=self.model,
            config=self.config,
            temperature=0.2,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Synthesis returned invalid JSON, building basic report")
            return self._fallback_report(original_query, all_findings, metadata)

        # Build key findings
        key_findings: list[Finding] = []
        for kf in data.get("key_findings", []):
            key_findings.append(
                Finding(
                    claim=kf.get("claim", ""),
                    confidence=kf.get("confidence", 0.5),
                    source_url=kf.get("source_urls", [""])[0] if kf.get("source_urls") else "",
                )
            )

        # Build sections
        sections: list[ReportSection] = []
        for s in data.get("sections", []):
            sections.append(
                ReportSection(
                    title=s.get("title", ""),
                    content=s.get("content", ""),
                    citations=s.get("citation_refs", []),
                )
            )

        return Report(
            title=data.get("title", original_query),
            executive_summary=data.get("executive_summary", ""),
            overall_confidence=data.get("overall_confidence", 0.5),
            key_findings=key_findings,
            methodology=metadata or ReportMetadata(),
            sections=sections,
            conflicts=data.get("conflicts", []),
            limitations=data.get("limitations", []),
            follow_up_questions=data.get("follow_up_questions", []),
        )

    def _collect_findings(
        self, results: list[WorkerResult]
    ) -> tuple[list[Finding], dict[int, str]]:
        """Collect all findings and build a source URL index."""
        all_findings: list[Finding] = []
        source_index: dict[int, str] = {}
        url_to_ref: dict[str, int] = {}
        ref_counter = 1

        for wr in results:
            for f in wr.findings:
                # Assign ref numbers to unique URLs
                if f.source_url and f.source_url not in url_to_ref:
                    url_to_ref[f.source_url] = ref_counter
                    source_index[ref_counter] = f.source_url
                    ref_counter += 1
                all_findings.append(f)

        return all_findings, source_index

    def _format_findings(
        self, findings: list[Finding], source_index: dict[int, str]
    ) -> str:
        """Format findings for the synthesis prompt."""
        url_to_ref = {url: ref for ref, url in source_index.items()}
        parts: list[str] = []
        for f in findings:
            ref = url_to_ref.get(f.source_url, "?")
            parts.append(
                f"- [{f.confidence:.1f}] {f.claim} [ref {ref}] "
                f"(tier {f.source_tier})"
            )
        return "\n".join(parts)

    def _fallback_report(
        self,
        query: str,
        findings: list[Finding],
        metadata: ReportMetadata | None,
    ) -> Report:
        """Generate a basic report when synthesis LLM fails."""
        summary = "; ".join(f.claim for f in findings[:5])
        return Report(
            title=query,
            executive_summary=summary or "Research findings could not be synthesized.",
            overall_confidence=0.4,
            key_findings=findings[:5],
            methodology=metadata or ReportMetadata(),
            sections=[
                ReportSection(
                    title="Findings",
                    content="\n".join(f"- {f.claim}" for f in findings),
                )
            ],
            limitations=["Synthesis model failed; raw findings presented."],
        )
