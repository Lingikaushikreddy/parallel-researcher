<div align="center">

# deep-research-agents

### The open-source deep research engine that researches 10 threads as fast as 1.

Parallel multi-agent architecture. Adaptive depth. Confidence-scored citations.
Ships as a CLI, Python library, and MCP server. Under 60 seconds per query. Under $0.05 per report.

[![PyPI version](https://img.shields.io/pypi/v/deep-research-agents.svg)](https://pypi.org/project/deep-research-agents/)
[![Downloads](https://img.shields.io/pypi/dm/deep-research-agents.svg)](https://pypi.org/project/deep-research-agents/)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![CI](https://img.shields.io/github/actions/workflow/status/kaushikreddy/deep-research-agents/ci.yml)](https://github.com/kaushikreddy/deep-research-agents/actions)

</div>

---

## Install

```bash
pip install deep-research-agents
```

Or run instantly with zero install:

```bash
uvx deep-research-agents "What are the latest breakthroughs in solid-state batteries?"
```

## Architecture

```mermaid
flowchart TD
    Q["User Query"] --> P["Planner Agent<br/><i>Strong model (GPT-4o / Claude Sonnet)</i>"]
    P -->|"HITL Gate<br/>User approves/edits plan"| FO["Fan-Out"]

    FO -->|"asyncio.gather + Semaphore"| R1["Researcher 1<br/><i>Cheap model</i>"]
    FO --> R2["Researcher 2<br/><i>Cheap model</i>"]
    FO --> R3["Researcher 3<br/><i>Cheap model</i>"]
    FO --> RN["Researcher N<br/><i>Cheap model</i>"]

    R1 & R2 & R3 & RN -->|"Search → Read → Extract → Summarize"| RF["Reflection Agent<br/><i>Strong model</i>"]

    RF -->|"Satisfaction < 0.8<br/>or Quality < 0.8"| FO
    RF -->|"Both ≥ 0.8<br/>or max depth hit"| S["Synthesis Agent<br/><i>Strong model</i>"]

    S -->|"Dedup + Conflict Resolution"| C["Citation Agent<br/><i>Verification pipeline</i>"]

    C --> OUT["Final Report<br/>MD / PDF / HTML / DOCX"]

    style Q fill:#4A90D9,color:#fff
    style P fill:#7B68EE,color:#fff
    style R1 fill:#2ECC71,color:#fff
    style R2 fill:#2ECC71,color:#fff
    style R3 fill:#2ECC71,color:#fff
    style RN fill:#2ECC71,color:#fff
    style RF fill:#E67E22,color:#fff
    style S fill:#9B59B6,color:#fff
    style C fill:#E74C3C,color:#fff
    style OUT fill:#1ABC9C,color:#fff
```

**5 specialized agents** work together in a parallel pipeline:

| Agent | Role | Model Tier |
|-------|------|-----------|
| **Planner** | Query decomposition, complexity scoring, breadth/depth policy | Strong |
| **Researcher** (×N) | Search → Extract → Summarize (parallel fan-out) | Cheap |
| **Reflection** | Gap analysis, dual-threshold scoring, iterate/stop decision | Strong |
| **Synthesis** | Semantic dedup, conflict resolution, report generation | Strong |
| **Citation** | Verify attributions, confidence scoring, follow-up questions | Strong |

## Feature Comparison

| Feature | deep-research-agents | GPT-Researcher | DeerFlow | STORM | LangChain ODR |
|---------|:-------------------:|:--------------:|:--------:|:-----:|:------------:|
| Parallel sub-agent execution | **Yes** | Yes | Yes | No | Yes |
| Adaptive depth (dual-threshold) | **Yes** | No | No | No | No |
| Confidence scoring per claim | **Yes** | No | No | No | No |
| Tiered model strategy | **Yes** | Yes | No | No | Config |
| MCP server built-in | **Yes** | No | No | No | Yes |
| Human-in-the-loop at plan | **Yes** | No | Yes | No | Studio |
| Follow-up question generation | **Yes** | No | No | No | No |
| Iterative refinement loop | **Yes** | Partial | Yes | Yes | Yes |
| Multi-format output (MD/PDF/HTML) | **Yes** | MD | MD | MD | MD |
| Dedicated Citation Agent | **Yes** | No | No | No | No |
| Reflection/gap analysis agent | **Yes** | No | No | No | No |
| Local model support (Ollama) | **Yes** | Yes | Yes | Yes | Yes |

## Quick Start

### CLI

```bash
# Basic research
dra research "Compare React Server Components vs Astro Islands" --depth 2

# With human-in-the-loop plan approval
dra research "Impact of AI on legal industry" --approve-plan

# PDF output
dra research "Global EV market analysis" --format pdf

# Cost estimate before executing
dra research "Quantum computing roadmap" --cost-estimate

# Local models
dra research "Explain quantum error correction" --model ollama/llama3.2

# JSON output for piping
dra research "Latest AI regulation updates" --json
```

### Python Library

```python
from deep_research_agents import Researcher

researcher = Researcher(
    model="openai/gpt-4o",
    search_backend="tavily",
    max_depth=2,
)

# Async research
report = await researcher.research("Your complex question here")
print(report.title)
print(report.executive_summary)
print(report.methodology.total_cost_usd)

# Streaming events
async for event in researcher.research_stream("Your question"):
    if event.type == "finding":
        print(f"Found: {event.message}")
    elif event.type == "report":
        print("Research complete!")
```

### MCP Server (Claude Desktop / Cursor)

Add to your MCP config:

**Claude Desktop** (`~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "deep-research": {
      "command": "uvx",
      "args": ["deep-research-agents", "mcp"]
    }
  }
}
```

**Cursor** (`.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "deep-research": {
      "command": "uvx",
      "args": ["deep-research-agents", "mcp"]
    }
  }
}
```

This exposes 3 tools to your AI assistant:
- `research(query, depth, format)` — full deep research
- `quick_search(query)` — fast shallow lookup
- `follow_up(session_id, question)` — deepen a previous session

### REST API + WebSocket

```bash
# Start the server
dra serve --port 8000

# Start a research job
curl -X POST http://localhost:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{"query": "Latest AI breakthroughs", "depth": 2}'

# Poll results
curl http://localhost:8000/api/research/{job_id}

# Stream via WebSocket
wscat -c ws://localhost:8000/ws/research/{job_id}
```

## Configuration

Set API keys via environment variables:

```bash
export OPENAI_API_KEY="sk-..."          # Required (default LLM provider)
export TAVILY_API_KEY="tvly-..."        # Required (default search backend)

# Optional — for model/search fallback
export ANTHROPIC_API_KEY="sk-ant-..."
export GOOGLE_API_KEY="..."
export BRAVE_API_KEY="..."
export SERPER_API_KEY="..."

# API server settings
export DRA_API_KEY="your-secret"        # Enable bearer auth
export DRA_CORS_ORIGINS="https://app.example.com"
```

## Benchmarks

| Metric | Target | Notes |
|--------|--------|-------|
| Query latency | < 60s (standard), < 120s (deep) | Parallel fan-out of N workers |
| Cost per query | < $0.05 (standard) | Tiered models: strong for planning, cheap for research |
| Research depth | 1-3 adaptive rounds | Dual-threshold stopping (satisfaction + quality ≥ 0.8) |
| Concurrency | 5 parallel workers (configurable) | `asyncio.gather` + `Semaphore` |

## Resilience

3-layer error handling ensures research completes even when providers fail:

```
Layer 1: RETRY     — Exponential backoff + jitter (max 3 retries per call)
Layer 2: FALLBACK  — Search: Tavily → Brave → Serper
                     LLM: Claude Sonnet → GPT-4o → Gemini → Ollama
Layer 3: CIRCUIT BREAKER — 5+ failures in 60s → circuit opens
                           Routes to healthy providers
                           Half-open test every 30s
```

## Project Structure

```
src/deep_research_agents/
├── __init__.py              # Public API exports
├── models.py                # Pydantic data models
├── config.py                # Configuration (ModelConfig, ResearchConfig)
├── llm.py                   # litellm wrapper with retry + fallback
├── orchestrator.py          # Main pipeline orchestrator
├── researcher.py            # Public Researcher class
├── cli.py                   # Typer CLI (dra command)
├── api.py                   # FastAPI REST + WebSocket server
├── mcp_server.py            # MCP server (fastmcp)
├── output.py                # Multi-format renderers (MD/HTML/PDF/DOCX)
├── agents/
│   ├── planner.py           # Query decomposition + complexity scoring
│   ├── research_worker.py   # Search → Extract → Summarize pipeline
│   ├── reflection.py        # Gap analysis + dual-threshold scoring
│   ├── synthesis.py         # Dedup + conflict resolution + report gen
│   └── citation.py          # Citation verification + confidence scoring
├── tools/
│   ├── search.py            # Multi-backend search (Tavily/Brave/Serper)
│   └── extract.py           # Content extraction (trafilatura + SSRF protection)
└── utils/
    └── resilience.py         # RetryPolicy, FallbackChain, CircuitBreaker
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, code style, and PR guidelines.

## License

Apache 2.0 — see [LICENSE](LICENSE) for details.
