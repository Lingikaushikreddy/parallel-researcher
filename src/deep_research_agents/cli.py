"""CLI interface for deep-research-agents using Typer + Rich."""

from __future__ import annotations

import asyncio
import sys
from typing import Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from deep_research_agents.config import ResearchConfig
from deep_research_agents.models import EventType, ResearchPlan
from deep_research_agents.orchestrator import Orchestrator

app = typer.Typer(
    name="dra",
    help="deep-research-agents — Parallel multi-agent deep research engine",
    add_completion=False,
)
console = Console()


def _display_plan(plan: ResearchPlan) -> None:
    """Display the research plan in a rich table."""
    table = Table(title="Research Plan", show_header=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Sub-Query", style="cyan")
    table.add_column("Scope", style="green")
    table.add_column("Strategy", style="yellow")

    for i, sq in enumerate(plan.sub_queries, 1):
        table.add_row(str(i), sq.query, sq.scope, sq.search_strategy.value)

    console.print(table)
    console.print(
        f"\n[dim]Complexity:[/] {plan.complexity.value} | "
        f"[dim]Depth:[/] {plan.depth} | "
        f"[dim]Est. Cost:[/] ${plan.estimated_cost_usd:.4f} | "
        f"[dim]Est. Time:[/] ~{plan.estimated_time_seconds}s"
    )


async def _plan_approval_callback(plan: ResearchPlan) -> ResearchPlan | None:
    """Interactive plan approval for HITL mode."""
    console.print()
    _display_plan(plan)
    console.print()

    approved = typer.confirm("Approve this research plan?", default=True)
    if approved:
        return plan
    console.print("[yellow]Plan rejected. Exiting.[/]")
    raise typer.Exit(1)


async def _run_research(
    query: str,
    config: ResearchConfig,
    approve_plan: bool = False,
    json_output: bool = False,
    cost_estimate: bool = False,
) -> None:
    """Run the research pipeline with rich progress display."""
    orchestrator = Orchestrator(config)

    if json_output:
        # JSON mode: collect report and dump
        import json

        report = await orchestrator.run(
            query=query,
            approve_plan=approve_plan,
            plan_callback=_plan_approval_callback if approve_plan else None,
        )
        console.print_json(json.dumps(report.model_dump(), indent=2, default=str))
        return

    # Rich streaming mode
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Starting research...", total=None)

        report = None
        async for event in orchestrator.run_stream(
            query=query,
            approve_plan=approve_plan,
            plan_callback=_plan_approval_callback if approve_plan else None,
        ):
            if event.type == EventType.PROGRESS:
                progress.update(task, description=f"[cyan]{event.message}")
            elif event.type == EventType.PLAN:
                progress.update(task, description="[green]Plan created")
                if not approve_plan:
                    progress.stop()
                    _display_plan(
                        await orchestrator.planner.plan(query)
                        if not event.data.get("sub_queries")
                        else _plan_from_event(event, query)
                    )
                    progress.start()
            elif event.type == EventType.COST:
                if cost_estimate:
                    progress.stop()
                    console.print(
                        Panel(
                            f"Estimated cost: ${event.data.get('estimated_cost', 0):.4f}",
                            title="Cost Estimate",
                            border_style="yellow",
                        )
                    )
                    if not typer.confirm("Proceed?", default=True):
                        raise typer.Exit(0)
                    progress.start()
            elif event.type == EventType.FINDING:
                fc = event.data.get("finding_count", 0)
                progress.update(
                    task,
                    description=f"[blue]Found {fc} findings: {event.message[:60]}",
                )
            elif event.type == EventType.REFLECTION:
                sat = event.data.get("satisfaction", 0)
                qual = event.data.get("quality", 0)
                progress.update(
                    task,
                    description=f"[magenta]Quality: {sat:.0%} sat / {qual:.0%} qual",
                )
            elif event.type == EventType.SECTION:
                progress.update(
                    task,
                    description=f"[green]Writing: {event.message[:60]}",
                )
            elif event.type == EventType.REPORT:
                from deep_research_agents.models import Report

                report = Report.model_validate(event.data["report"])
            elif event.type == EventType.ERROR:
                console.print(f"[red]Error: {event.message}[/]")

    if report:
        console.print()

        # Render in requested format
        from deep_research_agents.output import render

        output = render(report, config.output_format)
        if isinstance(output, str):
            if config.output_format == "html":
                # Save HTML to file (sanitize filename)
                from pathlib import Path

                from deep_research_agents.output import _safe_filename

                fname = f"{_safe_filename(report.title)}.html"
                Path(fname).write_text(output)
                console.print(f"[green]HTML report saved to: {fname}[/]")
            else:
                console.print(Markdown(output))
        else:
            console.print(f"[green]Report saved to: {output}[/]")

        console.print()
        meta = report.methodology
        console.print(
            Panel(
                f"Sources: {meta.sources_searched} | "
                f"Depth: {meta.research_depth} | "
                f"Time: {meta.total_time_seconds:.1f}s | "
                f"Cost: ${meta.total_cost_usd:.4f} | "
                f"Tokens: {meta.total_tokens:,}",
                title="Research Summary",
                border_style="green",
            )
        )


def _plan_from_event(event: object, query: str) -> ResearchPlan:
    """Reconstruct a minimal plan from a plan event for display."""
    from deep_research_agents.models import SubQuery

    data = getattr(event, "data", {})
    sub_queries = [
        SubQuery(query=q) for q in data.get("sub_queries", [])
    ]
    return ResearchPlan(
        original_query=query,
        sub_queries=sub_queries,
        breadth=len(sub_queries),
        estimated_cost_usd=data.get("estimated_cost", 0),
        estimated_time_seconds=data.get("estimated_time", 60),
    )


@app.command()
def research(
    query: str = typer.Argument(..., help="The research query"),
    depth: int = typer.Option(2, "--depth", "-d", help="Research depth (1-3)", min=1, max=3),
    breadth: int = typer.Option(4, "--breadth", "-b", help="Max sub-queries (2-6)", min=2, max=6),
    output_format: str = typer.Option(
        "markdown", "--format", "-f", help="Output format"
    ),
    approve_plan: bool = typer.Option(
        False, "--approve-plan", help="Review and approve plan first"
    ),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Override strong model"),
    search_backend: str = typer.Option("tavily", "--search-backend", "-s", help="Search backend"),
    cost_estimate: bool = typer.Option(False, "--cost-estimate", help="Show cost estimate first"),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """Run a deep research query."""
    if len(query) > 10_000:
        console.print("[red]Query too long (max 10,000 characters).[/]")
        raise typer.Exit(1)
    if not query.strip():
        console.print("[red]Query cannot be empty.[/]")
        raise typer.Exit(1)

    config = ResearchConfig(
        search_backend=search_backend,
        max_depth=depth,
        default_breadth=breadth,
        max_breadth=breadth,
        output_format=output_format,
    )
    if model:
        config.models.strong = model

    try:
        asyncio.run(
            _run_research(
                query=query,
                config=config,
                approve_plan=approve_plan,
                json_output=json_output,
                cost_estimate=cost_estimate,
            )
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Research cancelled.[/]")
        sys.exit(0)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", help="Bind host"),
    port: int = typer.Option(8000, "--port", "-p", help="Bind port"),
) -> None:
    """Start the FastAPI REST + WebSocket server."""
    try:
        import uvicorn

        from deep_research_agents.api import app as fastapi_app  # noqa: F811

        console.print(
            f"[green]Starting API server at http://{host}:{port}[/]"
        )
        uvicorn.run(fastapi_app, host=host, port=port)
    except ImportError:
        console.print(
            "[red]FastAPI/uvicorn not installed. "
            "Install with: pip install deep-research-agents[api][/]"
        )
        raise typer.Exit(1)


@app.command()
def mcp() -> None:
    """Start the MCP server (stdio transport) for Claude Desktop / Cursor."""
    try:
        from deep_research_agents.mcp_server import run_mcp_server

        run_mcp_server()
    except ImportError:
        console.print(
            "[red]fastmcp not installed. "
            "Install with: pip install deep-research-agents[mcp][/]"
        )
        raise typer.Exit(1)


@app.command()
def version() -> None:
    """Show version information."""
    from deep_research_agents import __version__

    console.print(f"deep-research-agents v{__version__}")


if __name__ == "__main__":
    app()
