"""MCP server for deep-research-agents using fastmcp."""

from __future__ import annotations

from typing import Any

from deep_research_agents.config import ResearchConfig
from deep_research_agents.models import EventType
from deep_research_agents.orchestrator import Orchestrator

# Store sessions for follow-up capability (bounded to prevent memory exhaustion)
_MAX_SESSIONS = 50
_sessions: dict[str, dict[str, Any]] = {}


def _store_session(session_id: str, data: dict[str, Any]) -> None:
    """Store a session, evicting oldest if at capacity."""
    if len(_sessions) >= _MAX_SESSIONS:
        oldest_key = next(iter(_sessions))
        _sessions.pop(oldest_key)
    _sessions[session_id] = data


def create_mcp_server() -> Any:
    """Create and configure the MCP server.

    Returns a fastmcp.FastMCP instance with research tools registered.
    """
    from fastmcp import FastMCP

    mcp = FastMCP(
        "deep-research-agents",
        description="Parallel multi-agent deep research engine",
    )

    @mcp.tool()
    async def research(
        query: str,
        depth: int = 2,
        output_format: str = "markdown",
        model: str | None = None,
        search_backend: str = "tavily",
    ) -> str:
        """Run a deep research query and return a comprehensive report.

        Args:
            query: The research question to investigate.
            depth: Research depth (1-3). Higher = more thorough but slower.
            output_format: Output format — "markdown" (default).
            model: Override the strong model (e.g., "openai/gpt-4o", "anthropic/claude-sonnet-4").
            search_backend: Search backend — "tavily" (default), "brave", "serper".

        Returns:
            A structured research report in markdown format.
        """
        config = ResearchConfig(
            search_backend=search_backend,
            max_depth=depth,
            output_format=output_format,
        )
        if model:
            config.models.strong = model

        orchestrator = Orchestrator(config)
        report = await orchestrator.run(query)

        # Store session for follow-up
        import uuid

        session_id = uuid.uuid4().hex[:12]
        _store_session(session_id, {
            "query": query,
            "report": report,
            "config": config,
        })

        result = report.to_markdown()
        result += f"\n\n---\n*Session ID: {session_id}* (use for follow-up queries)"
        return result

    @mcp.tool()
    async def quick_search(query: str) -> str:
        """Run a fast, shallow research query (depth=1, 2-3 sources).

        Args:
            query: The question to quickly research.

        Returns:
            A concise research summary.
        """
        config = ResearchConfig(
            max_depth=1,
            default_breadth=2,
            max_breadth=3,
        )
        orchestrator = Orchestrator(config)

        results: list[str] = []
        async for event in orchestrator.run_stream(query):
            if event.type == EventType.REPORT:
                from deep_research_agents.models import Report

                report = Report.model_validate(event.data["report"])
                return report.to_markdown()
            elif event.type == EventType.FINDING:
                results.append(event.message)

        return "\n".join(results) if results else "No findings."

    @mcp.tool()
    async def follow_up(session_id: str, question: str) -> str:
        """Ask a follow-up question based on a previous research session.

        Args:
            session_id: The session ID from a previous research call.
            question: The follow-up question.

        Returns:
            Additional research findings.
        """
        session = _sessions.get(session_id)
        if not session:
            return f"Session '{session_id}' not found. Start a new research query."

        original_query = session["query"]
        config = session["config"]
        config.max_depth = 1

        full_query = f"Follow-up on '{original_query}': {question}"
        orchestrator = Orchestrator(config)
        report = await orchestrator.run(full_query)

        # Update session
        _sessions[session_id]["report"] = report

        return report.to_markdown()

    return mcp


def run_mcp_server() -> None:
    """Run the MCP server (stdio transport)."""
    mcp = create_mcp_server()
    mcp.run()
