"""Search interface with Tavily (primary) and fallback backends."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """A single search result."""

    title: str
    url: str
    snippet: str
    score: float = 0.0
    raw_content: str = ""


class SearchBackend(ABC):
    """Abstract search interface."""

    @abstractmethod
    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        ...


class TavilySearch(SearchBackend):
    """Tavily search API backend."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        try:
            from tavily import AsyncTavilyClient

            client = AsyncTavilyClient(api_key=self.api_key)
            response = await client.search(
                query=query,
                max_results=max_results,
                include_raw_content=True,
            )
            results: list[SearchResult] = []
            for r in response.get("results", []):
                results.append(
                    SearchResult(
                        title=r.get("title", ""),
                        url=r.get("url", ""),
                        snippet=r.get("content", ""),
                        score=r.get("score", 0.0),
                        raw_content=r.get("raw_content", ""),
                    )
                )
            return results
        except ImportError:
            logger.error("tavily-python not installed. Install with: pip install tavily-python")
            return []
        except Exception as e:
            logger.error("Tavily search failed: %s", e)
            return []


class BraveSearch(SearchBackend):
    """Brave Search API backend."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.base_url = "https://api.search.brave.com/res/v1/web/search"

    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    self.base_url,
                    params={"q": query, "count": max_results},
                    headers={
                        "Accept": "application/json",
                        "X-Subscription-Token": self.api_key,
                    },
                    timeout=15.0,
                )
                resp.raise_for_status()
                data = resp.json()
            results: list[SearchResult] = []
            for r in data.get("web", {}).get("results", []):
                results.append(
                    SearchResult(
                        title=r.get("title", ""),
                        url=r.get("url", ""),
                        snippet=r.get("description", ""),
                    )
                )
            return results
        except Exception as e:
            logger.error("Brave search failed: %s", e)
            return []


class SerperSearch(SearchBackend):
    """Serper.dev Google Search API backend."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    "https://google.serper.dev/search",
                    json={"q": query, "num": max_results},
                    headers={"X-API-KEY": self.api_key},
                    timeout=15.0,
                )
                resp.raise_for_status()
                data = resp.json()
            results: list[SearchResult] = []
            for r in data.get("organic", []):
                results.append(
                    SearchResult(
                        title=r.get("title", ""),
                        url=r.get("link", ""),
                        snippet=r.get("snippet", ""),
                    )
                )
            return results
        except Exception as e:
            logger.error("Serper search failed: %s", e)
            return []


def create_search_backend(
    backend: str,
    api_keys: dict[str, Any],
) -> SearchBackend:
    """Factory: create the configured search backend with fallback chain."""
    backends: dict[str, tuple[type[SearchBackend], str]] = {
        "tavily": (TavilySearch, "tavily_api_key"),
        "brave": (BraveSearch, "brave_api_key"),
        "serper": (SerperSearch, "serper_api_key"),
    }

    if backend in backends:
        cls, key_name = backends[backend]
        key = api_keys.get(key_name, "")
        if key:
            return cls(api_key=key)

    # Fallback: try any backend with a key
    for name, (cls, key_name) in backends.items():
        key = api_keys.get(key_name, "")
        if key:
            logger.info("Falling back to %s search backend", name)
            return cls(api_key=key)

    logger.warning("No search API key configured, using Tavily (will fail without key)")
    return TavilySearch(api_key="")


class FallbackSearch(SearchBackend):
    """Search backend that tries multiple backends in order (Tavily → Brave → Serper)."""

    def __init__(self, backends: list[SearchBackend]) -> None:
        self.backends = backends

    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        for i, backend in enumerate(self.backends):
            results = await backend.search(query, max_results)
            if results:
                return results
            logger.warning(
                "Search backend %d/%d returned no results, trying next...",
                i + 1,
                len(self.backends),
            )
        return []


def create_fallback_search(api_keys: dict[str, Any]) -> SearchBackend:
    """Create a FallbackSearch with all available backends."""
    backends_config: list[tuple[type[SearchBackend], str]] = [
        (TavilySearch, "tavily_api_key"),
        (BraveSearch, "brave_api_key"),
        (SerperSearch, "serper_api_key"),
    ]
    available: list[SearchBackend] = []
    for cls, key_name in backends_config:
        key = api_keys.get(key_name, "")
        if key:
            available.append(cls(api_key=key))

    if not available:
        return TavilySearch(api_key="")

    if len(available) == 1:
        return available[0]

    return FallbackSearch(available)
