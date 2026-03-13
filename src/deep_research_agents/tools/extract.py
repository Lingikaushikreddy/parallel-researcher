"""Content extraction from URLs using trafilatura and httpx."""

from __future__ import annotations

import ipaddress
import logging
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_HEADERS = {
    "User-Agent": "deep-research-agents/0.1.0 (+https://github.com/kaushikreddy/deep-research-agents)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Maximum response size to prevent memory exhaustion (10 MB)
_MAX_RESPONSE_SIZE = 10 * 1024 * 1024


def _is_safe_url(url: str) -> bool:
    """Validate URL to prevent SSRF attacks.

    Blocks:
    - Private/internal IPs (10.x, 172.16-31.x, 192.168.x, 127.x, 169.254.x)
    - Non-HTTP(S) schemes
    - Localhost
    - Cloud metadata endpoints
    """
    try:
        parsed = urlparse(url)
    except Exception:
        return False

    # Only allow HTTP(S)
    if parsed.scheme not in ("http", "https"):
        return False

    hostname = parsed.hostname
    if not hostname:
        return False

    # Block localhost variants
    localhost_patterns = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]"}
    if hostname.lower() in localhost_patterns:
        return False

    # Block cloud metadata IPs
    if hostname.startswith("169.254."):
        return False

    # Try to parse as IP and check if private
    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        # Not an IP address, it's a hostname — check for suspicious patterns
        if hostname.endswith(".internal") or hostname.endswith(".local"):
            return False

    return True


async def fetch_url(url: str, timeout: float = 15.0) -> str:
    """Fetch raw HTML from a URL with SSRF protection."""
    if not _is_safe_url(url):
        logger.warning("Blocked unsafe URL (SSRF protection): %s", url[:200])
        return ""

    try:
        async with httpx.AsyncClient(
            headers=_DEFAULT_HEADERS,
            follow_redirects=True,
            max_redirects=5,
            timeout=timeout,
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()

            # Check content length to prevent memory exhaustion
            content_length = resp.headers.get("content-length")
            if content_length and int(content_length) > _MAX_RESPONSE_SIZE:
                logger.warning("Response too large (%s bytes): %s", content_length, url[:200])
                return ""

            return resp.text[:_MAX_RESPONSE_SIZE]
    except Exception as e:
        logger.warning("Failed to fetch %s: %s", url[:200], str(e)[:200])
        return ""


def extract_content(html: str, url: str = "") -> str:
    """Extract main text content from HTML using trafilatura."""
    if not html:
        return ""
    try:
        import trafilatura

        result = trafilatura.extract(
            html,
            url=url,
            include_links=False,
            include_tables=True,
            deduplicate=True,
        )
        return result or ""
    except ImportError:
        logger.warning("trafilatura not installed; falling back to basic extraction")
        return _basic_extract(html)
    except Exception as e:
        logger.warning("trafilatura extraction failed: %s", e)
        return _basic_extract(html)


def _basic_extract(html: str) -> str:
    """Very basic HTML-to-text fallback (no external deps)."""
    import re

    text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Limit to roughly first 5000 chars
    return text[:5000]


async def extract_from_url(url: str) -> str:
    """Fetch and extract text content from a URL."""
    html = await fetch_url(url)
    return extract_content(html, url=url)
