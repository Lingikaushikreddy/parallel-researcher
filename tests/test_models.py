"""Tests for data models."""

from deep_research_agents.models import (
    AgentEvent,
    Citation,
    ConfidenceLevel,
    EventType,
    Finding,
    ReflectionResult,
    Report,
    ReportMetadata,
    ReportSection,
    ResearchPlan,
    SubQuery,
    WorkerResult,
)


class TestConfidenceLevel:
    def test_high(self) -> None:
        assert ConfidenceLevel.from_score(0.9) == ConfidenceLevel.HIGH
        assert ConfidenceLevel.from_score(0.8) == ConfidenceLevel.HIGH

    def test_medium(self) -> None:
        assert ConfidenceLevel.from_score(0.7) == ConfidenceLevel.MEDIUM
        assert ConfidenceLevel.from_score(0.5) == ConfidenceLevel.MEDIUM

    def test_low(self) -> None:
        assert ConfidenceLevel.from_score(0.3) == ConfidenceLevel.LOW
        assert ConfidenceLevel.from_score(0.0) == ConfidenceLevel.LOW


class TestSubQuery:
    def test_defaults(self) -> None:
        sq = SubQuery(query="test query")
        assert sq.query == "test query"
        assert sq.search_strategy.value == "web"
        assert sq.token_budget == 4000
        assert len(sq.id) == 8

    def test_custom(self) -> None:
        sq = SubQuery(query="test", scope="narrow", search_strategy="academic")
        assert sq.scope == "narrow"
        assert sq.search_strategy.value == "academic"


class TestFinding:
    def test_confidence_level(self) -> None:
        f = Finding(claim="test", confidence=0.85)
        assert f.confidence_level == ConfidenceLevel.HIGH

    def test_defaults(self) -> None:
        f = Finding(claim="test claim")
        assert f.source_tier == 3
        assert f.confidence == 0.5


class TestWorkerResult:
    def test_with_error(self) -> None:
        wr = WorkerResult(sub_query="test", error="failed")
        assert wr.error == "failed"
        assert wr.findings == []

    def test_with_findings(self) -> None:
        wr = WorkerResult(
            sub_query="test",
            findings=[Finding(claim="claim 1")],
            sources_searched=5,
        )
        assert len(wr.findings) == 1
        assert wr.sources_searched == 5


class TestCitation:
    def test_defaults(self) -> None:
        c = Citation(ref_number=1, url="https://example.com")
        assert c.verified is False
        assert c.confidence == 0.5
        assert c.accessed_date  # Should have today's date


class TestReflectionResult:
    def test_meets_threshold(self) -> None:
        r = ReflectionResult(satisfaction_score=0.85, quality_score=0.82)
        assert r.meets_threshold is True

    def test_below_threshold(self) -> None:
        r = ReflectionResult(satisfaction_score=0.7, quality_score=0.9)
        assert r.meets_threshold is False


class TestResearchPlan:
    def test_basic(self) -> None:
        plan = ResearchPlan(
            original_query="test",
            sub_queries=[SubQuery(query="sq1"), SubQuery(query="sq2")],
        )
        assert len(plan.sub_queries) == 2
        assert plan.depth == 2


class TestReport:
    def test_to_markdown(self) -> None:
        report = Report(
            title="Test Report",
            executive_summary="This is a test.",
            overall_confidence=0.85,
            key_findings=[
                Finding(claim="Finding 1", confidence=0.9),
                Finding(claim="Finding 2", confidence=0.6),
            ],
            methodology=ReportMetadata(
                sources_searched=10,
                planner_model="gpt-4o",
                researcher_model="gpt-4o-mini",
                research_depth=2,
                total_time_seconds=45.5,
                total_cost_usd=0.03,
            ),
            sections=[
                ReportSection(title="Analysis", content="Detailed text here."),
            ],
            conflicts=["Source A vs Source B"],
            limitations=["Limited data"],
            follow_up_questions=["What about X?"],
            references=[
                Citation(ref_number=1, url="https://example.com", title="Example"),
            ],
        )
        md = report.to_markdown()
        assert "# Test Report" in md
        assert "Executive Summary" in md
        assert "Finding 1" in md
        assert "Conflicting Evidence" in md
        assert "Limitations" in md
        assert "Follow-up" in md
        assert "References" in md
        assert report.confidence_level == ConfidenceLevel.HIGH

    def test_empty_report(self) -> None:
        report = Report(title="Empty")
        md = report.to_markdown()
        assert "# Empty" in md


class TestAgentEvent:
    def test_creation(self) -> None:
        event = AgentEvent(
            type=EventType.FINDING,
            agent="researcher",
            message="Found something",
            data={"count": 5},
        )
        assert event.type == EventType.FINDING
        assert event.data["count"] == 5
        assert event.timestamp is not None
