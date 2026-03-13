# Product Requirements Document (PRD)
## deep-research-agents — Parallel Multi-Agent Deep Research Engine

**Version:** 2.0  |  **Updated:** 2026-03-04

**Strategic Goal:** Build the fastest, most accurate open-source deep research framework — one that rivals GPT-Researcher (25k stars), DeerFlow (21k), and STORM (28k) — by combining parallel multi-agent orchestration, adaptive depth control, and production-grade output quality.

**Positioning Statement:**
> *"The open-source deep research engine that researches 10 threads as fast as 1."*
> Parallel multi-agent architecture. Adaptive depth. Confidence-scored citations. Ships as a CLI, Python library, and MCP server. Under 60 seconds per query. Under $0.05 per report.

---

### 2. Competitive Landscape & Differentiation

| Feature | deep-research-agents | GPT-Researcher (25k) | DeerFlow (21k) | STORM (28k) | LangChain ODR (10k) |
|---------|---------------------|----------------------|----------------|-------------|---------------------|
| Parallel sub-agent execution | Yes (async fan-out) | Yes | Yes (LangGraph) | No | Yes |
| Adaptive depth (dual-threshold) | **Yes** | No | No | No | No |
| Confidence scoring per claim | **Yes** | No | No | No | No |
| Tiered model strategy | **Yes** | Yes | No | No | Configurable |
| MCP server built-in | **Yes** | No | No | No | Yes |
| Human-in-the-loop at plan | **Yes** | No | Yes | No | Via Studio only |
| Follow-up question generation | **Yes** | No | No | No | No |
| Iterative refinement loop | **Yes** | Partial | Yes | Yes | Yes |
| Multi-format output (MD/PDF/HTML) | **Yes** | MD only | MD only | MD | MD only |
| Dedicated Citation Agent | **Yes** | No | No | No | No |
| Reflection/gap analysis agent | **Yes** | No | No | No | No |
| Local model support (Ollama) | Yes | Yes | Yes | Yes | Yes |
| Lightweight (no platform bloat) | **Yes** | Moderate | Heavy | Moderate | Yes |

**Our edge:** We combine the parallel speed of GPT-Researcher, the graph-based rigor of DeerFlow, and the extensibility of LangChain ODR — while adding adaptive depth, confidence scoring, and a dedicated citation verification pipeline that none of them have.

---

### 3. Product Overview
- **What it is:** A Python framework that takes a complex query, decomposes it into parallel research threads, dispatches async sub-agents, and synthesizes a fully-cited, confidence-scored research report in under 60 seconds.
- **Why it wins:** Existing tools are either slow (sequential), shallow (single-pass), or bloated (full platform). We occupy the sweet spot: **parallel + deep + lightweight + extensible**. The framework is a `pip install` away, runs as a CLI, importable library, or MCP server — embedded directly into Claude Desktop, Cursor, and VS Code.
- **Skill Signals:** Graph-based agentic orchestration, parallel async dispatch, adaptive depth control, tiered model economics, streaming UX, MCP integration.

---

### 4. Go-to-Market Strategy

**README Formula (Conversion-Optimized):**
1. SVG banner + tagline
2. Badge row: PyPI version | Downloads/mo | License (Apache 2.0) | CI | Discord | Stars
3. Hero GIF (30s demo via `vhs`: query → plan approval → parallel agents → streaming report)
4. One-command install: `uvx deep-research-agents "your question"`
5. Architecture diagram (Mermaid)
6. Feature comparison table vs. competitors
7. Quick start: CLI, Python, MCP — 3 code blocks, <10 lines each
8. Benchmarks (accuracy, speed, cost)
9. Star history chart embed
10. Contributing + community links

**Launch Sequence:**

