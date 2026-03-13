"""LiteLLM wrapper with tiered model routing and retry logic."""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Any

import litellm

from deep_research_agents.config import ResearchConfig

logger = logging.getLogger(__name__)

# Suppress litellm's verbose logging
litellm.suppress_debug_info = True

# Thread-safe cost tracking
_usage_lock = threading.Lock()
_total_tokens = 0
_total_cost = 0.0


def get_usage() -> dict[str, Any]:
    with _usage_lock:
        return {"total_tokens": _total_tokens, "total_cost_usd": _total_cost}


def reset_usage() -> None:
    global _total_tokens, _total_cost
    with _usage_lock:
        _total_tokens = 0
        _total_cost = 0.0


async def complete(
    messages: list[dict[str, str]],
    model: str,
    config: ResearchConfig | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    response_format: dict[str, str] | None = None,
    max_retries: int = 3,
) -> str:
    """Call an LLM via litellm with retry logic.

    Returns the assistant message content as a string.
    """
    global _total_tokens, _total_cost

    # Set API keys from config via environment (avoids leaking in litellm errors)
    import os

    if config:
        if config.openai_api_key:
            os.environ["OPENAI_API_KEY"] = config.openai_api_key
        if config.anthropic_api_key:
            os.environ["ANTHROPIC_API_KEY"] = config.anthropic_api_key
        if config.google_api_key:
            os.environ["GOOGLE_API_KEY"] = config.google_api_key

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format:
        kwargs["response_format"] = response_format

    last_error: Exception | None = None
    for attempt in range(max_retries):
        try:
            response = await litellm.acompletion(**kwargs)
            # Track usage (thread-safe)
            usage = getattr(response, "usage", None)
            if usage:
                tokens = getattr(usage, "total_tokens", 0)
                cost = 0.0
                try:
                    cost = litellm.completion_cost(completion_response=response)
                except Exception:
                    pass
                with _usage_lock:
                    _total_tokens += tokens
                    _total_cost += cost

            content = response.choices[0].message.content  # type: ignore[union-attr]
            return content or ""
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                wait = (2**attempt) + 0.5
                logger.warning(
                    "LLM call failed (attempt %d/%d): %s. Retrying in %.1fs",
                    attempt + 1,
                    max_retries,
                    str(e)[:200],
                    wait,
                )
                await asyncio.sleep(wait)
            else:
                logger.error("LLM call failed after %d attempts: %s", max_retries, e)

    raise RuntimeError(f"LLM call failed after {max_retries} retries: {last_error}")


async def complete_with_fallback(
    messages: list[dict[str, str]],
    models: list[str],
    config: ResearchConfig | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    response_format: dict[str, str] | None = None,
) -> str:
    """Try multiple models in order, falling back on failure.

    Model fallback chain per PRD: Claude Sonnet → GPT-4o → Gemini → Ollama.
    """
    from deep_research_agents.utils.resilience import get_circuit_breaker

    last_error: Exception | None = None
    for model in models:
        cb = get_circuit_breaker(f"llm:{model}")
        if not cb.is_available():
            logger.info("Skipping model %s (circuit open)", model)
            continue
        try:
            result = await complete(
                messages=messages,
                model=model,
                config=config,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                max_retries=2,
            )
            cb.record_success()
            return result
        except Exception as e:
            cb.record_failure()
            last_error = e
            logger.warning("Model %s failed: %s. Trying next...", model, str(e)[:200])

    raise RuntimeError(f"All models failed. Last error: {last_error}")


async def complete_json(
    messages: list[dict[str, str]],
    model: str,
    config: ResearchConfig | None = None,
    temperature: float = 0.1,
    max_tokens: int = 4096,
) -> str:
    """Call LLM expecting JSON output."""
    return await complete(
        messages=messages,
        model=model,
        config=config,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
    )


def estimate_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
) -> float:
    """Estimate cost for a model call using litellm's pricing data."""
    try:
        info = litellm.get_model_info(model)
        input_price = info.get("input_cost_per_token", 0.0) or 0.0
        output_price = info.get("output_cost_per_token", 0.0) or 0.0
        return (input_tokens * input_price) + (output_tokens * output_price)
    except Exception:
        # Rough fallback: $0.01 per 1K tokens
        return (input_tokens + output_tokens) * 0.00001
