# Contributing to deep-research-agents

Thanks for your interest in contributing! This guide covers everything you need to get started.

## Development Setup

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

### Clone and install

```bash
git clone https://github.com/Lingikaushikreddy/parallel-researcher.git
cd deep-research-agents

# Install all dependencies (including dev tools)
uv sync --all-extras

# Or with pip
pip install -e ".[all,dev]"
```

### Run tests

```bash
uv run pytest tests/ -v
```

### Lint and format

```bash
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

## Code Style

- **Formatter:** [Ruff](https://docs.astral.sh/ruff/) with line length 100
- **Type hints:** Required on all public functions
- **Docstrings:** Required on all public classes and functions
- **Async:** Use `async/await` — no blocking I/O in the event loop

### Key conventions

- Agent files go in `src/deep_research_agents/agents/`
- Tool files go in `src/deep_research_agents/tools/`
- All data models are Pydantic v2 in `models.py`
- LLM calls go through `llm.py` (never call litellm directly)
- Search backends implement the `SearchBackend` protocol in `tools/search.py`

## Making Changes

### Branch naming

```
feature/add-new-search-backend
fix/ssrf-validation-bypass
docs/update-mcp-config
```

### Commit messages

Use conventional commits:

```
feat: add Bing search backend
fix: prevent SSRF via DNS rebinding
docs: add Cursor MCP configuration example
test: add reflection agent edge cases
refactor: simplify orchestrator fan-out logic
```

### Pull Request Process

1. Fork the repo and create your branch from `main`
2. Write or update tests for your changes
3. Ensure `uv run pytest tests/ -v` passes
4. Ensure `uv run ruff check src/ tests/` is clean
5. Open a PR with a clear description of what and why

### PR checklist

- [ ] Tests pass
- [ ] Lint is clean
- [ ] New public APIs have type hints and docstrings
- [ ] Security-sensitive changes reviewed (URL handling, auth, input validation)

## Adding a New Search Backend

1. Create a class implementing `SearchBackend` in `tools/search.py`
2. Add it to `create_search_backend()` factory
3. Add API key to `ResearchConfig` and env loading in `__post_init__`
4. Add tests in `tests/test_tools.py`
5. Document in README

## Adding a New Agent

1. Create a new file in `agents/`
2. Use `llm.complete()` or `llm.complete_json()` for LLM calls
3. Accept `ResearchConfig` in `__init__`
4. Wire into `orchestrator.py` pipeline
5. Add tests

## Security

If you discover a security vulnerability, please report it privately via GitHub Security Advisories rather than opening a public issue.

## License

By contributing, you agree that your contributions will be licensed under the Apache 2.0 License.
