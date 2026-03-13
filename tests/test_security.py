"""Security tests for SSRF protection, XSS prevention, input validation."""


from deep_research_agents.output import _basic_html, _escape_html, _safe_filename
from deep_research_agents.tools.extract import _is_safe_url


class TestSSRFProtection:
    def test_blocks_localhost(self) -> None:
        assert not _is_safe_url("http://localhost/admin")
        assert not _is_safe_url("http://127.0.0.1/secret")
        assert not _is_safe_url("http://0.0.0.0/")

    def test_blocks_metadata_endpoints(self) -> None:
        assert not _is_safe_url("http://169.254.169.254/latest/meta-data/")
        assert not _is_safe_url("http://169.254.0.1/")

    def test_blocks_private_ips(self) -> None:
        assert not _is_safe_url("http://10.0.0.1/internal")
        assert not _is_safe_url("http://192.168.1.1/admin")
        assert not _is_safe_url("http://172.16.0.1/")

    def test_blocks_non_http(self) -> None:
        assert not _is_safe_url("file:///etc/passwd")
        assert not _is_safe_url("ftp://internal.server/data")
        assert not _is_safe_url("gopher://evil.com/")

    def test_blocks_internal_hostnames(self) -> None:
        assert not _is_safe_url("http://service.internal/api")
        assert not _is_safe_url("http://host.local/")

    def test_allows_public_urls(self) -> None:
        assert _is_safe_url("https://example.com")
        assert _is_safe_url("https://en.wikipedia.org/wiki/Test")
        assert _is_safe_url("http://api.tavily.com/search")

    def test_blocks_empty_and_invalid(self) -> None:
        assert not _is_safe_url("")
        assert not _is_safe_url("not-a-url")
        assert not _is_safe_url("://missing-scheme")


class TestXSSPrevention:
    def test_escape_html(self) -> None:
        assert _escape_html("<script>alert(1)</script>") == (
            "&lt;script&gt;alert(1)&lt;/script&gt;"
        )
        assert _escape_html('"quotes"') == "&quot;quotes&quot;"
        assert _escape_html("'single'") == "&#x27;single&#x27;"
        assert _escape_html("a&b") == "a&amp;b"

    def test_basic_html_escapes_title(self) -> None:
        from deep_research_agents.models import Report

        report = Report(title='</title><script>alert("xss")</script>')
        html = _basic_html(report)
        assert "<script>" not in html
        assert "&lt;script&gt;" in html

    def test_basic_html_has_csp(self) -> None:
        from deep_research_agents.models import Report

        report = Report(title="Test")
        html = _basic_html(report)
        assert "Content-Security-Policy" in html


class TestSafeFilename:
    def test_removes_special_chars(self) -> None:
        assert "/" not in _safe_filename("path/to/../../../etc/passwd")
        assert ".." not in _safe_filename("../../../etc/passwd")

    def test_truncates(self) -> None:
        result = _safe_filename("a" * 100)
        assert len(result) <= 60

    def test_basic(self) -> None:
        result = _safe_filename("My Research Report 2024")
        assert result == "My_Research_Report_2024"


class TestInputValidation:
    def test_config_role_allowlist(self) -> None:
        from deep_research_agents.config import ModelConfig

        mc = ModelConfig()
        # Valid roles
        assert mc.for_role("planner") == "openai/gpt-4o"
        assert mc.for_role("researcher") == "openai/gpt-4o-mini"
        # Invalid role falls back to strong
        assert mc.for_role("__class__") == "openai/gpt-4o"
        assert mc.for_role("_VALID_ROLES") == "openai/gpt-4o"
        assert mc.for_role("nonexistent") == "openai/gpt-4o"
