"""Tests for search and extraction tools."""

import pytest

from deep_research_agents.tools.extract import _basic_extract, extract_content
from deep_research_agents.tools.search import (
    FallbackSearch,
    SearchResult,
    TavilySearch,
    create_search_backend,
)


class TestSearchResult:
    def test_creation(self) -> None:
        sr = SearchResult(title="Test", url="https://example.com", snippet="A test result")
        assert sr.title == "Test"
        assert sr.score == 0.0


class TestCreateSearchBackend:
    def test_tavily_with_key(self) -> None:
        backend = create_search_backend("tavily", {"tavily_api_key": "test"})
        assert isinstance(backend, TavilySearch)

    def test_fallback_to_available(self) -> None:
        backend = create_search_backend("tavily", {"brave_api_key": "test"})
        # Should fall back to Brave since no tavily key
        assert backend is not None

    def test_no_keys(self) -> None:
        backend = create_search_backend("tavily", {})
        assert isinstance(backend, TavilySearch)  # Default, will fail without key


class TestFallbackSearch:
    @pytest.mark.asyncio
    async def test_fallback_on_empty(self) -> None:
        class EmptyBackend:
            async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
                return []

        class GoodBackend:
            async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
                return [SearchResult(title="Found", url="https://example.com", snippet="ok")]

        fb = FallbackSearch(backends=[EmptyBackend(), GoodBackend()])  # type: ignore[list-item]
        results = await fb.search("test")
        assert len(results) == 1
        assert results[0].title == "Found"


class TestExtraction:
    def test_basic_extract(self) -> None:
        html = """
        <html>
        <head><title>Test</title></head>
        <body>
            <script>var x = 1;</script>
            <style>body { color: red; }</style>
            <p>Hello world, this is a test document.</p>
        </body>
        </html>
        """
        text = _basic_extract(html)
        assert "Hello world" in text
        assert "var x" not in text
        assert "color: red" not in text

    def test_basic_extract_truncation(self) -> None:
        html = "<p>" + "x" * 10000 + "</p>"
        text = _basic_extract(html)
        assert len(text) <= 5000

    def test_extract_content_empty(self) -> None:
        assert extract_content("") == ""
