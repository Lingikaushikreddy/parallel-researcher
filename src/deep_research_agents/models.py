"""Core data models for the research pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SearchStrategy(str, Enum):
    WEB = "web"
    ACADEMIC = "academic"
    NEWS = "news"
    LOCAL = "local"


class ComplexityLevel(str, Enum):
    SIMPLE = "simple"
    COMPARISON = "comparison"
    DEEP = "deep"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @classmethod
    def from_score(cls, score: float) -> ConfidenceLevel:
        if score >= 0.8:
            return cls.HIGH
        if score >= 0.5:
            return cls.MEDIUM
        return cls.LOW


class EventType(str, Enum):
    PLAN = "plan"
    PLAN_APPROVED = "plan_approved"
    SEARCH = "search"
    FINDING = "finding"
    REFLECTION = "reflection"
    SECTION = "section"
    REPORT = "report"
    PROGRESS = "progress"
    ERROR = "error"
    COST = "cost"


# --- Sub-query & Planning ---


class SubQuery(BaseModel):
    """A decomposed sub-query from the planner."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    query: str
    scope: str = ""
    search_strategy: SearchStrategy = SearchStrategy.WEB
    token_budget: int = 4000
    priority: int = 1


class ResearchPlan(BaseModel):
    """Output of the Planner Agent."""

    original_query: str
    complexity: ComplexityLevel = ComplexityLevel.DEEP
    sub_queries: list[SubQuery] = Field(default_factory=list)
    breadth: int = 4
    depth: int = 2
    estimated_cost_usd: float = 0.0
    estimated_time_seconds: int = 60
    reasoning: str = ""


# --- Findings & Citations ---


class Finding(BaseModel):
    """A single research finding extracted by a worker."""

    claim: str
    source_url: str = ""
    source_title: str = ""
    source_tier: int = Field(default=3, ge=1, le=5)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    excerpt: str = ""
    sub_query_id: str = ""
    published_date: str = ""

    @property
    def confidence_level(self) -> ConfidenceLevel:
        return ConfidenceLevel.from_score(self.confidence)


class WorkerResult(BaseModel):
    """Structured output from a single research worker."""

    sub_query: str
    sub_query_id: str = ""
    findings: list[Finding] = Field(default_factory=list)
    summary: str = ""
    gaps: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    sources_searched: int = 0
    error: str | None = None


class Citation(BaseModel):
    """A verified citation reference."""

    ref_number: int
    url: str
    title: str = ""
    author: str = ""
    published_date: str = ""
    accessed_date: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    excerpt: str = ""
    verified: bool = False
    confidence: float = 0.5


# --- Reflection ---


class ReflectionResult(BaseModel):
    """Output of the Reflection Agent."""

    satisfaction_score: float = Field(default=0.0, ge=0.0, le=1.0)
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)
    gaps: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    should_continue: bool = False
    follow_up_queries: list[SubQuery] = Field(default_factory=list)
    reasoning: str = ""

    @property
    def meets_threshold(self) -> bool:
        return self.satisfaction_score >= 0.8 and self.quality_score >= 0.8


# --- Report ---


class ReportSection(BaseModel):
    """A section of the final report."""

    title: str
    content: str
    citations: list[int] = Field(default_factory=list)


class ReportMetadata(BaseModel):
    """Metadata about the research process."""

    sources_searched: int = 0
    search_backends: list[str] = Field(default_factory=list)
    planner_model: str = ""
    researcher_model: str = ""
    research_depth: int = 1
    total_time_seconds: float = 0.0
    total_cost_usd: float = 0.0
    total_tokens: int = 0


class Report(BaseModel):
    """The final research report."""

    title: str
    executive_summary: str = ""
    overall_confidence: float = 0.0
    key_findings: list[Finding] = Field(default_factory=list)
    methodology: ReportMetadata = Field(default_factory=ReportMetadata)
    sections: list[ReportSection] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    references: list[Citation] = Field(default_factory=list)

    @property
    def confidence_level(self) -> ConfidenceLevel:
        return ConfidenceLevel.from_score(self.overall_confidence)

    def to_markdown(self) -> str:
        """Render the report as a progressive-disclosure markdown document."""
        lines: list[str] = []
        lines.append(f"# {self.title}\n")

        # Executive Summary
        lines.append("## Executive Summary\n")
        lines.append(self.executive_summary)
        conf = self.confidence_level.value.capitalize()
        lines.append(
            f"\n**Overall Confidence:** {conf} — based on "
            f"{len(self.references)} sources\n"
        )

        # Key Findings
        if self.key_findings:
            lines.append("### Key Findings\n")
            for i, f in enumerate(self.key_findings, 1):
                cl = f.confidence_level.value.capitalize()
                lines.append(f"{i}. {f.claim} — Confidence: {cl}")
            lines.append("")

        # Methodology
        m = self.methodology
        lines.append("## Methodology\n")
        lines.append(f"- Sources searched: {m.sources_searched}")
        lines.append(f"- Models used: {m.planner_model} + {m.researcher_model}")
        lines.append(
            f"- Research depth: {m.research_depth} rounds | "
            f"Time: {m.total_time_seconds:.1f}s | Cost: ${m.total_cost_usd:.4f}\n"
        )

        # Detailed Analysis
        if self.sections:
            lines.append("## Detailed Analysis\n")
            for section in self.sections:
                lines.append(f"### {section.title}\n")
                lines.append(section.content + "\n")

        # Conflicting Evidence
        if self.conflicts:
            lines.append("## Conflicting Evidence\n")
            for c in self.conflicts:
                lines.append(f"- {c}")
            lines.append("")

        # Limitations
        if self.limitations:
            lines.append("## Limitations\n")
            for lim in self.limitations:
                lines.append(f"- {lim}")
            lines.append("")

        # Follow-up Questions
        if self.follow_up_questions:
            lines.append("## Suggested Follow-up Questions\n")
            for i, q in enumerate(self.follow_up_questions, 1):
                lines.append(f"{i}. {q}")
            lines.append("")

        # References
        if self.references:
            lines.append("## References\n")
            for ref in self.references:
                parts = [f"[{ref.ref_number}]"]
                if ref.author:
                    parts.append(f"{ref.author}.")
                if ref.title:
                    parts.append(f'"{ref.title}."')
                if ref.published_date:
                    parts.append(f"Published: {ref.published_date}.")
                parts.append(f"Accessed: {ref.accessed_date}.")
                lines.append(" ".join(parts))
                if ref.url:
                    lines.append(f"    URL: {ref.url}")
                if ref.excerpt:
                    lines.append(f'    Excerpt: "{ref.excerpt}"')
            lines.append("")

        return "\n".join(lines)


# --- Streaming Events ---


class AgentEvent(BaseModel):
    """A streaming event emitted during the research pipeline."""

    type: EventType
    agent: str = ""
    message: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.now)
