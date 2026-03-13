"""Multi-format output renderers: Markdown, HTML, PDF."""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path

from deep_research_agents.models import Report

logger = logging.getLogger(__name__)


def render_markdown(report: Report) -> str:
    """Render report as Markdown (primary format)."""
    return report.to_markdown()


def render_html(report: Report) -> str:
    """Render report as a standalone HTML page using Jinja2."""
    try:
        from jinja2 import Template
    except ImportError:
        logger.warning("jinja2 not installed; wrapping markdown in basic HTML")
        return _basic_html(report)

    template = Template(HTML_TEMPLATE)
    return template.render(
        title=report.title,
        content=report.to_markdown(),
        confidence=report.confidence_level.value.capitalize(),
        sources=len(report.references),
        time=f"{report.methodology.total_time_seconds:.1f}",
        cost=f"{report.methodology.total_cost_usd:.4f}",
    )


def render_pdf(report: Report, output_path: str | Path) -> Path:
    """Render report as PDF via Pandoc.

    Requires pandoc to be installed on the system.
    Returns the path to the generated PDF.
    """
    output_path = Path(output_path)
    md_content = report.to_markdown()

    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        f.write(md_content)
        md_path = f.name

    # Sanitize title for pandoc to prevent option injection
    safe_title = _safe_filename(report.title) or "Research Report"
    try:
        subprocess.run(
            [
                "pandoc",
                md_path,
                "-o",
                str(output_path),
                "--pdf-engine=xelatex",
                "-V",
                "geometry:margin=1in",
                "-V",
                f"title:{safe_title}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return output_path
    except FileNotFoundError:
        logger.error("pandoc not found. Install with: brew install pandoc (macOS)")
        raise RuntimeError(
            "pandoc is required for PDF output. "
            "Install: brew install pandoc (macOS) or apt install pandoc (Linux)"
        )
    except subprocess.CalledProcessError as e:
        logger.error("pandoc failed: %s", e.stderr)
        raise RuntimeError(f"PDF generation failed: {e.stderr}")
    finally:
        Path(md_path).unlink(missing_ok=True)


def render_docx(report: Report, output_path: str | Path) -> Path:
    """Render report as DOCX via Pandoc."""
    output_path = Path(output_path)
    md_content = report.to_markdown()

    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        f.write(md_content)
        md_path = f.name

    try:
        subprocess.run(
            ["pandoc", md_path, "-o", str(output_path)],
            check=True,
            capture_output=True,
            text=True,
        )
        return output_path
    except FileNotFoundError:
        raise RuntimeError("pandoc is required for DOCX output.")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"DOCX generation failed: {e.stderr}")
    finally:
        Path(md_path).unlink(missing_ok=True)


def render(report: Report, fmt: str = "markdown", output_path: str | None = None) -> str | Path:
    """Render a report in the specified format.

    Args:
        report: The Report to render.
        fmt: One of "markdown", "html", "pdf", "docx".
        output_path: Required for pdf/docx output.

    Returns:
        String content (markdown/html) or Path to file (pdf/docx).
    """
    if fmt == "markdown" or fmt == "md":
        return render_markdown(report)
    elif fmt == "html":
        return render_html(report)
    elif fmt == "pdf":
        path = output_path or f"{_safe_filename(report.title)}.pdf"
        return render_pdf(report, path)
    elif fmt == "docx":
        path = output_path or f"{_safe_filename(report.title)}.docx"
        return render_docx(report, path)
    else:
        logger.warning("Unknown format '%s', falling back to markdown", fmt)
        return render_markdown(report)


def _safe_filename(title: str) -> str:
    """Convert a title to a safe filename."""
    import re

    return re.sub(r"[^\w\s-]", "", title).strip().replace(" ", "_")[:60]


def _escape_html(text: str) -> str:
    """Escape HTML special characters to prevent XSS."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


def _basic_html(report: Report) -> str:
    """Minimal HTML wrapper when Jinja2 is unavailable."""
    md = report.to_markdown()
    escaped_content = _escape_html(md)
    escaped_title = _escape_html(report.title)
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>{escaped_title}</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<style>body{{font-family:system-ui;max-width:800px;margin:2rem auto;padding:0 1rem;line-height:1.6}}
pre{{white-space:pre-wrap;background:#f5f5f5;padding:1rem;border-radius:4px}}</style>
</head>
<body><pre>{escaped_content}</pre></body>
</html>"""


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>{{ title }}</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 900px;
            margin: 0 auto;
            padding: 2rem 1rem;
            line-height: 1.7;
            color: #1a1a1a;
            background: #fafafa;
        }
        .header {
            text-align: center;
            padding: 2rem 0;
            border-bottom: 2px solid #e0e0e0;
            margin-bottom: 2rem;
        }
        .header h1 { font-size: 1.8rem; margin-bottom: 0.5rem; }
        .meta {
            display: flex;
            gap: 1.5rem;
            justify-content: center;
            color: #666;
            font-size: 0.9rem;
        }
        .meta span { display: inline-flex; align-items: center; gap: 0.3rem; }
        .content {
            background: white;
            padding: 2rem;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        .content h1 { font-size: 1.6rem; margin: 1.5rem 0 0.8rem; color: #111; }
        .content h2 { font-size: 1.3rem; margin: 1.5rem 0 0.6rem; color: #222; }
        .content h3 { font-size: 1.1rem; margin: 1.2rem 0 0.5rem; color: #333; }
        .content p { margin: 0.6rem 0; }
        .content ul, .content ol { padding-left: 1.5rem; margin: 0.5rem 0; }
        .content li { margin: 0.3rem 0; }
        .content strong { color: #111; }
        .content pre {
            background: #f5f5f5;
            padding: 1rem;
            border-radius: 4px;
            overflow-x: auto;
            white-space: pre-wrap;
            font-size: 0.9rem;
        }
        .footer {
            text-align: center;
            padding: 1.5rem 0;
            margin-top: 2rem;
            color: #999;
            font-size: 0.8rem;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>{{ title }}</h1>
        <div class="meta">
            <span>Confidence: {{ confidence }}</span>
            <span>Sources: {{ sources }}</span>
            <span>Time: {{ time }}s</span>
            <span>Cost: ${{ cost }}</span>
        </div>
    </div>
    <div class="content">
        <pre>{{ content }}</pre>
    </div>
    <div class="footer">
        Generated by deep-research-agents v0.1.0
    </div>
</body>
</html>"""
