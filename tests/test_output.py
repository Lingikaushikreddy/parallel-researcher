"""Tests for output renderers."""

from deep_research_agents.models import Report, ReportMetadata, ReportSection
from deep_research_agents.output import render, render_html, render_markdown


def _sample_report() -> Report:
    return Report(
        title="Test Report",
        executive_summary="This is a summary.",
        overall_confidence=0.8,
        methodology=ReportMetadata(
            sources_searched=5,
            planner_model="gpt-4o",
            researcher_model="gpt-4o-mini",
            total_time_seconds=30.0,
            total_cost_usd=0.02,
        ),
        sections=[
            ReportSection(title="Section 1", content="Content here."),
        ],
    )


class TestMarkdownRenderer:
    def test_basic(self) -> None:
        report = _sample_report()
        md = render_markdown(report)
        assert "# Test Report" in md
        assert "Executive Summary" in md
        assert "Section 1" in md

    def test_via_render_function(self) -> None:
        report = _sample_report()
        result = render(report, "markdown")
        assert isinstance(result, str)
        assert "# Test Report" in result

    def test_md_alias(self) -> None:
        report = _sample_report()
        result = render(report, "md")
        assert isinstance(result, str)


class TestHtmlRenderer:
    def test_basic(self) -> None:
        report = _sample_report()
        html = render_html(report)
        assert "<!DOCTYPE html>" in html
        assert "Test Report" in html

    def test_via_render_function(self) -> None:
        report = _sample_report()
        result = render(report, "html")
        assert isinstance(result, str)
        assert "<html" in result


class TestUnknownFormat:
    def test_fallback_to_markdown(self) -> None:
        report = _sample_report()
        result = render(report, "unknown_format")
        assert isinstance(result, str)
        assert "# Test Report" in result