| Timing | Action |
|--------|--------|
| Week -2 | Seed Discord with 50-100 early testers from AI agent communities |
| Week -1 | Submit to `awesome-deep-research`, `awesome-ai-agents` curated lists |
| Day 0, 8:30 AM PT | "Show HN: deep-research-agents — parallel multi-agent research in 60s" |
| Day 0, 9:00 AM PT | Twitter/X launch thread: problem → demo GIF → architecture → "it's open source" |
| Day 0, 10:00 AM PT | Reddit: r/MachineLearning, r/LocalLLaMA, r/Python |
| Day 0, ongoing | Respond to every HN comment, GitHub issue, and tweet within 2 hours |
| Day 1 | "How I Built This" technical deep-dive blog post |
| Week 1 | Outreach to 5 AI YouTubers / newsletter authors |
| Week 2 | v0.2 with top community-requested features |

**Distribution Channels:**
- **PyPI:** `pip install` / `uvx` for instant adoption
- **MCP Server:** Embedded in Claude Desktop, Cursor, VS Code workflows (stickiest channel — once users add the config, it's part of their daily AI environment)
- **Docker:** One-command deployment for teams
- **LangSmith Trace:** Public link showing the graph execution as proof of engineering quality

---

### 5. Core Architecture

**5.1 Pipeline Diagram:**

```
User Query
    │
    ▼
┌───────────────────────────┐
│   PLANNER AGENT            │  ← Strong model (Claude Sonnet/GPT-4o)
│   • Query complexity score │
│   • Sub-query generation   │
│   • Breadth/depth policy   │
│   • Search strategy/agent  │
│   [HUMAN CHECKPOINT]       │  ← User reviews/edits plan before execution
└──────────┬────────────────┘
           │ Fan-out (asyncio.gather + Semaphore)
           ▼
┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐
│ R-1 │ │ R-2 │ │ R-3 │ │ R-N │  ← Cheap model (GPT-4o-mini/Haiku/Ollama)
│     │ │     │ │     │ │     │    Each: Search → Read → Extract → Summarize
└──┬──┘ └──┬──┘ └──┬──┘ └──┬──┘
   │       │       │       │     Findings written to filesystem (not context window)
   ▼       ▼       ▼       ▼
┌───────────────────────────┐
│   REFLECTION AGENT         │  ← Strong model
│   • Gap analysis           │
│   • Conflict detection     │
│   • Sufficiency scoring    │
│   • Decision: iterate or   │
│     proceed to synthesis   │
└──────────┬────────────────┘
           │ (loop back if insufficient, max depth=3)
           ▼
┌───────────────────────────┐
│   SYNTHESIS AGENT          │  ← Strong model
│   • Semantic deduplication │
│   • Conflict resolution    │
│   • Report generation      │
│   • Inline citations       │
└──────────┬────────────────┘
           ▼
┌───────────────────────────┐
│   CITATION AGENT           │  ← Dedicated post-processing
│   • Verify attributions    │
│   • Confidence scoring     │
│   • Format references      │
│   • Follow-up questions    │
└──────────┬────────────────┘
           ▼
    Final Report (MD / PDF / HTML)
```

**5.2 Agent Specifications:**

**Planner Agent (Supervisor):**
- Model: Strong (configurable — Claude Sonnet 4, GPT-4o, or local)
- Analyzes query complexity (simple fact / comparison / deep research)
- Generates N independent sub-queries with clear scope boundaries
- Assigns search strategy per sub-query (web, academic, news, local docs)
- Estimates token budget per sub-agent
- **Breadth Policy:** Narrow queries → 2-3 sub-queries; broad exploratory → 4-6
- **HITL Gate:** Presents plan for user approval. User can approve, edit, add constraints.

**Researcher Agents (Workers):**
- Model: Fast/cheap (GPT-4o-mini, Claude Haiku, Ollama)
- Per sub-query pipeline: Search (multi-backend) → Read (content extraction) → Extract (claims, entities, stats with source attribution) → Summarize (structured micro-report, 300-500 words)
- **Filesystem-as-State:** Workers write structured JSON findings to temp files — not passed through orchestrator context window. This prevents context bloat (Anthropic's production pattern).
- Output format per worker:
  ```json
  {
    "sub_query": "...",
    "findings": [
      {"claim": "...", "source_url": "...", "source_tier": 2, "confidence": 0.85, "excerpt": "..."}
    ],
    "summary": "...",
    "gaps": ["No data found on X"],
    "conflicts": []
  }
  ```

**Reflection Agent (NEW — the quality gate):**
- Model: Strong (same as Planner)
- Scores coverage: `goal_satisfaction = claims_covered / claims_needed`
- Scores quality: `quality_score = weighted_avg(source_tiers, agreement_levels)`
- Detects gaps and conflicts across all worker outputs
- **Dual-Threshold Stopping:** If both scores >= 0.8 → proceed. Otherwise → dispatch targeted follow-up researchers (max 2 additional rounds). Hard cap at depth 3. Quality plateaus beyond depth 3 per FlashResearch findings (arXiv:2510.05145).

**Synthesis Agent (Compiler):**
- Model: Strong
- Semantic deduplication (embedding-based, cosine threshold 0.88)
- Conflict resolution: **never silently resolve** — state both views with explanation
- Generates structured report with progressive disclosure (see Section 7)

**Citation Agent (NEW — verification pipeline):**
- Verifies every inline `[N]` citation actually matches source content
- Assigns per-claim confidence scores (multi-factor — see Section 7.2)
- Formats references with URL, title, date published, date accessed, excerpt
- Generates 3-5 follow-up research questions based on gap analysis

**5.3 Key Architectural Decisions:**

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Orchestration | `asyncio` + optional LangGraph adapter | Raw async for zero overhead; LangGraph for teams wanting graph visualization/Studio |
| Parallelism | `asyncio.gather()` + `Semaphore(N)` | Battle-tested, no framework lock-in |
| State | Typed dataclass + filesystem artifacts | Sub-agents write to files, not context window (Anthropic pattern) |
| Error handling | 3-layer: retry → fallback → circuit breaker | `return_exceptions=True` in gather; graceful degradation |
| Model tiering | Configurable per agent role | Planner/Synthesis/Reflection = strong; Researchers = cheap. 3-5x cost reduction |
| Stopping | Dual-threshold (satisfaction ≥0.8, quality ≥0.8) | Prevents premature stopping AND wasteful over-research |

---

### 6. Tech Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| **Language** | Python 3.11+ | Async-native, largest AI ecosystem |
| **Concurrency** | `asyncio`, `aiohttp` | Non-blocking I/O, zero framework overhead |
| **Orchestration** | Raw async (default) / LangGraph (optional adapter) | Flexibility without lock-in |
| **CLI** | `typer` + `rich` | Modern type-hint CLI with beautiful terminal output (spinners, tables, progress bars) |
| **Search** | Tavily (default), Brave, Serper, SearXNG (self-hosted) | Multi-backend, user's choice |
| **Content Extraction** | Firecrawl (best quality, 77% coverage), Jina Reader (free tier), built-in `trafilatura` | Layered fallback |
| **LLM Providers** | OpenAI, Anthropic, Google Gemini, Ollama (local), OpenRouter | Any model, any provider via `litellm` unified interface |
| **Output Rendering** | Markdown (primary) → Pandoc (PDF/DOCX/LaTeX) → HTML (Jinja2 templates) | Single canonical format, multiple renderers |
| **API Server** | `FastAPI` + WebSockets | REST for batch jobs, WebSocket for streaming |
| **MCP Server** | `fastmcp` | Direct integration with Claude Desktop, Cursor, VS Code |
| **Packaging** | `uv` + `pyproject.toml` | Modern Python packaging, `uvx` for zero-install execution |
| **Observability** | OpenTelemetry spans + optional LangSmith/Langfuse export | Trace every agent step, measure cost per query |

---

### 7. Output Quality Standards

**7.1 Report Structure (Progressive Disclosure):**

Every report follows this format:

```markdown
# [Research Topic]

## Executive Summary
[Direct answer in 2-3 sentences]
**Overall Confidence:** High/Medium/Low — based on [N] sources across [tiers]

### Key Findings
1. [Finding 1] [1][2] — Confidence: High
2. [Finding 2] [3] — Confidence: Medium
3. [Finding 3] [4][5][6] — Confidence: High

## Methodology
- Sources searched: [N] web pages via [backends]
- Models used: [planner model] + [researcher model]
- Research depth: [N] rounds | Time: [N]s | Cost: $[N]

## Detailed Analysis
### [Section 1: Theme]
[Detailed findings with inline citations [1][2]]
### [Section 2: Theme]
[...]

## Conflicting Evidence
- [Source A] reports X, while [Source B] reports Y.
  Possible explanation: [methodology/timeframe/scope difference]

## Limitations
- [What could not be determined]

## Suggested Follow-up Questions
1. [Auto-generated from gap analysis]
2. [...]

## References
[1] Author. "Title." Source. Published: YYYY-MM-DD. Accessed: YYYY-MM-DD.
    URL: https://... | Excerpt: "Relevant quote..."
```

**7.2 Confidence Scoring (Per-Claim, Multi-Factor):**

| Factor | Weight | Description |
|--------|--------|-------------|
| Source agreement | 30% | Multiple independent sources corroborate |
| Source quality/tier | 25% | Tier 1 (peer-reviewed) > Tier 5 (social media) |
| Recency | 15% | More recent = higher weight for evolving topics |
| Specificity | 15% | Specific, verifiable claims score higher |
| Internal consistency | 15% | No contradiction with other findings |

Display: `High` (>=0.8) | `Medium` (0.5-0.8) | `Low` (<0.5)

**7.3 Hallucination Prevention (Multi-Layer):**
1. **Strict grounding:** System prompt enforces "only synthesize from provided sources, never parametric knowledge"
2. **Citation verification:** Citation Agent checks every `[N]` reference actually supports its claim
3. **Confidence calibration:** Single-source claims are flagged; hedging language used proportionally
4. **Source-quote anchoring:** Critical claims include a direct quote for verifiability

---

### 8. Interface Modes

**8.1 CLI (Primary — the star-magnet):**

```bash
# Zero-install
uvx deep-research-agents "What are the latest breakthroughs in solid-state batteries?"

# Installed
pip install deep-research-agents
dra research "Compare React Server Components vs Astro Islands" --depth 2 --format pdf

# With human-in-the-loop plan approval
dra research "Impact of AI on legal industry" --approve-plan

# With local models
dra research "Explain quantum error correction" --model ollama/llama3.2

# Cost estimate before executing
dra research "Global EV market analysis" --cost-estimate
```

Key flags: `--depth` (1-3), `--breadth` (2-6, default auto), `--format` (md/pdf/html/docx/latex), `--approve-plan`, `--model`, `--search-backend`, `--cost-estimate`, `--json` (machine output), `--sources` (web/academic/news/local)

Config file: `~/.config/dra/config.toml` for API keys and defaults.

**8.2 Python Library:**

```python
from deep_research_agents import Researcher

researcher = Researcher(model="claude-sonnet-4", search_backend="tavily", max_depth=2)

# Async
report = await researcher.research("Your complex question here")
print(report.executive_summary)
print(report.confidence_score)
print(report.suggested_followups)

# Streaming events
async for event in researcher.research_stream("Your question"):
    if event.type == "plan":       print(f"Plan: {event.sub_queries}")
    elif event.type == "finding":  print(f"Found: {event.claim} [{event.source}]")
    elif event.type == "section":  print(event.content)
```

**8.3 MCP Server (Distribution moat):**

```json
{
  "mcpServers": {
    "deep-research": {
      "command": "uvx",
      "args": ["deep-research-agents", "--mcp"]
    }
  }
}
```

Tools exposed: `research(query, depth, format)`, `quick_search(query)`, `follow_up(session_id, question)`

**8.4 REST API + WebSocket:**

```
POST /api/research           — start job (returns job_id)
GET  /api/research/{id}      — poll status + results
WS   /ws/research/{id}       — stream real-time progress
POST /api/research/{id}/followup — deepen existing session
```

---

### 9. Resilience & Error Handling

```
Layer 1: RETRY
  └─ Exponential backoff + jitter for transient failures
  └─ Max 3 retries per API call

Layer 2: FALLBACK
  └─ Search: Tavily → Brave → SearXNG
  └─ LLM: Claude Sonnet → GPT-4o → Gemini → Ollama
  └─ Extraction: Firecrawl → Jina Reader → trafilatura

Layer 3: CIRCUIT BREAKER
  └─ Provider fails 5+ times in 60s → circuit opens
  └─ Traffic routes to healthy providers
  └─ Half-open test every 30s for recovery detection
```

- `asyncio.gather(return_exceptions=True)` — one sub-agent failure doesn't kill the batch
- If 2 of 5 workers fail: synthesize from available 3 + note gaps in report
- All intermediate state checkpointed for resumability

---

### 10. Development Roadmap (MVP)

**Phase 1: Core Engine (Days 1-3)**
- [ ] `uv init` — `pyproject.toml`, `src/deep_research_agents/` layout
- [ ] Define core data models: `ResearchPlan`, `Finding`, `Report`, `Citation`
- [ ] Build Planner Agent (query decomposition + complexity scoring + breadth/depth policy)
- [ ] Build Researcher Agent (multi-backend search + content extraction + structured JSON output)
- [ ] Implement `asyncio.gather` fan-out with `Semaphore` rate limiting
- [ ] Build Reflection Agent (gap analysis + sufficiency scoring + iterate/stop decision)
- [ ] Build Synthesis Agent (semantic dedup + conflict resolution + report generation)
- [ ] Build Citation Agent (verification + confidence scoring + follow-up generation)
- [ ] Add `litellm` for multi-provider LLM support with tiered model routing

**Phase 2: Interfaces & Integration (Days 4-5)**
- [ ] Build CLI with `typer` + `rich` (progress display, streaming, all flags)
- [ ] Build Python library API (async research + streaming events)
- [ ] Build FastAPI server (REST + WebSocket)
- [ ] Build MCP server with `fastmcp` (research, quick_search, follow_up tools)
- [ ] Add multi-format output: MD → PDF/DOCX (Pandoc), HTML (Jinja2), LaTeX
- [ ] Add HITL plan approval (CLI interactive mode + API callback)
- [ ] Add OpenTelemetry instrumentation + optional LangSmith/Langfuse
- [ ] Add cost tracking per query (token counts x model pricing)

**Phase 3: Hardening (Day 6)**
- [ ] Implement 3-layer error handling (retry, fallback, circuit breaker)
- [ ] Add search backend fallback chain
- [ ] Add model fallback chain
- [ ] Unit tests per agent + integration tests for full pipeline
- [ ] Benchmark accuracy (target: 80%+ on SimpleQA subset)
- [ ] Benchmark latency (target: <60s standard, <120s deep)
- [ ] Benchmark cost (target: <$0.05 per standard query)

**Phase 4: Launch Polish (Day 7)**
- [ ] Record hero demo GIF with `vhs`
- [ ] Create Mermaid architecture diagram + Excalidraw PNG
- [ ] Write README following the conversion formula (Section 4)
- [ ] Embed public LangSmith/Langfuse trace link
- [ ] Publish to PyPI: `pip install deep-research-agents` / `uvx deep-research-agents`
- [ ] Provide MCP config snippets for Claude Desktop + Cursor
- [ ] Write `CONTRIBUTING.md`

---

### 11. Success Metrics

| Metric | Target (30 days) | Target (90 days) |
|--------|------------------|-------------------|
| GitHub stars | 2,000 | 10,000 |
| PyPI downloads/month | 5,000 | 25,000 |
| MCP server installs | 500 | 3,000 |
| Report accuracy (SimpleQA subset) | 80%+ | 85%+ |
| Average query latency | <60s | <45s |
| Average cost per query | <$0.05 | <$0.03 |
| Discord community | 200 | 1,000 |
| Contributors | 5 | 20 |

---

### 12. Post-MVP Roadmap

- **v0.2:** Browser automation agent (dynamic content, paywalls)
- **v0.3:** Local document ingestion (RAG over user files + web)
- **v0.4:** Knowledge graph construction + visual export
- **v0.5:** Multi-format export improvements (Notion, Google Docs, Obsidian)
- **v1.0:** LangGraph Studio integration for visual debugging
- **v1.1:** Self-improving prompts (learn from user feedback)
- **v1.2:** Collaborative research sessions (multi-user)
- **v2.0:** Fine-tuned research model (end-to-end RL, inspired by Tongyi DeepResearch)
